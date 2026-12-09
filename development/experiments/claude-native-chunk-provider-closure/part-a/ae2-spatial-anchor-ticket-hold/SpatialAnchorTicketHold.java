package dev.atmx.ae2anchorhold.mixin;

import dev.atmx.ae2anchorhold.SavedTickets;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * AE2 19.2.19 ChunkLoadingService is the only ticket authority for the Spatial Anchor (controller ae2:default).
 * forceChunk is its sole add; releaseChunk is left native so anchors can still drop what they hold.
 */
@Mixin(targets = "appeng.server.services.ChunkLoadingService", remap = false)
abstract class SpatialAnchorTicketHold {
    @Inject(method = "forceChunk(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;"
        + "Lnet/minecraft/world/level/ChunkPos;)Z",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$holdAnchorAdd(ServerLevel level, BlockPos anchor, ChunkPos chunk,
                                    CallbackInfoReturnable<Boolean> callback) {
        // The anchor only records a chunk and raises its idle draw when the add returns true.
        callback.setReturnValue(false);
    }

    @Inject(method = "validateTickets(Lnet/minecraft/server/level/ServerLevel;"
        + "Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$retireSavedAnchors(ServerLevel level, TicketHelper tickets, CallbackInfo callback) {
        // The native validator keeps every ticket whose anchor still exists (and loads it to check).
        // Retire the whole ae2:default partition before NeoForge reattaches saved tickets instead.
        SavedTickets.retire(tickets);
        callback.cancel();
    }
}
