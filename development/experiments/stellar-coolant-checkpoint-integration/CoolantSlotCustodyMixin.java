package dev.atmx.coolantcustody.mixin;

import dev.atmx.stellar.commissioning.StellarCoolantHold;
import es.degrassi.mmreborn.common.manager.handler.slot.AbstractSlot;
import es.degrassi.mmreborn.common.manager.handler.slot.HybridTank;
import net.neoforged.neoforge.fluids.FluidStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Prevents direct slot mutation or premature payment debit while a coolant transfer stage remains unreleased. */
@Mixin(value = AbstractSlot.class, remap = false)
abstract class CoolantSlotCustodyMixin {
    @Inject(method = "getValue()Ljava/lang/Object;", at = @At("RETURN"), cancellable = true, require = 1)
    private void atmx$copyStagedCoolantValue(CallbackInfoReturnable<Object> result) {
        if ((Object) this instanceof HybridTank slot && StellarCoolantHold.attached(slot)
                && result.getReturnValue() instanceof FluidStack fluid) {
            result.setReturnValue(fluid.copy());
        }
    }

    @Inject(method = "setValue(Ljava/lang/Object;)V", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$holdDirectCoolantOverwrite(Object value, CallbackInfo callback) {
        if ((Object) this instanceof HybridTank slot && StellarCoolantHold.attached(slot)) {
            callback.cancel();
        }
    }
}
