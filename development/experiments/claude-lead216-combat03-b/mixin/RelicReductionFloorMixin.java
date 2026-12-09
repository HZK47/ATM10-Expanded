package dev.atmx.relicfloorb.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.relicfloorb.RelicFloorHook;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/**
 * Each pinned Reliquified Artifacts 1.0.9 handler has exactly one setAmount (build.py checks this):
 * Antidote Vessel writes amount * (1 - clamp(0.10005 * harmful effects)), Steadfast Spikes writes
 * amount * (1 - clamp(damage_resistance)) while wall-sliding. On an attributed hit the write is lifted to the
 * shared original-hit floor; relic statistics, experience and every other path run unchanged.
 */
@Mixin(targets = {
        "it.hurts.shatterbyte.reliquified_artifacts.items.charm.AntidoteVesselItem$CommonEvents",
        "it.hurts.shatterbyte.reliquified_artifacts.items.feet.SteadfastSpikesItem$SteadfastSpikesEvent"
}, remap = false)
abstract class RelicReductionFloorMixin {
    @WrapOperation(method = "onLivingIncomingDamage(Lnet/neoforged/neoforge/event/entity/living/LivingIncomingDamageEvent;)V",
            at = @At(value = "INVOKE",
                    target = "Lnet/neoforged/neoforge/event/entity/living/LivingIncomingDamageEvent;setAmount(F)V"),
            require = 1, allow = 1)
    private static void atmx$keepRelicResidual(LivingIncomingDamageEvent event, float amount, Operation<Void> original) {
        original.call(event, RelicFloorHook.bounded(event, amount));
    }
}
