package dev.atmx.stellar.commissioning;

import dev.atmx.stellar.accounting.StellarBatchLedger.Identity;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.ReconcileOutcome;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.Scope;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.State;
import es.degrassi.mmreborn.common.manager.handler.FluidHandler;
import java.io.IOException;
import java.lang.reflect.InvocationTargetException;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import net.neoforged.neoforge.fluids.capability.templates.FluidTank;

/**
 * Detached proof for one Stellar coolant step: exact native balances after success, refusal and injected faults,
 * and the reconcile outcome of the hatch image each version leaves behind.
 *
 * Mode "original" runs against the packaged 0.2.71 classes and records the existing behavior.
 * Mode "patched" runs with the lane classes ahead of the same JAR. The fixture uses reflection for the two
 * patched APIs, so one source compiles against both class sets.
 *
 * No Mixin is applied outside Minecraft. {@link GuardedHatch} reproduces exactly the fill guard that
 * CoolantHybridTankCustodyMixin injects at HybridTank.fill HEAD, applied to the hatch's single native slot.
 */
public final class CoolantStepRefusalFixture {
    private static final String HATCH_TYPE = "modular_machinery_reborn:fluid_hatch_input";
    private static final String DONOR_TYPE = "modular_machinery_reborn:fluid_hatch_output";
    private static final BlockPos CONTROLLER = new BlockPos(14, 90, 0);
    private static final BlockPos HATCH = new BlockPos(15, 90, 0);
    private static final BlockPos DONOR = new BlockPos(16, 90, 0);
    private static final UUID OWNER = uuid(81);
    private static RegistryAccess.Frozen registries;
    private static CompoundTag historical;
    private static boolean patched;

    private record Evidence(CompoundTag savedHatch, int hatchMb, CompoundTag hatchMark,
                            CompoundTag savedDonor, int donorMb, CompoundTag donorMark) {}

    /** Native MMR Tiny input tank with the installed hold guard and an optional executed-fill fault. */
    static final class GuardedHatch extends FluidHandler {
        int executeLimit = -1;

        GuardedHatch() {
            super(new int[]{0}, new int[0], 100);
        }

        @Override
        public int fill(FluidStack fluid, IFluidHandler.FluidAction action) {
            var slot = getInventory().get(0);
            if (StellarCoolantHold.attached(slot) && !StellarCoolantHold.allowsFill(slot, fluid, action)) {
                return 0;
            }
            if (action.execute() && executeLimit >= 0) {
                if (executeLimit == 0) {
                    return 0;
                }
                return super.fill(fluid.copyWithAmount(Math.min(executeLimit, fluid.getAmount())), action);
            }
            return super.fill(fluid, action);
        }
    }

    public static void main(String[] args) throws Exception {
        patched = switch (args[0]) {
            case "original" -> false;
            case "patched" -> true;
            default -> throw new IllegalArgumentException("Use original or patched");
        };
        bootstrap();
        historical = new CompoundTag();
        historical.putUUID("witness", uuid(101));
        historical.putInt("mb", 50);
        require(hasStepRefused() == patched, "Loaded StellarCoolantHold does not match mode " + args[0]);

        stepBalances();
        reconcileImages();
        System.out.println("PASS " + args[0] + " coolant step balances and refusal images");
    }

