package dev.atmx.pylonhold.mixin;

import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.permutated.pylons.util.ChunkManager;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = ChunkManager.class, remap = false)
abstract class InfusionPylonTicketMixin {
    @Inject(method = "loadChunk(Ljava/util/UUID;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;)V",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private static void atmx$holdTicketAdd(UUID owner, ServerLevel level, BlockPos pylon, CallbackInfo callback) {
        // Both the native Infusion Pylon tick and login replay enter here before touching the lease maps.
        callback.cancel();
    }
}
