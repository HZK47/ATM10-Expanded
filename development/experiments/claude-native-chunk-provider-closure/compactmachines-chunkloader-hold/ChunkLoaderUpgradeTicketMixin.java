package dev.atmx.cmchunkhold.mixin;

import dev.compactmods.machines.api.room.upgrade.RoomUpgradeInstance;
import dev.compactmods.machines.room.upgrade.example.ChunkLoaderUpgradeComponent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Compact Machines 7.0.81 adds room tickets (controller compactmachines:chunkloader_upgrade) only in
 * ChunkLoaderUpgradeComponent$AppliedHandler.handle. It runs when an upgrade is inserted
 * (RoomUpgradeInventory.onUpgradeApplied) and again for every applied upgrade on ServerStartedEvent
 * (ChunkLoaderUpgradeComponent$1). RemovedHandler (release) stays native; the native startup validator
 * RoomUpgradeHelper.verifyChunkloaderUpgrades already retires every saved entity ticket of the partition.
 */
@Mixin(value = ChunkLoaderUpgradeComponent.AppliedHandler.class, remap = false)
class ChunkLoaderUpgradeTicketMixin {
    @Inject(method = "handle(Ldev/compactmods/machines/api/room/upgrade/RoomUpgradeInstance;)V",
        at = @At(value = "HEAD", remap = false), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$holdRoomTickets(RoomUpgradeInstance upgrade, CallbackInfo callback) {
        callback.cancel();
    }
}
