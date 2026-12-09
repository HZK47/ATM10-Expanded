package dev.atmx.stellar.commissioning;

import dev.atmx.stellar.accounting.StellarBatchLedger.Identity;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.Handoff;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.ReconcileOutcome;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.Scope;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.State;
import dev.atmx.stellarsectors.StellarWriteFence;
import es.degrassi.mmreborn.common.manager.handler.FluidHandler;
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.fluids.FluidStack;

public final class CoolantRecoveryFixture {
    private static final String HATCH_TYPE = "modular_machinery_reborn:fluid_hatch_input";
    private static final String DONOR_TYPE = "modular_machinery_reborn:fluid_hatch_output";
    private static final BlockPos CONTROLLER = new BlockPos(14, 90, 0);
    private static final BlockPos HATCH = new BlockPos(15, 90, 0);
    private static final BlockPos DONOR = new BlockPos(16, 90, 0);
    private static final CompoundTag HISTORICAL = historical();
    private static final UUID OWNER = uuid(81);
    private static RegistryAccess.Frozen registries;

    private record Evidence(CompoundTag savedHatch, int hatchMb, CompoundTag hatchMark,
                            CompoundTag savedDonor, int donorMb, CompoundTag donorMark) {}

    public static void main(String[] args) throws Exception {
        var dist = FMLLoader.class.getDeclaredField("dist");
        require(dist.trySetAccessible(), "Detached distribution field");
        dist.set(null, Dist.DEDICATED_SERVER);
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        var mods = ModList.of(List.of(), List.of());
        var loaded = ModList.class.getDeclaredMethod("setLoadedMods", List.class);
        require(loaded.trySetAccessible(), "Detached mod list");
        loaded.invoke(mods, List.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        registries = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);

        var scope = new Scope(new Identity(uuid(1), "minecraft:overworld", CONTROLLER.asLong(), "a".repeat(64)),
            "b".repeat(64), 2, 10, OWNER, uuid(82), HATCH, DONOR, Direction.EAST, ResourceLocation.parse(DONOR_TYPE));
        require(ChunkPos.asLong(HATCH) != ChunkPos.asLong(DONOR), "Real horizontal boundary has two Anvil save keys");
        var disk = Path.of(args[0]).resolve("test-grant.coolant-adjacency");
        var first = StellarCoolantAdjacencyJournal.beginStep(scope, null, 20, 20, uuid(10));
        StellarCoolantAdjacencyJournal.write(disk, first);
        require(StellarCoolantAdjacencyJournal.read(disk).equals(first), "Native journal round trip");
        var before = evidence(0, null, 20, null);
        var after = evidence(20, hatch(first), 0, donor(first));

        expect(first, before, before, ReconcileOutcome.RETIRED_UNSAVED_FIRST_STEP);
        StellarCoolantAdjacencyJournal.deleteIfUnstarted(disk, first);
        require(!StellarCoolantAdjacencyJournal.present(disk), "Exact old/old first step authorizes finite retirement");
        var check = expect(first, after, after, ReconcileOutcome.ADVANCED_TO_CHECKPOINT);
        var donorOnly = combine(before, after);
        var hatchOnly = combine(after, before);
        var held = expect(first, donorOnly, donorOnly, ReconcileOutcome.SUSPENDED);
        expect(first, hatchOnly, hatchOnly, ReconcileOutcome.SUSPENDED);
        expect(first, after, before, ReconcileOutcome.SUSPENDED);
        expect(held, after, after, ReconcileOutcome.SUSPENDED);

        // The second order starts after a real ordinary water refill. A complete old image keeps the first debit.
        var refill = evidence(20, hatch(first), 70, donor(first));
        var second = StellarCoolantAdjacencyJournal.beginStep(scope, check, 70, 30, uuid(11));
        var secondDone = evidence(50, hatch(second), 40, donor(second));
        expect(second, refill, refill, ReconcileOutcome.ROLLED_BACK_UNSAVED_STEP);
        var full = expect(second, secondDone, secondDone, ReconcileOutcome.ADVANCED_TO_CHECKPOINT);
        expect(second, combine(refill, secondDone), combine(refill, secondDone), ReconcileOutcome.SUSPENDED);
        expect(second, combine(secondDone, refill), combine(secondDone, refill), ReconcileOutcome.SUSPENDED);
        var wrongOwner = donor(first);
        wrongOwner.putUUID("owner", uuid(99));
        wrongOwner.putString("face", "north");
        var wrongAuthority = evidence(20, hatch(first), 70, wrongOwner);
        expect(second, wrongAuthority, wrongAuthority, ReconcileOutcome.SUSPENDED);
        var wrongPriorBalance = donor(first);
        wrongPriorBalance.putInt("donorAfterMb", 1);
        var wrongAmount = evidence(20, hatch(first), 70, wrongPriorBalance);
        expect(second, wrongAmount, wrongAmount, ReconcileOutcome.SUSPENDED);

        var clearedDonor = evidence(50, hatch(second), 40, null);
        var clearedHatch = evidence(50, null, 40, donor(second));
        var clearedBoth = evidence(50, null, 40, null);
        expectHandoff(full, secondDone, secondDone, Handoff.RECORD_AUTHORIZATION);
        refuseHandoff(check, refill, refill);
        refuseHandoff(full, clearedDonor, clearedDonor);
        refuseHandoff(full, clearedHatch, clearedHatch);
        refuseHandoff(full, clearedBoth, clearedBoth);

        StellarCoolantAdjacencyJournal.write(disk, StellarCoolantAdjacencyJournal.authorizeRelease(full));
        var authorized = StellarCoolantAdjacencyJournal.requireMatchingScope(disk, scope);
        expectHandoff(authorized, secondDone, secondDone, Handoff.RETIRE_DONOR_WITNESS);
        expectHandoff(authorized, secondDone, clearedDonor, Handoff.RETIRE_DONOR_WITNESS);
        expectHandoff(authorized, clearedDonor, clearedDonor, Handoff.CLEAR_HATCH_HOLD);
        refuseHandoff(authorized, clearedDonor, secondDone);
        refuseHandoff(authorized, clearedHatch, clearedHatch);
        refuseHandoff(authorized, clearedBoth, clearedBoth);
        refuseHandoff(authorized, clearedDonor, clearedBoth);
        refuseHandoff(authorized, clearedDonor, evidence(50, hatch(second), 41, null));

        var contaminated = after.savedHatch().copy();
        var list = contaminated.getList("block_entities", 10);
        list.add(list.getCompound(0).copy());
        require(!StellarCoolantAdjacencyJournal.verifySavedHatch(contaminated, CONTROLLER, HATCH,
            HISTORICAL, hatch(first), 20, registries), "Duplicate native block entity refuses proof");
        require(!StellarCoolantAdjacencyJournal.verifySavedHatch(after.savedDonor(), CONTROLLER, HATCH,
            HISTORICAL, hatch(first), 20, registries), "Wrong region image refuses proof");
        fenceMatrix();
        System.out.println("PASS native coolant journal, split saves, durable handoff, and worker observation");
    }

