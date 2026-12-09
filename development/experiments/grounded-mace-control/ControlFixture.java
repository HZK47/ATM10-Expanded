package dev.atmx.groundmace;

import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import dev.ftb.mods.ftblibrary.snbt.SNBT;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.advancements.Advancement;
import net.minecraft.advancements.AdvancementRewards;
import net.minecraft.advancements.CriteriaTriggers;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.RegistryOps;
import net.minecraft.server.Bootstrap;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;

final class ControlFixture {
    public static void main(String[] args) throws Exception {
        var ground = MaceControl.Mode.GROUNDED;
        var air = MaceControl.Mode.AERIAL;
        require(MaceControl.select(true, false, false, false, 1, 6, 9) == ground, "Positive charged Braced Impact");
        require(MaceControl.select(true, false, false, false, 0.99F, 6, 9) == null, "No spam, even with another bonus");
        require(MaceControl.select(true, false, false, false, 1, 6, 6) == null, "No ground credit outside the existing positive bonus");
        require(MaceControl.select(false, false, false, true, 0.6F, 25, 25) == air, "Native airborne smash has its own entry");
        require(MaceControl.select(false, false, false, false, 1, 8, 8) == null, "Airborne ordinary hit does not count");
        require(MaceControl.select(false, false, true, true, 1, 25, 25) == null, "Active glide stays outside native finish");
        require(MaceControl.select(false, true, false, true, 1, 25, 25) == null, "No riding credit");
        require(MaceControl.select(true, false, false, false, Float.POSITIVE_INFINITY, 6, 9) == null,
            "Malformed charge does not count as full");
        require(MaceControl.select(false, false, false, true, 1, -1, 25) == null, "Require positive native damage");
        require(MaceControl.select(false, false, false, true, 1, 25, Float.NaN) == null, "Reject invalid adjusted damage");
        require(MaceControl.healthDebited(true, 12, 0) && MaceControl.healthDebited(true, 12, 11.5F),
            "Both a real damaged survivor and a lethal hit count");
        require(!MaceControl.healthDebited(false, 12, 3) && !MaceControl.healthDebited(true, 12, 12)
            && !MaceControl.healthDebited(true, Float.NaN, 12), "Canceled, absorbed, or invalid hits hold");

        var dist = FMLLoader.class.getDeclaredField("dist");
        require(dist.trySetAccessible(), "Exact detached distribution field");
        dist.set(null, Dist.DEDICATED_SERVER);
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        var mods = ModList.of(List.of(), List.of());
        var loaded = ModList.class.getDeclaredMethod("setLoadedMods", List.class);
        require(loaded.trySetAccessible(), "Exact detached mod list");
        loaded.invoke(mods, List.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();

        var ops = RegistryOps.create(JsonOps.INSTANCE, RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY));
        var quests = SNBT.readLines(Files.readAllLines(Path.of(args[0]))).getList("quests", Tag.TAG_COMPOUND);
        var english = SNBT.readLines(Files.readAllLines(Path.of(args[1])));
        require(quests.size() == 3, "One gear primer and two personal action objectives");
        var gear = quests.getCompound(0);
        var acquire = gear.getList("tasks", Tag.TAG_COMPOUND).getCompound(0);
        require(acquire.getCompound("item").getString("id").equals("minecraft:mace")
            && !acquire.getBoolean("consume_items"), "Ordinary vanilla mace leaves undiminished");
        for (int i = 1; i < quests.size(); i++) {
            var quest = quests.getCompound(i);
            var advancement = Advancement.CODEC
                .parse(ops, JsonParser.parseString(Files.readString(Path.of(args[i+1])))).getOrThrow();
            var type = i == 1 ? ground : air;
            var task = quest.getList("tasks", Tag.TAG_COMPOUND).getCompound(0);
            require(quest.getBoolean("optional") && !quest.contains("rewards")
                && quest.getList("dependencies", Tag.TAG_STRING).getString(0).equals(gear.getString("id")),
                "Native control objectives are optional parallel routes with no payout");
            require(task.getString("type").equals("advancement") && task.getString("advancement").equals(type.id.toString())
                && task.getString("criterion").equals(MaceControl.CRITERION), "Exact personal action criterion");
            require(advancement.criteria().size() == 1 && advancement.rewards().equals(AdvancementRewards.EMPTY)
                && advancement.criteria().get(MaceControl.CRITERION).trigger() == CriteriaTriggers.IMPOSSIBLE,
                "Only an authenticated native callback can publish each achievement");
            require(english.getList("quest." + quest.getString("id") + ".quest_desc", Tag.TAG_STRING).size() == 3,
                "Native English teaching and troubleshooting text");
        }
        System.out.println("PASS exact grounded and aerial eligibility, positive health debit, native advancement and FTB quest codecs");
    }

    private static void require(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
