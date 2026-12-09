import com.electronwill.nightconfig.core.CommentedConfig;
import com.google.gson.JsonElement;
import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import cy.jdkdigital.productivebees.common.crafting.ingredient.BeeIngredient;
import cy.jdkdigital.productivebees.common.crafting.ingredient.BeeIngredientFactory;
import cy.jdkdigital.productivebees.common.crafting.ingredient.ComponentIngredient;
import cy.jdkdigital.productivebees.common.recipe.AdvancedBeehiveRecipe;
import cy.jdkdigital.productivebees.common.recipe.BeeConversionRecipe;
import cy.jdkdigital.productivebees.common.recipe.CentrifugeRecipe;
import cy.jdkdigital.productivebees.setup.BeeReloadListener;
import cy.jdkdigital.productivebees.util.BeeCreator;
import cy.jdkdigital.productivebees.util.BeeHelper.IdentifierInventory;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import net.minecraft.SharedConstants;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.Registry;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.RegistryOps;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.packs.PackLocationInfo;
import net.minecraft.server.packs.PackType;
import net.minecraft.server.packs.PathPackResources;
import net.minecraft.server.packs.repository.PackSource;
import net.minecraft.server.packs.resources.MultiPackResourceManager;
import net.minecraft.server.packs.resources.ResourceManager;
import net.minecraft.util.profiling.InactiveProfiler;
import net.minecraft.util.profiling.ProfilerFiller;
import net.minecraft.world.entity.EntityType;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.crafting.RecipeInput;
import net.minecraft.world.level.material.Fluid;
import net.minecraft.world.level.material.WaterFluid;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.config.IConfigSpec;
import net.neoforged.fml.config.ModConfig;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.common.ModConfigSpec;
import net.neoforged.neoforge.common.crafting.IngredientType;
import net.neoforged.neoforge.registries.NeoForgeRegistries;

class AmbrosiumApiaryNativeFixture {
    private static final ResourceLocation AMBROSIUM = id("atmx_ambrosium_apiary:ambrosium");
    private static final ResourceLocation GLOWING = id("productivebees:glowing");
    private static final String BLOCK = "aether:ambrosium_block";
    private static final String GEM = "aether:ambrosium_shard";