    private static void expectHandoff(State state, Evidence saved, Evidence live, Handoff expected) throws IOException {
        require(handoff(state, saved, live) == expected, "Expected coolant handoff " + expected);
    }

    private static void refuseHandoff(State state, Evidence saved, Evidence live) {
        try {
            handoff(state, saved, live);
            throw new AssertionError("Unproven coolant handoff was accepted");
        } catch (IOException refused) {
            // Refusal preserves the original stage and both native balances.
        }
    }

    private static Handoff handoff(State state, Evidence saved, Evidence live) throws IOException {
        return StellarCoolantAdjacencyJournal.prepareHandoff(state, saved.savedHatch(), saved.savedDonor(),
            CONTROLLER, HISTORICAL, live.hatchMb(), live.hatchMark(), live.donorMb(), live.donorMark(), registries);
    }

    private static void fenceMatrix() throws Exception {
        var fence = new StellarWriteFence();
        long hatch = ChunkPos.asLong(HATCH);
        long donor = ChunkPos.asLong(DONOR);
        var watched = Set.of(hatch, donor);
        try (var prematurelyClosed = fence.observe(watched, () -> CompletableFuture.completedFuture(null))) {
            prematurelyClosed.close();
            fence.submit(donor, () -> true);
            require(!prematurelyClosed.unchanged(), "A closed fence cannot authorize a paired snapshot");
        }
        for (long position : watched) {
            try (var exact = fence.observe(watched, () -> CompletableFuture.completedFuture(null))) {
                fence.submit(position, () -> true);
                try {
                    exact.whileUnchanged(true, () -> {
                        throw new AssertionError("A watched post-read rewrite entered terminal commit");
                    });
                    throw new AssertionError("Expected native fence to reject an overlapping write");
                } catch (IOException held) {
                    require(!exact.unchanged(), "Exact selected fence saw watched write");
                }
            }
        }
        try (var exact = fence.observe(watched, () -> CompletableFuture.completedFuture(null))) {
            fence.submit(ChunkPos.asLong(new BlockPos(32, 90, 0)), () -> true);
            require(exact.whileUnchanged(true, () -> true) && !exact.unchanged(),
                "Unrelated region write preserves one authorized terminal callback");
        }
    }

