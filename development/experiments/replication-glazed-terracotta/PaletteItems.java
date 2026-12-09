package dev.atmx.replication.smelting;

import java.util.IdentityHashMap;
import java.util.LinkedHashSet;
import net.minecraft.core.MappedRegistry;
import net.minecraft.core.Registry;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.item.Item;

final class PaletteItems {
    private PaletteItems() {}

    static void registerFixtureItems(String[] recipeArgs) throws ReflectiveOperationException {
        var ids = new LinkedHashSet<ResourceLocation>();
        for (int row = 0; row < recipeArgs.length; row += 3) {
            addModded(ids, recipeArgs[row + 1]);
            addModded(ids, recipeArgs[row + 2]);
        }
        var items = (MappedRegistry<Item>) BuiltInRegistries.ITEM;
        var frozen = MappedRegistry.class.getDeclaredField("frozen");
        frozen.setAccessible(true);
        frozen.setBoolean(items, false);
        var holders = MappedRegistry.class.getDeclaredField("unregisteredIntrusiveHolders");
        holders.setAccessible(true);
        holders.set(items, new IdentityHashMap<>());
        for (var id : ids) {
            Registry.register(items, id, new Item(new Item.Properties()));
        }
        items.freeze();
    }

    private static void addModded(LinkedHashSet<ResourceLocation> ids, String input) {
        var id = ResourceLocation.parse(input);
        if (id.getNamespace().equals("dyenamics")) {
            ids.add(id);
        }
    }
}
