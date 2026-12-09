package dev.atmx.cmchunkhold.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Compact Machines 7.0.81 adds room tickets (controller compactmachines:chunkloader_upgrade) only in
 * ChunkLoaderUpgradeComponent$AppliedHandler.handle. It runs when the upgrade is inserted and again for every
 * applied upgrade on ServerStartedEvent. RemovedHandler (release) is left native, and the mod's own startup
 * validator already retires every saved entity ticket of the partition before reattachment.
 */
@Mixin(targets = "dev.compactmods.machines.room.upgrade.example.ChunkLoaderUpgradeComponent$AppliedHandler",
    remap = false)
abstract class ChunkloaderUpgradeHold {
    // Only the CallbackInfo is taken, so the companion needs no compile or load dependency on the CM API types.
    @Inject(method = "handle(Ldev/compactmods/machines/api/room/upgrade/RoomUpgradeInstance;)V",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$holdRoomTickets(CallbackInfo callback) {
        callback.cancel();
    }
}
