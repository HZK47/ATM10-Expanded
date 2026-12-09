package dev.atmx.skateresidual.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.skateresidual.RollerSkateResidual;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/**
 * Relics 0.12.11 RollerSkateItem$Events.onLivingDamage has exactly one setNewDamage call (build.py checks this).
 * It writes max(0, original - original * resistance * duration / maxDuration), summed over equipped skates.
 * Only that value is lifted to the shared original-hit floor on an attributed hit; the skate's statistics,
 * experience, speed, step height and sparks run unchanged.
 */
@Mixin(targets = "it.hurts.sskirillss.relics.items.relics.feet.RollerSkateItem$Events", remap = false)
abstract class RollerSkateResidualMixin {
    @WrapOperation(method = "onLivingDamage(Lnet/neoforged/neoforge/event/entity/living/LivingDamageEvent$Pre;)V",
            at = @At(value = "INVOKE",
                    target = "Lnet/neoforged/neoforge/event/entity/living/LivingDamageEvent$Pre;setNewDamage(F)V"),
            require = 1, allow = 1)
    private static void atmx$keepSkateResidual(LivingDamageEvent.Pre event, float amount, Operation<Void> original) {
        original.call(event, RollerSkateResidual.bounded(event, amount));
    }
}
