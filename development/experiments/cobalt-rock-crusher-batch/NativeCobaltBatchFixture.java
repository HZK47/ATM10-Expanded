import com.google.gson.JsonElement;
import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import igentuman.nc.handler.sided.ItemCapabilityHandler;
import igentuman.nc.recipe.UniversalProcessorRecipe;
import igentuman.nc.recipe.UniversalProcessorRecipeSerializer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.Registry;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.RegistryOps;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.tags.TagKey;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;

final class NativeCobaltBatchFixture {
    private static final String NC = "nuclearcraft:";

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

        // Stand-ins use exact registry identities. Recipes and item handlers come from the installed providers.
        var registry = (MappedRegistry<Item>) BuiltInRegistries.ITEM;
        registry.unfreeze();
        var raw = item(registry, NC + "raw_cobalt");
        var dust = item(registry, NC + "cobalt_dust");
        var ore = item(registry, NC + "cobalt_ore");
        var deepOre = item(registry, NC + "cobalt_deepslate_ore");
        var ingot = item(registry, NC + "cobalt_ingot");
        var isotope = item(registry, NC + "cobalt_60");
        var osmium = item(registry, "mekanism:dust_osmium");
        registry.freeze();
        registry.bindTags(Map.of(
            tag("c:raw_materials/cobalt"), List.of(raw.builtInRegistryHolder()),
            tag("c:dusts/cobalt"), List.of(dust.builtInRegistryHolder()),
            tag("c:ores/cobalt"), List.of(ore.builtInRegistryHolder(), deepOre.builtInRegistryHolder()),
            tag("c:dusts/osmium"), List.of(osmium.builtInRegistryHolder())
        ));

        var ops = RegistryOps.create(JsonOps.INSTANCE, RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY));
        var batch = recipe(ops, args[0], "rock_crusher");
        var single = recipe(ops, args[1], "manufactory");
        var mined = recipe(ops, args[2], "rock_crusher");
        require(batch.getItemInputs().size() == 1 && batch.getItemOutputs().size() == 1
            && batch.getFluidInputs().isEmpty() && batch.getFluidOutputs().isEmpty(), "One private-grade feed and output");
        var input = batch.getItemInputs().getFirst();
        var output = batch.getOutputStack(0);
        require(input.count() == 12 && !input.test(new ItemStack(raw, 11)) && input.test(new ItemStack(raw, 12)),
            "Exact whole lot admission");
        for (Item invalid : List.of(dust, ore, deepOre, ingot, isotope, osmium)) {
            require(!input.test(new ItemStack(invalid, 64)), "Reject other native grades");
        }
        require(output.is(dust) && output.getCount() == 20 && batch.getBaseProcessTime() == 1_200
            && batch.getBaseEnergyPerTick() == 105, "Exact ordinary dust, nominal work and feed energy");

        require(single.getItemInputs().getFirst().test(new ItemStack(raw))
            && single.getOutputStack(0).is(dust) && single.getOutputStack(0).getCount() == 2
            && single.getBaseProcessTime() == 200 && single.getBaseEnergyPerTick() == 50,
            "Preserve Manufactory route");
        var oreInput = mined.getItemInputs().getFirst();
        require(oreInput.count() == 4 && !oreInput.test(new ItemStack(raw, 64))
            && oreInput.test(new ItemStack(ore, 4)) && oreInput.test(new ItemStack(deepOre, 4))
            && mined.getOutputStack(0).is(dust) && mined.getOutputStack(0).getCount() == 3
            && mined.getOutputStack(1).is(osmium) && mined.getOutputStack(1).getCount() == 1,
            "Keep native mined ore and Osmium route");

        // Exercise the provider's actual handler with the same declared slot shape and lot.
        var slots = new ItemCapabilityHandler(1, 3, 0);
        slots.setStackInSlot(0, new ItemStack(raw, 24));
        slots.setStackInSlot(1, new ItemStack(dust, 45));
        require(slots.getInternalHandler().insertItem(1, output.copy(), true).getCount() == 1
            && slots.getStackInSlot(0).getCount() == 24 && slots.getStackInSlot(1).getCount() == 45,
            "Output with 19 spaces cannot fit or mutate a 20-dust batch");
        slots.setStackInSlot(1, new ItemStack(dust, 44));
        require(slots.getInternalHandler().insertItem(1, output.copy(), true).isEmpty(), "Exact 20-slot space");
        require(slots.extractItem(0, input.count(), false).getCount() == 12 && slots.getStackInSlot(0).getCount() == 12,
            "Actual native handler debits one declared lot");
        slots.setStackInSlot(1, slots.getStackInSlot(1).copyWithCount(44 + output.getCount()));
        require(slots.getStackInSlot(1).getCount() == 64 && slots.getStackInSlot(2).isEmpty(),
            "One declared output stack and no secondary reward");
        System.out.println("PASS native Cobalt codecs, exact grade and 12-to-20 lot, stock routes and full-output refusal");
    }

    private static ResourceLocation id(String value) {
        return ResourceLocation.parse(value);
    }

    private static TagKey<Item> tag(String value) {
        return TagKey.create(Registries.ITEM, id(value));
    }

    private static Item item(Registry<Item> registry, String value) {
        return Registry.register(registry, id(value), new Item(new Item.Properties()));
    }

    private static UniversalProcessorRecipe recipe(RegistryOps<JsonElement> ops, String file, String machine)
            throws Exception {
        var serializer = new UniversalProcessorRecipeSerializer(machine);
        var data = JsonParser.parseString(Files.readString(Path.of(file)));
        return serializer.codec().codec().parse(ops, data).getOrThrow();
    }

    private static void require(boolean pass, String message) {
        if (!pass) throw new AssertionError(message);
    }
}
