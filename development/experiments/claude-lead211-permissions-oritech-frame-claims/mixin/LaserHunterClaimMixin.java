package dev.atmx.oritechframeclaims.mixin;

import dev.atmx.oritechframeclaims.ClaimBoundary;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.Level;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import rearth.oritech.block.behavior.LaserArmEntityBehavior;
import rearth.oritech.block.entity.interaction.LaserArmBlockEntity;

/**
 * Oritech 1.2.13 Enderic Laser hunter mode: no damage to entities standing in claims the laser may not edit.
 *
 * <p>The base {@code LaserArmEntityBehavior.fireAtEntity} deals the hunter damage (lightning-bolt type, the
 * laser's fake player as attacker). The anonymous {@code $2} behaviour registered for creepers powers the
 * creeper before calling that base method, so it is checked at its own head too. Returning false makes the
 * laser drop the target and load the next one without spending energy. The {@code $1} player behaviour only
 * charges items and is left unchanged. This mixin does not target {@code LaserArmBlockEntity}, which the
 * separate laser block claim component owns.
 */
@Mixin(value = LaserArmEntityBehavior.class, targets = "rearth.oritech.block.behavior.LaserArmEntityBehavior$2", remap = false)
abstract class LaserHunterClaimMixin {
    @Inject(method = "fireAtEntity(Lnet/minecraft/world/level/Level;Lrearth/oritech/block/entity/interaction/LaserArmBlockEntity;"
        + "Lnet/minecraft/world/entity/LivingEntity;)Z", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$hitOnlyInPermittedClaims(Level level, LaserArmBlockEntity laser, LivingEntity target,
                                              CallbackInfoReturnable<Boolean> result) {
        if (ClaimBoundary.denies(level, laser.getBlockPos(), target.blockPosition())) {
            result.setReturnValue(false);
        }
    }
}
