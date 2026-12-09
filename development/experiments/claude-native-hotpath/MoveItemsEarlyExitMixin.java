package dev.atmx.fsmoveexit.mixin;

import com.buuz135.functionalstorage.block.tile.ControllableDrawerTile;
import com.buuz135.functionalstorage.block.tile.ItemControllableDrawerTile;
import com.buuz135.functionalstorage.item.UpgradeItem;
import com.buuz135.functionalstorage.item.component.MoveItemsBehavior;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.items.IItemHandler;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Overwrite;
import org.spongepowered.asm.mixin.Shadow;

@Mixin(value = MoveItemsBehavior.class, remap = false)
abstract class MoveItemsEarlyExitMixin {
    @Shadow
    public abstract boolean drawerIsSource();

    @Shadow
    public abstract int itemsPerOperation();

    /**
     * @author ATM10 Expanded
     * @reason Functional Storage 1.5.8 repeats a simulated extraction and a full target scan for every
     * remaining source slot even after the target scan has shown that no target slot has room. The native
     * room test (stack count below slot limit) never looks at the offered item, and nothing moves while it
     * fails, so a scan that reached no insertItem call proves every later source slot would fail identically.
     * The neighbor lookup, handler choice, slot order, move amounts and mutating calls are the native ones.
     */
    @Overwrite(remap = false)
    public void work(Level level, BlockPos pos, ControllableDrawerTile<?> drawer, ItemStack upgrade, int slot) {
        if (!(drawer instanceof ItemControllableDrawerTile<?> itemDrawer)) return;
        Direction side = UpgradeItem.getDirection(upgrade);
        IItemHandler neighbor = level.getCapability(Capabilities.ItemHandler.BLOCK, pos.relative(side), side.getOpposite());
        if (neighbor == null) return;
        IItemHandler source = drawerIsSource() ? itemDrawer.getStorage() : neighbor;
        IItemHandler target = drawerIsSource() ? neighbor : itemDrawer.getStorage();
        for (int sourceSlot = 0; sourceSlot < source.getSlots(); sourceSlot++) {
            ItemStack offered = source.extractItem(sourceSlot, itemsPerOperation(), true);
            if (offered.isEmpty()) continue;
            boolean reachedInsert = false;
            for (int targetSlot = 0; targetSlot < target.getSlots(); targetSlot++) {
                if (target.getStackInSlot(targetSlot).getCount() >= target.getSlotLimit(targetSlot)) continue;
                reachedInsert = true;
                ItemStack remainder = target.insertItem(targetSlot, offered, true);
                if (remainder.getCount() < offered.getCount()) {
                    target.insertItem(targetSlot,
                        source.extractItem(sourceSlot, offered.getCount() - remainder.getCount(), false), false);
                    break;
                }
            }
            if (!reachedInsert) return;
        }
    }
}
