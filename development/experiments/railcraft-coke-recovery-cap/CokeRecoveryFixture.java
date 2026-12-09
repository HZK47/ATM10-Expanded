import com.electronwill.nightconfig.core.CommentedConfig;
import com.google.gson.JsonElement;
import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import com.simibubi.create.content.processing.recipe.ProcessingOutput;
import com.simibubi.create.content.processing.recipe.ProcessingRecipeParams;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import mods.railcraft.util.container.AdvancedContainer;
import mods.railcraft.world.item.crafting.CrusherRecipe;
import mods.railcraft.world.item.crafting.RailcraftRecipeTypes;
import mods.railcraft.world.module.CrusherModule;
import net.minecraft.SharedConstants;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.Registry;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.RegistryOps;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.util.RandomSource;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.Ingredient;
import net.minecraft.world.item.crafting.RecipeHolder;
import net.minecraft.world.item.crafting.RecipeManager;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.item.crafting.ShapedRecipe;
import net.minecraft.world.item.crafting.SingleRecipeInput;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.config.IConfigSpec;
import net.neoforged.fml.config.ModConfig;
import net.neoforged.neoforge.common.ModConfigSpec;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;

class CokeRecoveryFixture {
    private static final ResourceLocation CRUSH = id("railcraft:crusher/crushing_coke_oven_bricks");
    private static final ResourceLocation CRAFT = id("railcraft:coke_oven_bricks");

    public static void main(String[] args) throws Exception {
        bootstrap();
        var items = (MappedRegistry<Item>) BuiltInRegistries.ITEM;
        items.unfreeze();
        // The exact provider registry key is bound to an inert detached item.
        var cokeOven = Registry.register(items, CRAFT, new Item(new Item.Properties()));
        items.freeze();
        var types = (MappedRegistry<RecipeType<?>>) BuiltInRegistries.RECIPE_TYPE;
        types.unfreeze();
        var crushing = Registry.register(types, RailcraftRecipeTypes.CRUSHING.getId(), new RecipeType<CrusherRecipe>() {});
        types.freeze();

        var registry = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
        var ops = RegistryOps.create(JsonOps.INSTANCE, registry);
        var crusherCodec = new CrusherRecipe.Serializer().codec().codec();
        var original = crusherCodec.parse(ops, json(args[0])).getOrThrow();
        var capped = crusherCodec.parse(ops, json(args[1])).getOrThrow();
        var craftingCodec = new ShapedRecipe.Serializer().codec().codec();
        var craft = craftingCodec.parse(ops, json(args[2])).getOrThrow();
        var clay = craftingCodec.parse(ops, json(args[3])).getOrThrow();
        var wash = ProcessingRecipeParams.CODEC.codec().parse(ops, json(args[4])).getOrThrow();
        var ingredients = ProcessingRecipeParams.class.getDeclaredField("ingredients");
        ingredients.setAccessible(true);
        var washInputs = (List<?>) ingredients.get(wash);
        var results = ProcessingRecipeParams.class.getDeclaredField("results");
        results.setAccessible(true);
        var outputs = (List<?>) results.get(wash);
        require(washInputs.size() == 1 && outputs.size() == 1, "Exact native Create splashing geometry");
        var washInput = (Ingredient) washInputs.getFirst();
        var washRoll = (ProcessingOutput) outputs.getFirst();

        require(original.getProcessTime() == 200 && capped.getProcessTime() == original.getProcessTime(),
            "Native crusher duration must stay positive and identical");
        require(original.getProbabilityOutputs().size() == 6 && capped.getProbabilityOutputs().size() == 4,
            "Both Sand entries remain independent rows in the native codec list");

        var manager = new RecipeManager(registry);
        manager.replaceRecipes(List.of(new RecipeHolder<>(CRUSH, original), new RecipeHolder<>(CRAFT, craft)));
        require(manager.getRecipeFor(crushing, new SingleRecipeInput(new ItemStack(cokeOven)), null)
            .orElseThrow().value() == original, "Native type-indexed manager finds original");
        manager.replaceRecipes(List.of(new RecipeHolder<>(CRUSH, capped), new RecipeHolder<>(CRAFT, craft)));
        var loaded = manager.getRecipeFor(crushing, new SingleRecipeInput(new ItemStack(cokeOven)), null).orElseThrow();
        require(loaded.value() == capped && loaded.id().equals(CRUSH) && manager.byKey(CRUSH).orElseThrow() == loaded
            && manager.getRecipeFor(crushing, new SingleRecipeInput(new ItemStack(Items.BRICKS)), null).isEmpty(),
            "Exact existing manager ID and ingredient win after replacement without ordinary Brick fallback");

        var clayGrid = CraftingInput.of(2, 2, List.of(stack(Items.CLAY_BALL), stack(Items.CLAY_BALL),
            stack(Items.CLAY_BALL), stack(Items.CLAY_BALL)));
        require(clay.matches(clayGrid, null) && clay.assemble(clayGrid, registry).is(Items.CLAY), "Four Clay Balls make one exact Clay block");
        var craftGrid = CraftingInput.of(3, 3, List.of(stack(Items.SAND), stack(Items.BRICK), stack(Items.SAND),
            stack(Items.BRICK), clay.assemble(clayGrid, registry), stack(Items.BRICK),
            stack(Items.SAND), stack(Items.BRICK), stack(Items.SAND)));
        var made = manager.byKey(CRAFT).orElseThrow().value();
        require(made == craft && craft.matches(craftGrid, null), "Native craft accepts only the funded lot layout");
        var lot = craft.assemble(craftGrid, registry);
        require(lot.is(cokeOven) && lot.getCount() == 2, "One native funded lot supplies two crusher inputs");

        var module = new CrusherModule(null, null);
        var rng = CrusherModule.class.getDeclaredField("random");
        rng.setAccessible(true);
        var poll = CrusherModule.class.getDeclaredMethod("pollOutputs", CrusherRecipe.class);
        poll.setAccessible(true);
        var max = roll(module, rng, poll, capped, 0.0, 0.0, 0.0, 0.0);
        var maxOriginal = roll(module, rng, poll, original, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0);
        require(count(maxOriginal, Items.SAND) == 4 && count(max, Items.BRICK) == 4 && count(max, Items.SAND) == 2,
            "Actual provider output function reaches exactly two Sand and four Bricks per capped block");
        for (var left : List.of(0.49, 0.50)) {
            for (var right : List.of(0.49, 0.50)) {
                var out = roll(module, rng, poll, capped, 0.0, 0.50, left, right);
                int expected = (left < 0.50 ? 1 : 0) + (right < 0.50 ? 1 : 0);
                require(count(out, Items.BRICK) == 3 && count(out, Items.SAND) == expected,
                    "Changing either independent native Sand roll changes output by one");
            }
        }

        var box = new AdvancedContainer(9);
        for (var part : max) require(box.addItem(part.copy()).isEmpty(), "Actual native output inventory accepts generated stacks");
        int totalSand = 0;
        for (int slot = 0; slot < box.getContainerSize(); slot++) {
            var present = box.getItem(slot);
            if (!present.is(Items.SAND)) continue;
            var sample = present.copyWithCount(1);
            require(washInput.test(sample), "Actual generated Sand matches native Create washing");
            totalSand += present.getCount();
        }
        require(totalSand == 2 && washRoll.getChance() == 0.25f,
            "Capped Sand is consumable under the original single 25-percent Create roll");
        var clayDrop = washRoll.rollOutput(scripted(0.0));
        require(clayDrop.is(Items.CLAY_BALL) && clayDrop.getCount() == 1 && washRoll.rollOutput(scripted(0.9)).isEmpty(),
            "Native wash can credit at most one Clay Ball per consumed Sand");
        int availableSand = lot.getCount() * totalSand;
        for (int washes = 0; washes <= availableSand; washes++) {
            require(availableSand - washes < 4 || washes * clayDrop.getCount() < 4,
                "No allocation of even the maximum generated Sand restores both next lot inputs");
        }
        System.out.println("PASS native Crusher codec manager, independent maximum Sand rolls, native wash and finite lot");
    }

