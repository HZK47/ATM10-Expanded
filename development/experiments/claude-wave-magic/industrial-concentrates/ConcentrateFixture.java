package dev.atmx.industrialbrewing;

import java.util.LinkedHashMap;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.core.Holder;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.flag.FeatureFlags;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.alchemy.Potion;
import net.minecraft.world.item.alchemy.PotionBrewing;
import net.minecraft.world.item.alchemy.PotionContents;
import net.minecraft.world.item.alchemy.Potions;

/**
 * Detached check of the packaged RecipeChoice enum against the vanilla 1.21.1 brewing registry.
 * It proves the saved IDs and commands, that each new batch is a real native mix of its plain
 * base potion and charged reagent, and that the controller accepts only the exact drinkable result.
 */
public final class ConcentrateFixture {
    private static final Map<String, String> COMMANDS = new LinkedHashMap<>();

    static {
        COMMANDS.put("minecraft:swiftness", "swiftness");
        COMMANDS.put("minecraft:night_vision", "night_vision");
        COMMANDS.put("atmxalchemy:dive_survey_study", "dive_study");
        COMMANDS.put("atmxalchemy:dive_survey_renewal", "dive_renewal");
        COMMANDS.put("atmxalchemy:field_quarry", "quarry");
        COMMANDS.put("atmxalchemy:field_aerial", "aerial");
        COMMANDS.put("atmxalchemy:field_arcane", "arcane");
        COMMANDS.put("atmxalchemy:field_antidote", "antidote");
        COMMANDS.put("minecraft:strength", "strength");
        COMMANDS.put("minecraft:healing", "healing");
        COMMANDS.put("minecraft:strong_strength", "strong_strength");
        COMMANDS.put("minecraft:long_strength", "long_strength");
        COMMANDS.put("minecraft:strong_healing", "strong_healing");
        COMMANDS.put("minecraft:strong_swiftness", "strong_swiftness");
        COMMANDS.put("minecraft:long_swiftness", "long_swiftness");
        COMMANDS.put("minecraft:long_night_vision", "long_night_vision");
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        var builder = new PotionBrewing.Builder(FeatureFlags.DEFAULT_FLAGS);
        PotionBrewing.addVanillaMixes(builder);
        var brewing = builder.build();

        var type = Class.forName("dev.atmx.industrialbrewing.IndustrialBrewing$RecipeChoice");
        var byId = type.getDeclaredMethod("byId", String.class);
        var command = type.getDeclaredMethod("command");
        byId.setAccessible(true);
        command.setAccessible(true);
        require(type.getEnumConstants().length == COMMANDS.size(), "exact saved recipe roster");
        for (var entry : COMMANDS.entrySet()) {
            var choice = byId.invoke(null, entry.getKey());
            require(choice != null && entry.getValue().equals(command.invoke(choice)), entry.getKey());
        }
        // The first ten entries keep their 0.1.9 order, so earlier enum ordinals are unchanged.
        var ids = COMMANDS.keySet().toArray(String[]::new);
        var idField = type.getDeclaredField("id");
        idField.setAccessible(true);
        for (int index = 0; index < ids.length; index++) {
            require(ids[index].equals(idField.get(type.getEnumConstants()[index])), "ordinal " + index);
        }
        // Vanilla has no such mixes; the catalog must not invent them.
        for (var absent : new String[]{"minecraft:strong_night_vision", "minecraft:long_healing",
                "minecraft:turtle_master", "minecraft:strong_turtle_master", "minecraft:regeneration"}) {
            require(byId.invoke(null, absent) == null, "unexpected recipe " + absent);
        }

        verify(type, byId.invoke(null, "minecraft:strong_strength"), brewing, Items.GLOWSTONE_DUST,
                Potions.STRENGTH, Potions.STRONG_STRENGTH, Potions.LONG_STRENGTH);
        verify(type, byId.invoke(null, "minecraft:long_strength"), brewing, Items.REDSTONE,
                Potions.STRENGTH, Potions.LONG_STRENGTH, Potions.STRONG_STRENGTH);
        verify(type, byId.invoke(null, "minecraft:strong_healing"), brewing, Items.GLOWSTONE_DUST,
                Potions.HEALING, Potions.STRONG_HEALING, Potions.HEALING);
        verify(type, byId.invoke(null, "minecraft:strong_swiftness"), brewing, Items.GLOWSTONE_DUST,
                Potions.SWIFTNESS, Potions.STRONG_SWIFTNESS, Potions.LONG_SWIFTNESS);
        verify(type, byId.invoke(null, "minecraft:long_swiftness"), brewing, Items.REDSTONE,
                Potions.SWIFTNESS, Potions.LONG_SWIFTNESS, Potions.STRONG_SWIFTNESS);
        verify(type, byId.invoke(null, "minecraft:long_night_vision"), brewing, Items.REDSTONE,
                Potions.NIGHT_VISION, Potions.LONG_NIGHT_VISION, Potions.NIGHT_VISION);
        System.out.println("PASS sixteen exact saved IDs, commands and ordinals; six native Glowstone or Redstone"
                + " mixes from exact plain bases; exact drinkable concentrate or extended output only");
    }

    private static void verify(Class<?> type, Object choice, PotionBrewing brewing, Item reagent,
                               Holder<Potion> base, Holder<Potion> expected, Holder<Potion> sibling)
            throws ReflectiveOperationException {
        var input = type.getDeclaredMethod("input");
        var matches = type.getDeclaredMethod("matchesOutput", ItemStack.class);
        var charge = type.getDeclaredField("ingredient");
        var nativeReagent = type.getDeclaredField("nativeReagent");
        input.setAccessible(true);
        matches.setAccessible(true);
        charge.setAccessible(true);
        nativeReagent.setAccessible(true);

        var baseStack = (ItemStack) input.invoke(choice);
        var ingredient = new ItemStack(reagent);
        require(ItemStack.matches(baseStack, bottle(Items.POTION, base)), "plain drinkable base");
        require(charge.get(choice) == reagent && nativeReagent.get(choice) == reagent, "native reagent is the charge");
        require(!reagent.hasCraftingRemainingItem(), "reagent leaves a remainder");
        require(brewing.isIngredient(ingredient) && brewing.hasMix(baseStack, ingredient), "native mix exists");
        var output = brewing.mix(ingredient, baseStack);
        require(ItemStack.matches(output, bottle(Items.POTION, expected)), "native result is the expected bottle");
        require((boolean) matches.invoke(choice, output), "controller rejects native result");
        for (var substitute : new ItemStack[]{
                bottle(Items.POTION, base), bottle(Items.POTION, sibling), bottle(Items.POTION, Potions.AWKWARD),
                bottle(Items.SPLASH_POTION, expected), bottle(Items.LINGERING_POTION, expected)
        }) {
            if (ItemStack.matches(substitute, output)) continue;
            require(!(boolean) matches.invoke(choice, substitute), "controller accepts alternate output");
        }
        // An already-concentrated or extended bottle is not a valid base for a second pass.
        require(!ItemStack.matches(baseStack, bottle(Items.POTION, expected)), "result is not its own base");
    }

    private static ItemStack bottle(Item item, Holder<Potion> potion) {
        return PotionContents.createItemStack(item, potion);
    }

    private static void require(boolean condition, String reason) {
        if (!condition) {
            throw new AssertionError(reason);
        }
    }
}
