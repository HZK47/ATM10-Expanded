package dev.atmx.pncdronehold.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * PneumaticCraft 8.2.24 DynamicChunkLoader serves every Drone and Programmable Controller that has the
 * Chunkloader upgrade (ticking 3x3, owner online or inside chunkload_offline_time). shouldLoadChunk is its single
 * admission test: updateLoadedChunks adds only chunks it accepts and releases every tracked chunk it rejects.
 * Rejecting all chunks turns the upgrade into release-only; unloadAll (removal, upgrade removed) stays native.
 */
@Mixin(targets = "me.desht.pneumaticcraft.common.util.chunkloading.DynamicChunkLoader", remap = false)
abstract class DynamicChunkLoaderHold {
    @Inject(method = "shouldLoadChunk(Lnet/minecraft/server/MinecraftServer;Lnet/minecraft/world/level/ChunkPos;)Z",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$refuseFreeLoading(CallbackInfoReturnable<Boolean> callback) {
        callback.setReturnValue(false);
    }
}
