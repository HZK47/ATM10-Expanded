import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import dev.atmx.ironfurnaces.conservation.GeneratorBudget;
import dev.latvian.mods.kubejs.core.RecipeLikeKJS;
import dev.latvian.mods.kubejs.recipe.KubeRecipe;
import dev.latvian.mods.kubejs.recipe.filter.IDFilter;
import dev.latvian.mods.kubejs.recipe.filter.RecipeFilter;
import dev.latvian.mods.kubejs.recipe.filter.RecipeMatchContext;
import dev.latvian.mods.kubejs.util.RegistryAccessContainer;
import dev.latvian.mods.kubejs.util.RegistryOpsContainer;
import dev.latvian.mods.rhino.ContextFactory;
import ironfurnaces.init.Registration;
import ironfurnaces.recipes.GeneratorRecipe;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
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
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.RecipeHolder;
import net.minecraft.world.item.crafting.RecipeManager;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.item.crafting.SingleRecipeInput;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.registries.DeferredHolder;

class PrismarineFuelFixture {
    private static final String PREFIX = "ironfurnaces:generator_blasting/";
    private static final ResourceLocation PRISMARINE = ResourceLocation.parse(PREFIX + "prismarine");

    public static void main(String[] args) throws Exception {
        bootstrap();
        var type = bindGeneratorType();
        var access = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
        var ops = RegistryOps.create(JsonOps.INSTANCE, access);
        var codec = new GeneratorRecipe.Serializer<>().codec().codec();
        var manager = new RecipeManager(access);
        var shard = new SingleRecipeInput(new ItemStack(Items.PRISMARINE_SHARD));
        var script = Path.of(args[0]);
        var filter = nativeScriptFilter(script);
        require(filter.test(context(PRISMARINE))
                && !filter.test(context(ResourceLocation.parse("other:generator_blasting/prismarine")))
                && !filter.test(context(ResourceLocation.parse(PREFIX + "prismarine_extra"))),
                "Native KubeJS filter must match only the exact owning ID");

        var recipes = new ArrayList<RecipeHolder<?>>();
        try (var files = Files.list(Path.of(args[1]))) {
            for (var file : files.sorted().toList()) {
                String leaf = file.getFileName().toString().replaceFirst("\\.json$", "");
                var value = codec.parse(ops, JsonParser.parseString(Files.readString(file))).getOrThrow();
                recipes.add(new RecipeHolder<>(ResourceLocation.parse(PREFIX + leaf), value));
            }
        }
        require(recipes.size() == 12, "Exact selected generator recipe family");
        manager.replaceRecipes(recipes);
        var cached = manager.getRecipeFor(type, shard, null).orElseThrow();
        require(cached.id().equals(PRISMARINE) && cached.value().getEnergy() == 27000, "Selected 27,000 FE recipe");
        require(manager.getRecipeFor(type, new SingleRecipeInput(new ItemStack(Items.QUARTZ)), null).orElseThrow()
            .value().getEnergy() == 4500, "Selected unrelated Quartz burn");

        var held = recipes.stream().filter(r -> !filter.test(context(r.id()))).toList();
        manager.replaceRecipes(held);
        require(held.size() == 11 && manager.byKey(PRISMARINE).isEmpty()
            && manager.getRecipeFor(type, shard, null, cached.id()).isEmpty() && manager.getRecipeFor(type, shard, null).isEmpty(),
            "Exact ID removal leaves no ordinary or cached Prismarine fuel");
        for (var recipe : held) {
            require(manager.byKey(recipe.id()).orElseThrow() == recipe, "Each other recipe and energy value survives");
        }

        var publisher = codec.parse(ops, JsonParser.parseString(Files.readString(Path.of(args[2])))).getOrThrow();
        require(publisher.getEnergy() == 40000 && publisher.matches(shard, null), "Stock fallback would yield 40,000 FE");
        require(filter.test(context(new RecipeHolder<>(PRISMARINE, publisher).id())), "The held ID also excludes stock fallback");

        require(GeneratorBudget.balanceAfterDelivery(1000, 80000, 5000, 100.0, 2700) == 3000,
            "A previously debited 54,000 FE lot still delivers its exact remaining 2,000 FE");
        require(GeneratorBudget.balanceAfterDelivery(1000, 80000, 5000, 0.0, 2700) == 1000,
            "A spent lot cannot credit again");
        System.out.println("PASS exact Rhino and KubeJS ID filter, 12 native fuel codecs, stale-cache rejection and paid-burn continuity");
    }

    private static RecipeFilter nativeScriptFilter(Path script) throws Exception {
        var cx = new ContextFactory().enter();
        var scope = cx.initSafeStandardObjects();
        cx.evaluateString(scope, """
                var removed = [];
                var ServerEvents = { recipes: callback => callback({remove: filter => removed.push(filter)}) };
                """, "detached-events", 1, null);
        cx.evaluateString(scope, Files.readString(script), "fuel-hold", 1, null);
        var captured = cx.evaluateString(scope, """
                if (removed.length !== 1 || Object.keys(removed[0]).join(',') !== 'id') {
                    throw new Error('Expected exactly one ID-only removal');
                }
                removed[0];
                """, "readback", 1, null);
        var filter = RecipeFilter.wrap(cx, captured);
        require(filter instanceof IDFilter exact && exact.id.equals(PRISMARINE),
            "Rhino object selects the exact native ID filter");
        return filter;
    }

    private static RecipeMatchContext context(ResourceLocation id) {
        var recipe = new KubeRecipe();
        recipe.id = id;
        return new RecipeMatchContext() {
            @Override public RegistryAccessContainer registries() { return null; }
            @Override public RegistryOpsContainer ops() { return null; }
            @Override public RecipeLikeKJS recipe() { return recipe; }
        };
    }

    private static RecipeType<GeneratorRecipe> bindGeneratorType() {
        var holder = (DeferredHolder<?, ?>) Registration.GENERATOR_RECIPE_TYPE;
        require(holder.getId().equals(ResourceLocation.parse("ironfurnaces:generator_blasting")),
            "Native deferred recipe type ID");
        var types = (MappedRegistry<RecipeType<?>>) BuiltInRegistries.RECIPE_TYPE;
        types.unfreeze();
        var type = Registry.register(types, holder.getId(), new RecipeType<GeneratorRecipe>() {});
        types.freeze();
        require(Registration.GENERATOR_RECIPE_TYPE.get() == type, "Provider sees the detached native type binding");
        return type;
    }

    private static void bootstrap() throws Exception {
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

    private static void require(boolean valid, String label) {
        if (!valid) throw new IllegalStateException(label);
    }
}
