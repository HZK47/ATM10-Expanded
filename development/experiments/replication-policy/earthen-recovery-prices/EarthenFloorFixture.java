import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.chat.Component;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.FMLLoader;
import net.neoforged.fml.loading.LoadingModList;

class EarthenFloorFixture {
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

        var policy = Class.forName("dev.atmx.replication.discovery.ReplicationMiningDiscovery");
        var floor = policy.getMethod("quarryEarthFloor", Item.class);
        var sample = policy.getDeclaredMethod("exactOne", ItemStack.class);
        var fromBlock = policy.getDeclaredMethod("fromBlock", Block.class);
        sample.setAccessible(true);
        fromBlock.setAccessible(true);

        int earth = Integer.parseInt(args[0]);
        require(floor.invoke(null, Items.DIRT).equals(earth) && floor.invoke(null, Items.COARSE_DIRT).equals(earth)
            && floor.invoke(null, Items.GRAVEL).equals(10), "The exact equal per-item debit floor");
        require(floor.invoke(null, Items.SAND).equals(12) && floor.invoke(null, Items.RED_SAND).equals(16)
            && floor.invoke(null, Items.MUD_BRICKS).equals(60), "Neighboring prices remain intact");
        for (Block block : List.of(Blocks.DIRT, Blocks.COARSE_DIRT, Blocks.GRAVEL)) {
            var plain = block.asItem().getDefaultInstance();
            var material = sample.invoke(null, plain);
            require(material != null && fromBlock.invoke(null, block) == material, "The original exact native harvest source");
            var named = plain.copy();
            named.set(DataComponents.CUSTOM_NAME, Component.literal("Forged soil"));
            require(sample.invoke(null, named) == null && sample.invoke(null, new ItemStack(block, 2)) == null,
                "Reject modified or multi-item samples");
        }
        for (Item item : BuiltInRegistries.ITEM) {
            var price = (Integer) floor.invoke(null, item);
            if (price > 0) System.out.println("FLOOR " + BuiltInRegistries.ITEM.getKey(item) + " " + price);
        }
        System.out.println("PASS exact native earthen floor and original item and block discovery");
    }

    private static void require(boolean test, String detail) {
        if (!test) throw new AssertionError(detail);
    }
}
