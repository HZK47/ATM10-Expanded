import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import dev.shadowsoffire.apotheosis.Apoth;
import dev.shadowsoffire.apotheosis.socket.gem.GemItem;
import dev.shadowsoffire.apotheosis.socket.gem.GemRegistry;
import dev.shadowsoffire.apotheosis.socket.gem.Purity;
import dev.shadowsoffire.apotheosis.socket.gem.cutting.BasicGemCuttingRecipe;
import dev.shadowsoffire.apotheosis.socket.gem.cutting.GemCuttingRecipe.CuttingRecipeInput;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.Registry;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.component.DataComponentType;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.RegistryOps;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.common.crafting.DataComponentIngredient;
import net.neoforged.neoforge.common.crafting.IngredientType;
import net.neoforged.neoforge.items.ItemStackHandler;
import net.neoforged.neoforge.registries.NeoForgeRegistries;

final class FrozenQueenFixture {
    private static final ResourceLocation FOREST = id("apotheosis:twilight/forest");
    private static final ResourceLocation QUEEN = id("apotheosis:twilight/queen");

    public static void main(String[] args) throws Exception {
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

        // A detached item registry and ingredient type use the exact publisher gem components and native codecs.
        var ingredients = (MappedRegistry<IngredientType<?>>) NeoForgeRegistries.INGREDIENT_TYPES;
        ingredients.unfreeze();
        Registry.register(ingredients, id("neoforge:components"), new IngredientType<>(DataComponentIngredient.CODEC));
        ingredients.freeze();
        var components = (MappedRegistry<DataComponentType<?>>) BuiltInRegistries.DATA_COMPONENT_TYPE;
        components.unfreeze();
        Registry.register(components, id("apotheosis:gem"), Apoth.Components.GEM);
        Registry.register(components, id("apotheosis:purity"), Apoth.Components.PURITY);
        components.freeze();
        var items = (MappedRegistry<Item>) BuiltInRegistries.ITEM;
        var intrusive = MappedRegistry.class.getDeclaredField("unregisteredIntrusiveHolders");
        require(intrusive.trySetAccessible(), "Detached item registry lifecycle");
        items.unfreeze();
        intrusive.set(items, new IdentityHashMap<>());
        var gem = Registry.register(items, id("apotheosis:gem"), new GemItem(new Item.Properties()));
        var pearl = item(items, "apotheosis:godforged_pearl");
        var bomb = item(items, "twilightforest:ice_bomb");
        var aurora = item(items, "twilightforest:aurora_block");
        items.freeze();

        var registries = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
        var ops = RegistryOps.create(JsonOps.INSTANCE, registries);
        var recipe = BasicGemCuttingRecipe.Serializer.INSTANCE.codec().codec()
            .parse(ops, JsonParser.parseString(Files.readString(Path.of(args[0])))).getOrThrow();
        var base = socket(gem, FOREST, Purity.FLAWLESS);
        var inv = new ItemStackHandler(4);
        inv.setStackInSlot(0, base);
        inv.setStackInSlot(1, new ItemStack(bomb, 3));
        inv.setStackInSlot(2, new ItemStack(pearl, 2));
        inv.setStackInSlot(3, new ItemStack(aurora, 2));
        var input = new CuttingRecipeInput(inv);
        require(!recipe.matches(input, null), "Underpaid Ice Bomb payment refuses");
        inv.setStackInSlot(1, new ItemStack(bomb, 7));
        require(recipe.matches(input, null), "The paid exact Flawless Forest offer matches");
        var wrongGrade = socket(gem, FOREST, Purity.NORMAL);
        var named = base.copy();
        named.set(DataComponents.CUSTOM_NAME, Component.literal("Historical forest"));
        require(!recipe.base().test(wrongGrade) && !recipe.base().test(socket(gem, FOREST, Purity.PERFECT))
            && !recipe.base().test(socket(gem, QUEEN, Purity.FLAWLESS)) && !recipe.base().test(named),
            "Different grades, reverse output and nonstandard components all refuse");
        var result = recipe.assemble(input, registries);
        require(result.is(gem) && result.getCount() == 1
            && result.get(Apoth.Components.GEM) == GemRegistry.INSTANCE.holder(QUEEN)
            && result.get(Apoth.Components.PURITY) == Purity.FLAWLESS && !recipe.base().test(result),
            "Only one ordinary same-grade Frozen Queen output, no immediate repeat");
        require(input.getBase() == base && input.getTop().getCount() == 7 && input.getLeft().getCount() == 2
            && input.getRight().getCount() == 2, "Assembly preview spends nothing");
        recipe.decrementInputs(input, null);
        require(input.getTop().getCount() == 3 && input.getLeft().getCount() == 1 && input.getRight().getCount() == 1,
            "Exact installed recipes independently debit four bombs, one pearl, one aurora");
        // The stock button owns the final center replacement, checked against exact provider bytecode.
        inv.setStackInSlot(0, result);
        require(!recipe.matches(input, null), "The paid result cannot re-enter the exact input");
        System.out.println("PASS native Gem Cutting codec, strict family and grade, four/one/one reagent debit, and one paid result");
    }

    private static ItemStack socket(Item gem, ResourceLocation family, Purity grade) {
        var stack = new ItemStack(gem);
        stack.set(Apoth.Components.GEM, GemRegistry.INSTANCE.holder(family));
        stack.set(Apoth.Components.PURITY, grade);
        return stack;
    }

    private static Item item(Registry<Item> items, String name) {
        return Registry.register(items, id(name), new Item(new Item.Properties()));
    }

    private static ResourceLocation id(String value) {
        return ResourceLocation.parse(value);
    }

    private static void require(boolean condition, String description) {
        if (!condition) throw new AssertionError(description);
    }
}
