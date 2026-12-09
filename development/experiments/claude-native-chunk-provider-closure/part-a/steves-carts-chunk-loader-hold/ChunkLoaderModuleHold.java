package dev.atmx.sccarthold.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

/**
 * ModuleChunkLoader.setChunkLoading(boolean) is the only writer of the module's synced and saved
 * "ChunkLoading" flag (GUI button, activator rail, NBT load). Keeping it false means the module never draws its
 * 5-fuel loading surcharge or shows "loading" for tickets it cannot hold, and a saved true settles to false.
 */
@Mixin(targets = "vswe.stevescarts.modules.addons.ModuleChunkLoader", remap = false)
abstract class ChunkLoaderModuleHold {
    @ModifyVariable(method = "setChunkLoading(Z)V", at = @At("HEAD"), argsOnly = true, ordinal = 0,
        require = 1, allow = 1, remap = false)
    private boolean atmx$neverLoading(boolean requested) {
        return false;
    }
}
