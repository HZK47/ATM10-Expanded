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
import net.minecraft.world.item.Items;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;

final class HafniumRecoveryFixture {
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

        var items = (MappedRegistry<Item>) BuiltInRegistries.ITEM;
        items.unfreeze();
        var waste = item(items, "nuclearcraft:hafnium_spallation_waste");
        var dust = item(items, "nuclearcraft:hafnium_dust");
        var ingot = item(items, "nuclearcraft:hafnium_ingot");
        var yttrium = item(items, "nuclearcraft:yttrium_dust");
        items.freeze();
        items.bindTags(Map.of(
            tag("c:dusts/hafnium"), List.of(dust.builtInRegistryHolder()),
            tag("c:ingots/hafnium"), List.of(ingot.builtInRegistryHolder()),
            tag("c:dusts/yttrium"), List.of(yttrium.builtInRegistryHolder())
        ));
        var ops = RegistryOps.create(JsonOps.INSTANCE, RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY));
        var recycle = read(ops, args[0], "manufactory");
        var stock = read(ops, args[1], "manufactory");
        var fresh = read(ops, args[2], "rock_crusher");

        var input = recycle.getItemInputs().getFirst();
        require(input.count() == 4 && !input.test(new ItemStack(waste, 3)) && input.test(new ItemStack(waste, 4)),
            "Only a complete four-waste lot can start");
        require(!input.test(new ItemStack(dust, 64)) && !input.test(new ItemStack(ingot, 64)),
            "Live paid stock cannot enter the scrap route");
        var output = recycle.getOutputStack(0);
        require(output.is(dust) && output.getCount() == 1 && recycle.getItemOutputs().size() == 1
            && recycle.getFluidInputs().isEmpty() && recycle.getFluidOutputs().isEmpty()
            && recycle.getBaseProcessTime() == 600 && recycle.getBaseEnergyPerTick() == 75,
            "One ordinary recoverable dust with finite nominal power");

        var nativeHandler = new ItemCapabilityHandler(1, 1, 0);
        nativeHandler.setStackInSlot(0, new ItemStack(waste, 7));
        nativeHandler.setStackInSlot(1, new ItemStack(dust, 64));
        require(!nativeHandler.getInternalHandler().insertItem(1, output.copy(), true).isEmpty()
            && nativeHandler.getStackInSlot(0).getCount() == 7, "Native full capacity refuses this output without taking scrap");
        nativeHandler.setStackInSlot(1, new ItemStack(dust, 63));
        require(nativeHandler.getInternalHandler().insertItem(1, output.copy(), true).isEmpty(), "Exactly one free dust slot");
        require(nativeHandler.extractItem(0, input.count(), false).getCount() == 4
            && nativeHandler.getStackInSlot(0).getCount() == 3
            && !input.test(nativeHandler.getStackInSlot(0)), "One exact debit leaves three scrap without replay");
        nativeHandler.setStackInSlot(1, nativeHandler.getStackInSlot(1).copyWithCount(64));
        require(nativeHandler.getStackInSlot(1).getCount() == 64, "One exact output fits the native handler");

        require(stock.getItemInputs().getFirst().test(new ItemStack(ingot))
            && !stock.getItemInputs().getFirst().test(new ItemStack(waste, 64))
            && stock.getOutputStack(0).is(dust) && stock.getOutputStack(0).getCount() == 1,
            "Unmodified native ingot route still handles its own grade");
        require(fresh.getItemInputs().getFirst().test(new ItemStack(Items.AMETHYST_BLOCK, 32))
            && fresh.getOutputStack(0).is(yttrium) && fresh.getOutputStack(1).is(dust),
            "Original net raw Hafnium and Yttrium route stays independent");
        System.out.println("PASS native Manufactory codecs, four-to-one Hafnium scrap custody, and original net supply");
    }

    private static UniversalProcessorRecipe read(RegistryOps<JsonElement> ops, String file, String machine)
            throws Exception {
        return new UniversalProcessorRecipeSerializer(machine).codec().codec()
            .parse(ops, JsonParser.parseString(Files.readString(Path.of(file)))).getOrThrow();
    }

    private static Item item(Registry<Item> items, String name) {
        return Registry.register(items, ResourceLocation.parse(name), new Item(new Item.Properties()));
    }

    private static TagKey<Item> tag(String name) {
        return TagKey.create(Registries.ITEM, ResourceLocation.parse(name));
    }

    private static void require(boolean condition, String note) {
        if (!condition) throw new AssertionError(note);
    }
}