    public static void main(String[] args) throws Exception {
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
        loadProductiveLibDefaults();

        var items = (MappedRegistry<Item>) BuiltInRegistries.ITEM;
        items.unfreeze();
        var blockItem = registerItem(items, BLOCK);
        var gem = registerItem(items, GEM);
        var combItem = registerItem(items, "productivebees:configurable_honeycomb");
        items.freeze();
        var fluids = (MappedRegistry<Fluid>) BuiltInRegistries.FLUID;
        fluids.unfreeze();
        var honey = Registry.register(fluids, id("productivebees:honey"), new WaterFluid.Source());
        fluids.freeze();
        var components = (MappedRegistry<DataComponentType<?>>) BuiltInRegistries.DATA_COMPONENT_TYPE;
        components.unfreeze();
        var beeType = Registry.register(components, id("productivebees:bee_type"),
            DataComponentType.<ResourceLocation>builder().persistent(ResourceLocation.CODEC)
                .networkSynchronized(ResourceLocation.STREAM_CODEC).build());
        components.freeze();
        var componentType = (MappedRegistry<IngredientType<?>>) NeoForgeRegistries.INGREDIENT_TYPES;
        componentType.unfreeze();
        Registry.register(componentType, id("productivebees:component"), new IngredientType<>(ComponentIngredient.CODEC));
        componentType.freeze();

        var location = new PackLocationInfo("ambrosium-fixture", Component.literal("Detached production data"),
            PackSource.DEFAULT, Optional.empty());
        var root = Path.of(args[0]);
        var namespace = "atmx_ambrosium_apiary";
        var prepare = BeeReloadListener.class.getDeclaredMethod("prepare", ResourceManager.class, ProfilerFiller.class);
        prepare.setAccessible(true);
        try (var pack = new PathPackResources(location, root);
             var manager = new MultiPackResourceManager(PackType.SERVER_DATA, List.of(pack))) {
            var definitions = (Map<?, ?>) prepare.invoke(BeeReloadListener.INSTANCE, manager, InactiveProfiler.INSTANCE);
            require(definitions.keySet().equals(Set.of(AMBROSIUM)), "Native Bee reload discovers exactly the project species");
            var data = BeeCreator.create(AMBROSIUM, ((JsonElement) definitions.get(AMBROSIUM)).getAsJsonObject());
            require(data.getString("id").equals(AMBROSIUM.toString()) && data.getString("flowerBlock").equals(BLOCK)
                && data.getString("breedingItem").equals(BLOCK) && data.getString("renderer").equals("default_crystal"),
                "Native bee identity, stock model, exact habitat and native breeding cost");
        }
        // Use the two exact observed bee identities with detached entity surrogates.
        BeeIngredientFactory.getOrCreateList();
        BeeIngredientFactory.addBee(GLOWING.toString(), new BeeIngredient(EntityType.BEE, GLOWING, true));
        BeeIngredientFactory.addBee(AMBROSIUM.toString(), new BeeIngredient(EntityType.BEE, AMBROSIUM, true));
        var registry = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
        var ops = RegistryOps.create(JsonOps.INSTANCE, registry);
        var recipes = root.resolve("data").resolve(namespace).resolve("recipe");
        var conversion = new BeeConversionRecipe.Serializer().codec().codec().parse(ops, read(recipes, "bee_conversion")).getOrThrow();
        require(conversion.matches(new IdentifierInventory(GLOWING.toString(), BLOCK), null)
            && !conversion.matches(new IdentifierInventory(GLOWING.toString(), GEM), null)
            && !conversion.matches(new IdentifierInventory(AMBROSIUM.toString(), BLOCK), null)
            && conversion.item.test(new ItemStack(blockItem)) && conversion.chance == 1.0f
            && conversion.result.get().getBeeType().equals(AMBROSIUM), "Native exact first conversion with no loose-shard or wrong-bee path");

        var hive = new AdvancedBeehiveRecipe.Serializer().codec().codec().parse(ops, read(recipes, "bee_produce")).getOrThrow();
        require(hive.matches(new IdentifierInventory(AMBROSIUM.toString()), null)
            && !hive.matches(new IdentifierInventory(GLOWING.toString()), null), "Native hive recipe selects only Ambrosium Bee");
        var hiveOutput = hive.getRecipeOutputs();
        require(hiveOutput.size() == 1, "Exactly one typed honeycomb output");
        var comb = hiveOutput.keySet().iterator().next();
        require(comb.is(combItem) && AMBROSIUM.equals(comb.get(beeType)), "Native typed hive output");
        var wrongComb = comb.copy();
        wrongComb.set(beeType, GLOWING);

        var centrifuge = new CentrifugeRecipe.Serializer().codec().codec().parse(ops, read(recipes, "centrifuge")).getOrThrow();
        require(centrifuge.matches(new CentrifugeInput(comb), null)
            && !centrifuge.matches(new CentrifugeInput(wrongComb), null)
            && !centrifuge.matches(new CentrifugeInput(new ItemStack(combItem)), null), "Native centrifuge requires the exact typed comb");
        var payout = centrifuge.getRecipeOutputs();
        require(payout.size() == 1 && centrifuge.getFluidOutputs().getFluid() == honey
            && centrifuge.getFluidOutputs().getAmount() == 100,
            "Only the ordinary shard as solid output plus the native 100 mB honey default");
        var output = payout.entrySet().iterator().next();
        require(output.getKey().is(gem) && output.getKey().getCount() == 1 && output.getValue().chance() == 0.5f,
            "Native one-shard, 50-percent recipe chance");
        System.out.println("PASS native Ambrosium bee discovery, conversion, typed production and centrifuge readback");
    }

    private static void loadProductiveLibDefaults() throws ReflectiveOperationException {
        var field = cy.jdkdigital.productivelib.Config.class.getDeclaredField("SPEC");
        field.setAccessible(true);
        var spec = (ModConfigSpec) field.get(null);
        var values = CommentedConfig.inMemory();
        spec.correct(values);
        var loaded = Class.forName("net.neoforged.fml.config.LoadedConfig")
            .getDeclaredConstructor(CommentedConfig.class, Path.class, ModConfig.class);
        loaded.setAccessible(true);
        spec.acceptConfig((IConfigSpec.ILoadedConfig) loaded.newInstance(values, null, null));
    }

    private static JsonElement read(Path recipes, String type) throws Exception {
        return JsonParser.parseString(Files.readString(recipes.resolve(type).resolve("ambrosium.json")));
    }

    private static ResourceLocation id(String value) {
        return ResourceLocation.parse(value);
    }

    private static Item registerItem(Registry<Item> items, String key) {
        return Registry.register(items, id(key), new Item(new Item.Properties()));
    }

    private record CentrifugeInput(ItemStack input) implements RecipeInput {
        @Override
        public ItemStack getItem(int slot) {
            return slot == 1 ? input : ItemStack.EMPTY;
        }

        @Override
        public int size() {
            return 2;
        }
    }

    private static void require(boolean valid, String description) {
        if (!valid) throw new AssertionError(description);
    }
}
