package dev.atmx.sccartchunkhold.mixin;

import dev.atmx.sccartchunkhold.CartChunkHold;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.ModifyVariable;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import vswe.stevescarts.modules.addons.ModuleChunkLoader;

@Mixin(value = ModuleChunkLoader.class, remap = false)
abstract class ModuleChunkLoaderMixin {
    @Shadow(remap = false)
    private boolean isLoadingChunk() {
        throw new AssertionError();
    }

    @ModifyVariable(method = "setChunkLoading(Z)V", at = @At(value = "HEAD", remap = false),
        argsOnly = true, ordinal = 0, require = 1, allow = 1, remap = false)
    private boolean atmx$neverEnable(boolean loading) {
        // GUI toggle, activator, NBT load: the synced flag stays off, so getConsumption charges no fuel.
        return CartChunkHold.admit(loading);
    }

    @Inject(method = "update()V", at = @At(value = "HEAD", remap = false), require = 1, allow = 1, remap = false)
    private void atmx$settleSavedFlag(CallbackInfo callback) {
        var self = (ModuleChunkLoader) (Object) this;
        if (CartChunkHold.settle(self.getCart().level().isClientSide, isLoadingChunk())) {
            self.setChunkLoading(false);
        }
    }
}