    private static void stepBalances() throws Exception {
        // 1. Two ordinary steps conserve water exactly: hatch 0 -> 20 -> 50, donor 70 -> 50 -> 20.
        var hatch = new GuardedHatch();
        var donor = mekanismLikeDonor(70);
        step(donor, hatch, 0, 70, 20);
        step(donor, hatch, 20, 50, 30);
        balances(hatch, 50, donor, 20, "two conserved steps");

        // 2. Stale planned donor balance: refused before any fluid moves.
        var staleHatch = new GuardedHatch();
        var staleDonor = mekanismLikeDonor(70);
        var refused = expectFailure(() -> step(staleDonor, staleHatch, 0, 69, 20));
        balances(staleHatch, 0, staleDonor, 70, "stale-balance refusal");
        requireRefusalType(refused, true, "stale-balance refusal");

        // 3. The hatch accepts nothing after the donor drain executed (finite Mekanism-like donor).
        var zeroHatch = new GuardedHatch();
        zeroHatch.executeLimit = 0;
        var zeroDonor = mekanismLikeDonor(70);
        var zero = expectFailure(() -> step(zeroDonor, zeroHatch, 0, 70, 20));
        if (patched) {
            balances(zeroHatch, 0, zeroDonor, 70, "zero-accept fault returns the drained water");
            requireRefusalType(zero, true, "zero-accept fault");
        } else {
            balances(zeroHatch, 0, zeroDonor, 50, "original zero-accept fault destroys the drained 20 mB");
            requireRefusalType(zero, false, "original zero-accept fault");
        }
        System.out.println(args("zero-accept Mekanism-like donor", zero, zeroHatch, zeroDonor));

        // 4. The same fault with a native MMR output-hatch donor, the other supported donor type.
        var mmrHatch = new GuardedHatch();
        mmrHatch.executeLimit = 0;
        var mmrDonor = new FluidHandler(new int[0], new int[]{0}, 100);
        mmrDonor.setFluid(0, new FluidStack(Fluids.WATER, 70));
        var mmr = expectFailure(() -> step(mmrDonor, mmrHatch, 0, 70, 20));
        int mmrDonorAfter = mmrDonor.getFluidInTank(0).getAmount();
        if (patched) {
            // A refusal is reported only with both balances exact; any shortfall stays an ordinary torn failure.
            require(isStepRefused(mmr) == (mmrDonorAfter == 70), "MMR donor refusal type matches its exact balance");
        } else {
            require(mmrDonorAfter == 50 && !isStepRefused(mmr), "Original MMR donor loses the drained 20 mB");
        }
        System.out.println(args("zero-accept MMR output-hatch donor", mmr, mmrHatch, mmrDonor));

        // 5. The hatch accepts 5 of 20 mB. The hold refuses drains, so only the unplaced 15 mB can return.
        var partHatch = new GuardedHatch();
        partHatch.executeLimit = 5;
        var partDonor = mekanismLikeDonor(70);
        var part = expectFailure(() -> step(partDonor, partHatch, 0, 70, 20));
        requireRefusalType(part, false, "partial-accept fault stays a torn failure");
        if (patched) {
            balances(partHatch, 5, partDonor, 65, "partial-accept fault conserves 70 mB");
        } else {
            balances(partHatch, 5, partDonor, 50, "original partial-accept fault destroys 15 mB");
        }
        System.out.println(args("partial-accept Mekanism-like donor", part, partHatch, partDonor));
    }

    private static void reconcileImages() throws Exception {
        var scope = new Scope(new Identity(uuid(1), "minecraft:overworld", CONTROLLER.asLong(), "a".repeat(64)),
            "b".repeat(64), 2, 10, OWNER, uuid(82), HATCH, DONOR, Direction.EAST, ResourceLocation.parse(DONOR_TYPE));

        // First step refused before moving water. The in-flight hatch marker was already written.
        var first = StellarCoolantAdjacencyJournal.beginStep(scope, null, 20, 20, uuid(10));
        var leftInFlight = evidence(0, hatchMark(first), 20, null);
        expect(first, leftInFlight, ReconcileOutcome.SUSPENDED, "original first-step image suspends");

        // A later step refused after a verified 20 mB checkpoint and an ordinary donor refill to 70 mB.
        var checkpoint = expect(first, evidence(20, hatchMark(first), 0, donorMark(first)),
            ReconcileOutcome.ADVANCED_TO_CHECKPOINT, "first step commits");
        var second = StellarCoolantAdjacencyJournal.beginStep(scope, checkpoint, 70, 30, uuid(11));
        var laterInFlight = evidence(20, hatchMark(second), 70, donorMark(first));
        expect(second, laterInFlight, ReconcileOutcome.SUSPENDED, "original later-step image suspends");

        if (patched) {
            var firstData = new CompoundTag();
            firstData.put(StellarCoolantHold.HATCH_MARKER, hatchMark(first));
            restorePriorStage(firstData, new GuardedHatch(), null);
            require(!firstData.contains(StellarCoolantHold.HATCH_MARKER), "First-step refusal removes its hold marker");
            expect(first, evidence(0, null, 20, null), ReconcileOutcome.RETIRED_UNSAVED_FIRST_STEP,
                "restored first-step image retires the unsaved step");

            var laterData = new CompoundTag();
            laterData.put(StellarCoolantHold.HATCH_MARKER, hatchMark(second));
            restorePriorStage(laterData, new GuardedHatch(), hatchMark(checkpoint));
            var restored = laterData.getCompound(StellarCoolantHold.HATCH_MARKER);
            require(restored.equals(hatchMark(first)), "Later-step refusal restores the checkpoint marker");
            var rolled = expect(second, evidence(20, restored, 70, donorMark(first)),
                ReconcileOutcome.ROLLED_BACK_UNSAVED_STEP, "restored later-step image rolls back");
            require(rolled.step() == 1 && rolled.afterHatch() == 20, "Rollback keeps the committed 20 mB checkpoint");
        }
    }

