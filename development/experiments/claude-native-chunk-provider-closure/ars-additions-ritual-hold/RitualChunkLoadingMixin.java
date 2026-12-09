package dev.atmx.arsaddchunkhold.mixin;

import com.github.jarva.arsadditions.common.ritual.RitualChunkLoading;
import com.hollingsworth.arsnouveau.api.ritual.AbstractRitual;
import dev.atmx.arsaddchunkhold.RitualChunkHold;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Ritual of Arcane Permanence (ars_additions:ritual_chunk_loading). It charges Source for chunk loading this pack
 * no longer provides, so new rituals do not start, the brazier never takes Source for it, and a ritual already
 * running from an older save ends on its next tick so the brazier runs the native onEnd release.
 */
@Mixin(value = RitualChunkLoading.class, remap = false)
abstract class RitualChunkLoadingMixin {
    // (e) Server-side start refusal (RitualBrazierTile.startRitual returns when canStart is false).
    @Inject(method = "canStart(Lnet/minecraft/world/entity/player/Player;)Z",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$refuseStart(CallbackInfoReturnable<Boolean> callback) {
        if (RitualChunkHold.onServer(((AbstractRitual) (Object) this).getWorld())) {
            callback.setReturnValue(false);
        }
    }

    // (f) No capability is provided, so the brazier's Source draw is switched off.
    @Inject(method = "consumesSource()Z", at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$noSourceCharge(CallbackInfoReturnable<Boolean> callback) {
        callback.setReturnValue(false);
    }

    // (g) A ritual running from an older save finishes instead of ticking; the brazier then runs native onEnd.
    @Inject(method = "tick()V", at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$endRunningRitual(CallbackInfo callback) {
        if (RitualChunkHold.finishOnServer((AbstractRitual) (Object) this)) {
            callback.cancel();
        }
    }
}
