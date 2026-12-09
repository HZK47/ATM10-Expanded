package dev.atmx.coolantcustody.mixin;

import dev.atmx.stellar.commissioning.StellarCoolantHold;
import es.degrassi.mmreborn.common.entity.FluidInputHatchEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Blocks unguarded Integer.MAX_VALUE auto-input pulls while a partial coolant stage is held. */
@Mixin(value = FluidInputHatchEntity.class, remap = false)
abstract class CoolantAutoInputCustodyMixin {
    @Inject(method = "tickAutoInput()V", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$holdUnverifiedAutoInput(CallbackInfo callback) {
        if (StellarCoolantHold.marked((FluidInputHatchEntity) (Object) this)) {
            callback.cancel();
        }
    }
}