    private static void step(IFluidHandler donor, GuardedHatch hatch, int beforeHatch, int beforeDonor, int delta)
            throws IOException {
        StellarCoolantHold.executeStep(donor, hatch, hatch, beforeHatch, beforeDonor, delta);
        StellarCoolantHold.unlinkTank(hatch);
    }

    private static FluidTank mekanismLikeDonor(int mb) {
        // Finite single tank that accepts plain water back through its capability, like a private Mekanism tank.
        var tank = new FluidTank(1000);
        tank.setFluid(new FluidStack(Fluids.WATER, mb));
        return tank;
    }

    private interface Step {
        void run() throws IOException;
    }

    private static IOException expectFailure(Step step) {
        try {
            step.run();
        } catch (IOException failure) {
            return failure;
        }
        throw new AssertionError("Expected the coolant step to fail");
    }

    private static boolean hasStepRefused() {
        try {
            Class.forName("dev.atmx.stellar.commissioning.StellarCoolantHold$StepRefused");
            return true;
        } catch (ClassNotFoundException absent) {
            return false;
        }
    }

    private static boolean isStepRefused(IOException failure) {
        return failure.getClass().getName().equals("dev.atmx.stellar.commissioning.StellarCoolantHold$StepRefused");
    }

    private static void requireRefusalType(IOException failure, boolean refusedWhenPatched, String label) {
        require(isStepRefused(failure) == (patched && refusedWhenPatched), label + ": unexpected " + failure);
    }

    private static void restorePriorStage(CompoundTag data, FluidHandler tank, CompoundTag prior) throws Exception {
        var method = StellarCoolantHold.class.getMethod("restorePriorStage", CompoundTag.class, FluidHandler.class,
            CompoundTag.class);
        try {
            method.invoke(null, data, tank, prior);
        } catch (InvocationTargetException failure) {
            throw new AssertionError(failure.getCause());
        }
    }

    private static void balances(IFluidHandler hatch, int hatchMb, IFluidHandler donor, int donorMb, String label) {
        int liveHatch = hatch.getFluidInTank(0).getAmount();
        int liveDonor = donor.getFluidInTank(0).getAmount();
        require(liveHatch == hatchMb && liveDonor == donorMb,
            label + ": expected hatch=" + hatchMb + " donor=" + donorMb + " got hatch=" + liveHatch + " donor=" + liveDonor);
    }

    private static String args(String label, IOException failure, IFluidHandler hatch, IFluidHandler donor) {
        return "  " + label + ": " + failure.getClass().getSimpleName() + " hatch="
            + hatch.getFluidInTank(0).getAmount() + " donor=" + donor.getFluidInTank(0).getAmount()
            + " (" + failure.getMessage() + ")";
    }

    private static State expect(State input, Evidence image, ReconcileOutcome expected, String label) {
        var actual = StellarCoolantAdjacencyJournal.reconcileState(input, image.savedHatch(), image.savedDonor(),
            CONTROLLER, historical, image.hatchMb(), image.hatchMark(), image.donorMb(), image.donorMark(), registries);
        require(actual.outcome() == expected, label + ": expected " + expected + " but got " + actual.outcome());
        System.out.println("  " + label + ": " + actual.outcome());
        return actual.updated();
    }

    private static Evidence evidence(int hatchMb, CompoundTag hatchMark, int donorMb, CompoundTag donorMark) {
        return new Evidence(chunk(HATCH, true, hatchMb, hatchMark), hatchMb, hatchMark,
            chunk(DONOR, false, donorMb, donorMark), donorMb, donorMark);
    }

    /** Same saved-region shape as the packaged CoolantRecoveryFixture, which matches native MMR serialization. */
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
            neo.put("atmx_stellar_coolant_debit", historical.copy());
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

    private static CompoundTag hatchMark(State state) {
        return StellarCoolantAdjacencyJournal.hatchMarker(state.scope(), state.sessionId(), state.step(),
            state.afterHatch(), state.stepWitness());
    }

    private static CompoundTag donorMark(State state) {
        return StellarCoolantAdjacencyJournal.donorMarker(state.scope(), state.sessionId(), state.step(),
            state.afterDonor(), state.stepWitness());
    }

    private static void bootstrap() throws Exception {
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
    }

    private static UUID uuid(long id) {
        return new UUID(0, id);
    }

    private static void require(boolean condition, String failure) {
        if (!condition) throw new AssertionError(failure);
    }
}
