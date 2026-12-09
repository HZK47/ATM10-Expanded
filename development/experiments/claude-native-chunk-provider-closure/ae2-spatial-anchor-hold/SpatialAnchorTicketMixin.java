package dev.atmx.ae2anchorhold.mixin;

import appeng.server.services.ChunkLoadingService;
import dev.atmx.ae2anchorhold.SpatialAnchorTicketRetirement;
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
 * AE2 19.2.19 ChunkLoadingService owns controller ae2:default. forceChunk is its sole ticket add (only caller:
 * SpatialAnchorBlockEntity.force); releaseChunk stays native. validateTickets is the controller's startup
 * callback, which NeoForge runs before reinstating saved tickets.
 */
@Mixin(value = ChunkLoadingService.class, remap = false)
class SpatialAnchorTicketMixin {
    @Inject(method = "forceChunk(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;"
        + "Lnet/minecraft/world/level/ChunkPos;)Z",
        at = @At(value = "HEAD", remap = false), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$refuseAnchorTicket(ServerLevel level, BlockPos anchor, ChunkPos chunk,
                                         CallbackInfoReturnable<Boolean> callback) {
        // The anchor records the chunk and raises its idle draw only when the add returns true.
        callback.setReturnValue(false);
    }

    @Inject(method = "validateTickets(Lnet/minecraft/server/level/ServerLevel;"
        + "Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V",
        at = @At(value = "HEAD", remap = false), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$retireSavedAnchorTickets(ServerLevel level, TicketHelper tickets, CallbackInfo callback) {
        // The native validator keeps every ticket whose anchor block entity still exists. Retire the whole
        // ae2:default partition instead, before NeoForge reattaches saved tickets.
        SpatialAnchorTicketRetirement.retire(tickets);
        callback.cancel();
    }
}
