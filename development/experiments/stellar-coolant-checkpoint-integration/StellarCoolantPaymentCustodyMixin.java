package dev.atmx.coolantcustody.mixin;

import dev.atmx.stellar.commissioning.StellarCoolantHold;
import dev.atmx.stellar.commissioning.StellarNativeFuelIntake;
import net.minecraft.world.level.block.entity.BlockEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Coerce;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Refuse a held dose before either native payment path creates its debit intent. */
@Mixin(value = StellarNativeFuelIntake.class, remap = false)
abstract class StellarCoolantPaymentCustodyMixin {
    @Inject(method = "holdsExactDose(Lnet/minecraft/world/level/block/entity/BlockEntity;"
                   + "Ldev/atmx/stellar/commissioning/StellarNativeFuelIntake$Dose;)Z",
            at = @At("HEAD"), cancellable = true, require = 1)
    private static void atmx$holdUnreleasedDose(BlockEntity hatch, @Coerce Object nativeDose,
                                               CallbackInfoReturnable<Boolean> result) {
        if (StellarCoolantHold.marked(hatch)) {
            result.setReturnValue(false);
        }
    }
}
