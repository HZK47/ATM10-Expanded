package dev.atmx.pncchunkhold.mixin;

import dev.atmx.pncchunkhold.PncChunkHold;
import me.desht.pneumaticcraft.common.util.chunkloading.DynamicChunkLoader;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.level.ChunkPos;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = DynamicChunkLoader.class, remap = false)
abstract class DynamicChunkLoaderMixin {
    @Inject(method = "shouldLoadChunk(Lnet/minecraft/server/MinecraftServer;Lnet/minecraft/world/level/ChunkPos;)Z",
        at = @At(value = "HEAD", remap = false), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$refuse(MinecraftServer server, ChunkPos chunk, CallbackInfoReturnable<Boolean> callback) {
        // updateLoadedChunks adds nothing and calls setChunkLoaded(..., false) for every in-session chunk.
        callback.setReturnValue(PncChunkHold.admit());
    }
}
