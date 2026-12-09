package dev.atmx.arspermhold.mixin;

import com.hollingsworth.arsnouveau.api.ritual.AbstractRitual;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Ritual of Arcane Permanence (ars_additions:ritual_chunk_loading). The ritual charges Source for loading it can
 * no longer provide, so new rituals are refused and rituals already running in a world end on their next tick.
 * The brazier then runs the ritual's native onEnd, which releases its chunks and clears its ledger entries.
 */
@Mixin(targets = "com.github.jarva.arsadditions.common.ritual.RitualChunkLoading", remap = false)
abstract class PermanenceRitualHold {
    @Inject(method = "canStart(Lnet/minecraft/world/entity/player/Player;)Z",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$refuseStart(CallbackInfoReturnable<Boolean> callback) {
        callback.setReturnValue(false);
    }

    @Inject(method = "tick()V", at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$endRunningRitual(CallbackInfo callback) {
        // RitualBrazierTile checks isDone before it takes Source, so no further payment is collected.
        ((AbstractRitual) (Object) this).setFinished();
        callback.cancel();
    }
}