    private static void bootstrap() throws Exception {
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
        // Crusher output resolution reads the normal preferred-mod setting even for a single literal item.
        var field = mods.railcraft.RailcraftConfig.class.getDeclaredField("SERVER_SPEC");
        field.setAccessible(true);
        var spec = (ModConfigSpec) field.get(null);
        var values = CommentedConfig.inMemory();
        spec.correct(values);
        var config = Class.forName("net.neoforged.fml.config.LoadedConfig")
            .getDeclaredConstructor(CommentedConfig.class, Path.class, ModConfig.class);
        config.setAccessible(true);
        spec.acceptConfig((IConfigSpec.ILoadedConfig) config.newInstance(values, null, null));
    }

    @SuppressWarnings("unchecked")
    private static List<ItemStack> roll(CrusherModule crusher, java.lang.reflect.Field rng,
            java.lang.reflect.Method method, CrusherRecipe recipe, double... rolls) throws Exception {
        rng.set(crusher, scripted(rolls));
        return (List<ItemStack>) method.invoke(crusher, recipe);
    }

    private static RandomSource scripted(double... rolls) {
        int[] index = {0};
        return (RandomSource) Proxy.newProxyInstance(RandomSource.class.getClassLoader(), new Class<?>[]{RandomSource.class},
            (proxy, method, args) -> {
                require(index[0] < rolls.length, "Native output drew more rolls than its recipe contains");
                double roll = rolls[index[0]++];
                return switch (method.getName()) {
                    case "nextDouble" -> Double.valueOf(roll);
                    case "nextFloat" -> Float.valueOf((float) roll);
                    default -> throw new AssertionError(method.getName());
                };
            });
    }

    private static int count(List<ItemStack> stacks, Item item) {
        return stacks.stream().filter(stack -> stack.is(item)).mapToInt(ItemStack::getCount).sum();
    }

    private static ResourceLocation id(String name) {
        return ResourceLocation.parse(name);
    }

    private static ItemStack stack(Item item) {
        return new ItemStack(item);
    }

    private static JsonElement json(String path) throws Exception {
        return JsonParser.parseString(Files.readString(Path.of(path)));
    }

    private static void require(boolean result, String description) {
        if (!result) throw new AssertionError(description);
    }
}
