package dev.atmx.leviathantrial;

import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import dev.ftb.mods.ftblibrary.snbt.SNBT;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.SharedConstants;
import net.minecraft.advancements.Advancement;
import net.minecraft.advancements.AdvancementRewards;
import net.minecraft.advancements.CriteriaTriggers;
import net.minecraft.core.BlockPos;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.RegistryOps;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.ChunkPos;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;

final class TrialCompletionFixture {
    private static final UUID BOSS = new UUID(0, 1);
    private static final UUID PAYER = new UUID(0, 2);
    private static final UUID TEAM = new UUID(0, 3);

    public static void main(String[] args) throws Exception {
        var anchor = new BlockPos(12, 70, 52);
        var city = new ChunkPos(anchor);
        var before = new TrialState(BOSS, PAYER, TEAM, anchor, city, 10, TrialState.Stage.PHASE_STARTED);
        var spent = before.advance(TrialState.Stage.SPENT);
        require(TrialCompletion.confirmed(before, spent, PAYER, true), "One fresh same-boss native committed victory");
        require(!TrialCompletion.confirmed(before, spent, PAYER, false), "No canceled or incomplete native death");
        require(!TrialCompletion.confirmed(before, before, PAYER, true), "Ordinary death without original bonus");
        require(!TrialCompletion.confirmed(spent, spent, PAYER, true), "No replay or historical dead-entity award");
        require(!TrialCompletion.confirmed(before, spent, TEAM, true), "A non-payer teammate cannot inherit the record");
        require(!TrialCompletion.confirmed(null, spent, PAYER, true), "No provenance from a copied spent record");
        var wrongSite = new TrialState(BOSS, PAYER, TEAM, anchor, city, 11, TrialState.Stage.SPENT);
        require(!TrialCompletion.confirmed(before, wrongSite, PAYER, true), "Changing the native encounter invalidates the witness");
        var nbt = new CompoundTag();
        spent.write(nbt);
        require(spent.equals(TrialState.read(nbt, BOSS)) && TrialState.read(nbt, TEAM) == null,
            "Original compatible trial save remains identity-bound");

        var dist = FMLLoader.class.getDeclaredField("dist");
        require(dist.trySetAccessible(), "Detached loader distribution");
        dist.set(null, Dist.DEDICATED_SERVER);
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        var mods = ModList.of(List.of(), List.of());
        var loaded = ModList.class.getDeclaredMethod("setLoadedMods", List.class);
        require(loaded.trySetAccessible(), "Detached mod list");
        loaded.invoke(mods, List.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        var ops = RegistryOps.create(JsonOps.INSTANCE, RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY));
        var advancement = Advancement.CODEC.parse(ops, JsonParser.parseString(Files.readString(Path.of(args[0])))).getOrThrow();
        require(advancement.criteria().size() == 1 && advancement.rewards().equals(AdvancementRewards.EMPTY),
            "One native acknowledgement criterion and no rewards");
        require(advancement.criteria().get(TrialCompletion.CRITERION).trigger() == CriteriaTriggers.IMPOSSIBLE,
            "No ordinary advancement event can satisfy personal proof");

        var initial = SNBT.readLines(Files.readAllLines(Path.of(args[1])));
        var revised = SNBT.readLines(Files.readAllLines(Path.of(args[2])));
        var localized = SNBT.readLines(Files.readAllLines(Path.of(args[3])));
        var quests = revised.getList("quests", Tag.TAG_COMPOUND);
        var original = initial.getList("quests", Tag.TAG_COMPOUND);
        require(quests.size() == 4 && original.size() == quests.size(), "Four original optional steps retained");
        for (int i = 0; i < quests.size(); i++) {
            require(quests.getCompound(i).getString("id").equals(original.getCompound(i).getString("id")),
                "Original quest identity");
            if (i < quests.size() - 1) {
                require(quests.getCompound(i).equals(original.getCompound(i)), "Earlier tutorial step unchanged");
            }
        }
        var finalQuest = quests.getCompound(3);
        var prior = original.getCompound(3).getList("tasks", Tag.TAG_COMPOUND).getCompound(0);
        var step = finalQuest.getList("tasks", Tag.TAG_COMPOUND).getCompound(0);
        require(finalQuest.getBoolean("optional") && !finalQuest.contains("rewards")
            && !step.getString("id").equals(prior.getString("id")) && step.getString("type").equals("advancement")
            && step.getString("advancement").equals(TrialCompletion.MILESTONE.toString())
            && step.getString("criterion").equals(TrialCompletion.CRITERION), "Fresh final task uses actual native criterion");
        require(localized.getList("quest." + finalQuest.getString("id") + ".quest_desc", Tag.TAG_STRING).size() == 3,
            "Valid English native payout explanation");
        System.out.println("PASS native death transition policy, original boss NBT, real advancement codec, and exact FTB task migration");
    }

    private static void require(boolean condition, String description) {
        if (!condition) throw new AssertionError(description);
    }
}
