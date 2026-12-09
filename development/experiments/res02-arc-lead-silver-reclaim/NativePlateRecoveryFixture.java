import blusunrize.immersiveengineering.api.crafting.ArcFurnaceRecipe;
import blusunrize.immersiveengineering.api.crafting.MultiblockRecipe.RecipeMultiplier;
import blusunrize.immersiveengineering.api.utils.SetRestrictedField;
import blusunrize.immersiveengineering.common.crafting.serializers.ArcFurnaceRecipeSerializer;
import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.core.Holder;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.NonNullList;
import net.minecraft.core.Registry;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.RegistryOps;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.tags.TagKey;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.RecipeType;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;

@SuppressWarnings("deprecation")
final class NativePlateRecoveryFixture {
    public static void main(String[] args) throws Exception {
        var config = JsonParser.parseString(Files.readString(Path.of(args[0]))).getAsJsonObject();
        var distribution = FMLLoader.class.getDeclaredField("dist");
        require(distribution.trySetAccessible(), "Detached loader distribution");
        distribution.set(null, Dist.DEDICATED_SERVER);
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        var mods = ModList.of(List.of(), List.of());
        var loaded = ModList.class.getDeclaredMethod("setLoadedMods", List.class);
        require(loaded.trySetAccessible(), "Detached mod registry");
        loaded.invoke(mods, List.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();

        // Register the exact selected IDs only in this JVM. Neither provider nor world is started.
        var registry = (MappedRegistry<Item>) BuiltInRegistries.ITEM;
        registry.unfreeze();
        var tags = new HashMap<TagKey<Item>, List<Holder<Item>>>();
        var suppliers = new HashMap<String, List<Item>>();
        var ingots = new HashMap<String, Item>();
        for (var row : config.entrySet()) {
            var grade = row.getKey();
            var holders = new ArrayList<Holder<Item>>();
            var plates = new ArrayList<Item>();
            for (var member : row.getValue().getAsJsonObject().getAsJsonArray("members")) {
                var key = ResourceKey.create(Registries.ITEM, id(member.getAsString()));
                plates.add(Registry.register(registry, key, new Item(new Item.Properties())));
                holders.add(registry.getHolderOrThrow(key));
            }
            require(!plates.isEmpty(), "The exact ordinary grade must have a plate supplier");
            tags.put(TagKey.create(Registries.ITEM, id("c:plates/" + grade)), holders);
            suppliers.put(grade, plates);
            ingots.put(grade, Registry.register(registry, id("alltheores:" + grade + "_ingot"),
                                               new Item(new Item.Properties())));
        }
        registry.freeze();
        registry.bindTags(tags);
        var types = (MappedRegistry<RecipeType<?>>) BuiltInRegistries.RECIPE_TYPE;
        types.unfreeze();
        Registry.register(types, id("immersiveengineering:arc_furnace"), new RecipeType<ArcFurnaceRecipe>() {});
        types.freeze();
        var multipliers = SetRestrictedField.class.getDeclaredField("value");
        require(multipliers.trySetAccessible(), "Detached native recipe multipliers");
        multipliers.set(ArcFurnaceRecipe.MULTIPLIERS, new RecipeMultiplier(() -> 1, () -> 1));

        var codec = new ArcFurnaceRecipeSerializer().codec().codec();
        var ops = RegistryOps.create(JsonOps.INSTANCE,
            RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY));
        var blank = NonNullList.withSize(4, ItemStack.EMPTY);
        var filled = NonNullList.withSize(4, new ItemStack(Items.COAL, 64));
        for (var row : config.entrySet()) {
            var grade = row.getKey();
            var nativeRecipe = row.getValue().getAsJsonObject();
            var old = codec.parse(ops, nativeRecipe.get("stock")).getOrThrow();
            var fixed = codec.parse(ops, nativeRecipe.get("fixed")).getOrThrow();
            require(old.additives.size() == 1 && fixed.additives.isEmpty(), "Only malformed additive changed");
            require(fixed.input.getCount() == 1 && fixed.slag.get().isEmpty() && fixed.secondaryOutputs.isEmpty(),
                    "Exact one paid plate with no byproducts");
            require(fixed.getBaseTime() == 100 && fixed.getTotalProcessTime() == 100
                    && fixed.getBaseEnergy() == 51200 && fixed.getTotalProcessEnergy() == 51200,
                    "Original nominal native cost");
            for (var plate : suppliers.get(grade)) {
                var input = new ItemStack(plate);
                require(!old.matches(input, blank) && !old.matches(input, filled), "Stock empty placeholder is impossible");
                require(fixed.matches(input, blank), "Corrected grade accepts its ordinary plate");
                for (long seed : new long[] { Long.MIN_VALUE, 0, 1, Long.MAX_VALUE }) {
                    var output = fixed.generateActualOutput(input, blank, seed);
                    require(output.size() == 1 && output.getFirst().is(ingots.get(grade))
                            && output.getFirst().getCount() == 1, "Exact same-grade output for every sample seed");
                }
            }
            for (var other : suppliers.entrySet()) {
                if (other.getKey().equals(grade)) continue;
                for (var plate : other.getValue()) {
                    require(!fixed.matches(new ItemStack(plate), blank), "Other grade refused");
                }
            }
            require(!fixed.matches(ItemStack.EMPTY, blank) && !fixed.matches(new ItemStack(ingots.get(grade)), blank)
                    && !fixed.matches(new ItemStack(Items.RAW_IRON), blank), "Empty, ingot and unrelated ore refused");
        }
        System.out.println("PASS native Arc Furnace fixed 1:1 Lead and Silver, malformed stock and wrong grades refused");
    }

    private static ResourceLocation id(String key) {
        return ResourceLocation.parse(key);
    }

    private static void require(boolean condition, String detail) {
        if (!condition) throw new AssertionError(detail);
    }
}
