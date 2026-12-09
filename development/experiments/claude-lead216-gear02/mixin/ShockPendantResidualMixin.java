package dev.atmx.shockresidual.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.shockresidual.ShockResidualHook;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/**
 * Reliquified Artifacts 1.0.9 Shock Pendant: the handler has exactly one setAmount(0) followed by one
 * setCanceled(true), both inside the lightning "resistance" branch (build.py verifies this). For an attributed hit
 * the zero becomes the shared bounded residual and the cancellation is skipped. Weather and Channeling lightning,
 * the spark attack, statistics and leveling run unchanged.
 */
@Mixin(targets = "it.hurts.shatterbyte.reliquified_artifacts.items.necklace.ShockPendantItem$CommonEvents", remap = false)
abstract class ShockPendantResidualMixin {
    private static final String HANDLER =
            "onLivingIncomingDamage(Lnet/neoforged/neoforge/event/entity/living/LivingIncomingDamageEvent;)V";

    @WrapOperation(method = HANDLER, at = @At(value = "INVOKE",
            target = "Lnet/neoforged/neoforge/event/entity/living/LivingIncomingDamageEvent;setAmount(F)V"),
            require = 1, allow = 1)
    private static void atmx$keepAttributedResidual(LivingIncomingDamageEvent event, float amount, Operation<Void> original) {
        boolean nativeImmunity = amount == 0.0F;
        original.call(event, nativeImmunity && ShockResidualHook.attributed(event) ? ShockResidualHook.residual(event) : amount);
    }

    @WrapOperation(method = HANDLER, at = @At(value = "INVOKE",
            target = "Lnet/neoforged/neoforge/event/entity/living/LivingIncomingDamageEvent;setCanceled(Z)V"),
            require = 1, allow = 1)
    private static void atmx$keepAttributedHit(LivingIncomingDamageEvent event, boolean cancel, Operation<Void> original) {
        if (cancel && ShockResidualHook.attributed(event)) return;
        original.call(event, cancel);
    }
}
