package dev.atmx.sinkingguard.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import dev.atmx.sinkingguard.NativeBrace;
import dev.atmx.sinkingguard.SinkingResistance;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(targets = "it.hurts.shatterbyte.reliquified_artifacts.items.necklace.CharmOfSinkingItem$CommonEvents", remap = false)
abstract class CharmDepthMixin {
    @WrapOperation(method = "onLivingIncomingDamage(Lnet/neoforged/neoforge/event/entity/living/LivingIncomingDamageEvent;)V",
            at = @At(value = "INVOKE", target = "Ljava/lang/Math;min(DD)D", ordinal = 1),
            require = 1, allow = 1)
    private static double atmx$boundThisRelic(double cap, double depthReduction, Operation<Double> original,
                                             @Local(argsOnly = true, index = 0) LivingIncomingDamageEvent event,
                                             @Local(index = 1) Player player, @Local(index = 8) ItemStack stack) {
        double nativeReduction = original.call(cap, depthReduction);
        if (event.isCanceled()) return nativeReduction;
        return SinkingResistance.contribution(nativeReduction, NativeBrace.active(player, stack));
    }

    @WrapOperation(method = "onLivingIncomingDamage(Lnet/neoforged/neoforge/event/entity/living/LivingIncomingDamageEvent;)V",
            at = @At(value = "INVOKE", target = "Ljava/lang/Math;max(DD)D", ordinal = 1),
            require = 1, allow = 1)
    private static double atmx$keepFloatResidual(double lower, double next, Operation<Double> original,
                                                @Local(argsOnly = true, index = 0) LivingIncomingDamageEvent event,
                                                @Local(index = 7) float before) {
        double nativeResult = original.call(lower, next);
        return event.isCanceled() ? nativeResult : SinkingResistance.representable(nativeResult, before, event.getOriginalAmount());
    }
}
