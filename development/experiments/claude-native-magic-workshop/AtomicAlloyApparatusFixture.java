import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.hollingsworth.arsnouveau.common.crafting.recipes.EnchantingApparatusRecipe;
import com.mojang.serialization.JsonOps;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.Registry;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.RegistryOps;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.crafting.Ingredient;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;

/**
 * Parses the project's Atomic Alloy Apparatus recipe with Ars Nouveau's own recipe codec.
 * Arguments: the project recipe, a stock Ars Apparatus recipe (control), the Malum route (must be rejected).
 * Providers' items are registered as stubs because the fixture checks the codec contract, not the items.
 */
final class AtomicAlloyApparatusFixture {
    private static final List<String> STUB_ITEMS = List.of(
        "ars_nouveau:manipulation_essence", "ars_nouveau:earth_essence", "ars_nouveau:abjuration_essence",
        "ars_nouveau:source_gem", "ars_nouveau:warp_scroll", "mekanism:alloy_atomic");

    public static void main(String[] args) throws Exception {
        var distribution = FMLLoader.class.getDeclaredField("dist");
        distribution.setAccessible(true);
        distribution.set(null, Dist.DEDICATED_SERVER);
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        var mods = ModList.of(List.of(), List.of());
        var loaded = ModList.class.getDeclaredMethod("setLoadedMods", List.class);
        loaded.setAccessible(true);
        loaded.invoke(mods, List.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();

        var items = (MappedRegistry<Item>) BuiltInRegistries.ITEM;
        items.unfreeze();
        for (String id : STUB_ITEMS) {
            Registry.register(items, ResourceLocation.parse(id), new Item(new Item.Properties()));
        }
        items.freeze();

        var ops = RegistryOps.create(JsonOps.INSTANCE, RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY));
        var codec = EnchantingApparatusRecipe.Serializer.CODEC.codec();
        JsonObject ours = read(args[0]);

        // 1. The project recipe decodes with the provider codec and every field carries the intended value.
        var recipe = codec.parse(ops, ours).getOrThrow();
        check(recipe.reagent().equals(Ingredient.CODEC.parse(ops, json("{\"tag\":\"mekanism:alloys/reinforced\"}")).getOrThrow()),
            "Reagent must be the exact earned Reinforced Alloy tag the industrial recipe consumes");
        check(recipe.pedestalItems().size() == 4, "Four pedestal reagents");
        check(recipe.getResultItem(null).getItem() == BuiltInRegistries.ITEM.get(ResourceLocation.parse("mekanism:alloy_atomic"))
            && recipe.getResultItem(null).getCount() == 1, "One Atomic Alloy");
        check(recipe.sourceCost() == 3000 && recipe.consumesSource(), "Source is charged on every craft");
        check(!recipe.keepNbtOfReagent(), "The reagent is consumed, not carried through");

        // 2. Re-encoding and decoding returns the same recipe, so no field is silently dropped.
        JsonElement encoded = codec.encodeStart(ops, recipe).getOrThrow();
        var again = codec.parse(ops, encoded).getOrThrow();
        check(again.reagent().equals(recipe.reagent()) && again.pedestalItems().equals(recipe.pedestalItems())
            && again.sourceCost() == recipe.sourceCost() && again.keepNbtOfReagent() == recipe.keepNbtOfReagent()
            && ItemStackEquals.same(again.result(), recipe.result()), "Codec round trip changed the recipe");

        // 3. Every field is required by the native codec: omit each one in turn and expect rejection.
        for (String field : List.of("reagent", "pedestalItems", "result", "sourceCost", "keepNbtOfReagent")) {
            JsonObject broken = ours.deepCopy();
            broken.remove(field);
            check(codec.parse(ops, broken).result().isEmpty(), "Codec accepted a recipe without " + field);
        }
        JsonObject unknown = ours.deepCopy();
        unknown.getAsJsonArray("pedestalItems").add(json("{\"item\":\"ars_nouveau:not_a_real_item\"}"));
        check(codec.parse(ops, unknown).result().isEmpty(), "Codec accepted an unknown pedestal item");

        // 4. A stock Ars Apparatus recipe decodes with the same codec, so ours uses the stock format.
        var stock = codec.parse(ops, read(args[1])).getOrThrow();
        check(stock.sourceCost() == 1000, "Control recipe is the stock 1,000 Source warp scroll copy");

        // 5. The Malum spirit infusion route belongs to a different codec and is not an Apparatus recipe.
        check(codec.parse(ops, read(args[2])).result().isEmpty(), "Apparatus codec must reject the Malum route's fields");

        System.out.println("PASS native Ars Nouveau Enchanting Apparatus codec, required fields, round trip and Malum contrast");
    }

    private static JsonObject read(String path) throws Exception {
        return JsonParser.parseString(Files.readString(Path.of(path))).getAsJsonObject();
    }

    private static JsonElement json(String text) {
        return JsonParser.parseString(text);
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    private static final class ItemStackEquals {
        static boolean same(net.minecraft.world.item.ItemStack left, net.minecraft.world.item.ItemStack right) {
            return net.minecraft.world.item.ItemStack.matches(left, right);
        }
    }
}