    private static State expect(State input, Evidence saved, Evidence live, ReconcileOutcome expected) {
        var actual = StellarCoolantAdjacencyJournal.reconcileState(input, saved.savedHatch(), saved.savedDonor(), CONTROLLER,
            HISTORICAL, live.hatchMb(), live.hatchMark(), live.donorMb(), live.donorMark(), registries);
        require(actual.outcome() == expected, "Expected " + expected + " but got " + actual);
        return actual.updated();
    }

    private static Evidence combine(Evidence hatch, Evidence donor) {
        return new Evidence(hatch.savedHatch(), hatch.hatchMb(), hatch.hatchMark(), donor.savedDonor(), donor.donorMb(), donor.donorMark());
    }

    private static Evidence evidence(int hatchMb, CompoundTag hatchMark, int donorMb, CompoundTag donorMark) {
        return new Evidence(chunk(HATCH, true, hatchMb, hatchMark), hatchMb, hatchMark,
            chunk(DONOR, false, donorMb, donorMark), donorMb, donorMark);
    }

    private static CompoundTag chunk(BlockPos pos, boolean isHatch, int mb, CompoundTag stage) {
        var root = new CompoundTag();
        var tile = new CompoundTag();
        var tank = new FluidHandler(isHatch ? new int[]{0} : new int[0], isHatch ? new int[0] : new int[]{0}, 100);
        if (mb > 0) {
            tank.setFluid(0, new FluidStack(Fluids.WATER, mb));
        }
        root.putInt("xPos", pos.getX() >> 4);
        root.putInt("zPos", pos.getZ() >> 4);
        tile.putInt("x", pos.getX());
        tile.putInt("y", pos.getY());
        tile.putInt("z", pos.getZ());
        tile.putString("id", isHatch ? HATCH_TYPE : DONOR_TYPE);
        tile.putString("ioType", isHatch ? "input" : "output");
        tile.putString("size", "tiny");
        tile.put("tank", tank.writeNBT(registries));
        var neo = new CompoundTag();
        if (isHatch) {
            neo.put("atmx_stellar_coolant_debit", HISTORICAL.copy());
            tile.putLong("controllerPos", CONTROLLER.asLong());
        }
        if (stage != null) {
            neo.put(isHatch ? StellarCoolantHold.HATCH_MARKER : StellarCoolantHold.DONOR_MARKER, stage.copy());
        }
        tile.put("NeoForgeData", neo);
        var list = new ListTag();
        list.add(tile);
        root.put("block_entities", list);
        return root;
    }

    private static CompoundTag historical() {
        var tag = new CompoundTag();
        tag.putUUID("witness", uuid(101));
        tag.putInt("mb", 50);
        return tag;
    }

    private static CompoundTag hatch(State state) {
        return StellarCoolantAdjacencyJournal.hatchMarker(state.scope(), state.sessionId(), state.step(),
            state.afterHatch(), state.stepWitness());
    }

    private static CompoundTag donor(State state) {
        return StellarCoolantAdjacencyJournal.donorMarker(state.scope(), state.sessionId(), state.step(),
            state.afterDonor(), state.stepWitness());
    }

    private static UUID uuid(long id) {
        return new UUID(0, id);
    }

    private static void require(boolean condition, String failure) {
        if (!condition) throw new AssertionError(failure);
    }
}
