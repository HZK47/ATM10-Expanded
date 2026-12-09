package dev.atmx.leviathantrial;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.StringTag;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.ChunkPos;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;

/** Separate JVM phases model crash recovery with an older PHASE_STARTED entity snapshot. */
final class DurableTrialFixture {
    private static final UUID BOSS = new UUID(0, 1);
    private static final UUID PAYER = new UUID(0, 2);
    private static final UUID TEAM = new UUID(0, 3);
    private static final UUID MATE = new UUID(0, 4);

    public static void main(String[] args) throws Exception {
        var path = Path.of(args[1]);
        var trial = state(BOSS);
        if ("seed".equals(args[0])) {
            check(new TrialEncounterJournal(path, trial, MATE, TrialPhase.Variant.DEEP).acquire(), "first exact encounter publishes");
            Files.createFile(path.resolve("atmx-abyssal-trial-" + new UUID(0, 5) + ".journal"));
            System.out.println("PASS durable encounter seeded and partial-write interruption prepared");
            return;
        }
        check(!new TrialEncounterJournal(path, trial, MATE, TrialPhase.Variant.DEEP).acquire(), "original phase snapshot cannot replay");
        check(!new TrialEncounterJournal(path, trial, PAYER, TrialPhase.Variant.STANDARD).acquire(), "changed finisher and variant cannot replay");
        check(!new TrialEncounterJournal(path, state(new UUID(0, 5)), MATE, TrialPhase.Variant.DEEP).acquire(), "empty interrupted hold cannot replay");
        check(new TrialEncounterJournal(path, state(new UUID(0, 6)), PAYER, TrialPhase.Variant.STANDARD).acquire(), "another encounter remains usable");
        try {
            new TrialEncounterJournal(path.resolve("missing"), trial, MATE, TrialPhase.Variant.DEEP).acquire();
            throw new AssertionError("Missing data path granted authorization");
        } catch (IOException expected) {
            // The public entry refuses the project payout and leaves native death alone.
        }

        check(AbyssalTrial.acceptedContribution(20, 1), "prior positive nonlethal damage");
        check(!AbyssalTrial.acceptedContribution(0, 1), "lethal hit cannot become prior damage");
        check(!AbyssalTrial.acceptedContribution(20, 0), "absorbed damage supplies no credit");
        check(!AbyssalTrial.acceptedContribution(Float.NaN, 1), "nonfinite health supplies no credit");
        var current = new TrialParty(BOSS, TrialPhase.Variant.DEEP, Map.of(MATE, 25f));
        var nbt = new CompoundTag();
        current.write(nbt);
        check(TrialParty.read(nbt, BOSS).contributed(MATE), "qualified scope survives NBT reload");
        var saved = nbt.getCompound("atmxleviathan_abyssal_trial_party_v1");
        saved.remove("damage_scope");
        var legacy = TrialParty.read(nbt, BOSS);
        check(legacy.variant() == TrialPhase.Variant.DEEP && !legacy.contributed(MATE), "unscoped legacy damage never grants authority");
        var wrongList = new ListTag();
        wrongList.add(StringTag.valueOf("wrong"));
        saved.put("damage", wrongList);
        check(TrialParty.read(nbt, BOSS) == null && TrialParty.variantOf(nbt, BOSS) == null, "malformed party holds project path");
        check(TrialParty.variantOf(new CompoundTag(), BOSS) == TrialPhase.Variant.STANDARD, "original 0.1.1 state remains standard");

        initializeDetachedRegistries();
        var syntheticAllowed = Set.of(Items.DIAMOND, Items.EMERALD, Items.MUSIC_DISC_CAT);
        check(DeepTrialLoot.bounded(List.of(new ItemStack(Items.DIAMOND), new ItemStack(Items.EMERALD)), syntheticAllowed).size() == 2,
            "one bounded stack of each authorized item remains valid");
        check(DeepTrialLoot.bounded(List.of(new ItemStack(Items.DIAMOND, 2)), syntheticAllowed).isEmpty(), "excess stack count rejected");
        check(DeepTrialLoot.bounded(List.of(new ItemStack(Items.DIAMOND), new ItemStack(Items.DIAMOND)), syntheticAllowed).isEmpty(),
            "duplicate native item rejected");
        check(DeepTrialLoot.bounded(List.of(new ItemStack(Items.DIAMOND), new ItemStack(Items.IRON_INGOT)), syntheticAllowed).isEmpty(),
            "foreign item cannot contaminate an otherwise valid bonus");
        System.out.println("PASS split-save replay, malformed hold, prior contribution, party migration and bounded raw output rules");
    }

    private static void initializeDetachedRegistries() throws ReflectiveOperationException {
        var dist = FMLLoader.class.getDeclaredField("dist");
        dist.setAccessible(true);
        dist.set(null, Dist.DEDICATED_SERVER);
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        var mods = ModList.of(List.of(), List.of());
        var loaded = ModList.class.getDeclaredMethod("setLoadedMods", List.class);
        loaded.setAccessible(true);
        loaded.invoke(mods, List.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
    }

    private static TrialState state(UUID boss) {
        return new TrialState(boss, PAYER, TEAM, new BlockPos(19, 48, 37), new ChunkPos(1, 2), 42,
            TrialState.Stage.PHASE_STARTED);
    }

    private static void check(boolean actual, String message) {
        if (!actual) throw new AssertionError(message);
    }
}
