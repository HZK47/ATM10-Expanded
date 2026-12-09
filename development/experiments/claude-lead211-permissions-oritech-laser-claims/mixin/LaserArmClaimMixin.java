package dev.atmx.oritechlaserclaims.mixin;

import dev.atmx.oritechlaserclaims.ClaimBoundary;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import rearth.oritech.block.entity.interaction.LaserArmBlockEntity;

/**
 * Oritech 1.2.13 Enderic Laser: keep targets and firing inside claims the laser may edit.
 *
 * <p>Every block target passes through {@code trySetNewTarget}: the ray cast, the area queue and the
 * Target Designator. Refusing it there makes the laser skip a protected block, the same as an
 * out-of-range one. {@code fireAtBlocks} is the single dispatch to every per-block behaviour (break,
 * harvest, power transfer); checking it again covers a target saved before the land was claimed.
 */
@Mixin(value = LaserArmBlockEntity.class, remap = false)
abstract class LaserArmClaimMixin {
    @Shadow
    private BlockPos currentTarget;

    @Inject(method = "trySetNewTarget(Lnet/minecraft/core/BlockPos;Z)Z", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$targetOnlyPermittedClaims(BlockPos target, boolean explicit, CallbackInfoReturnable<Boolean> result) {
        var laser = (BlockEntity) (Object) this;
        if (ClaimBoundary.denies(laser.getLevel(), laser.getBlockPos(), target)) {
            result.setReturnValue(false);
        }
    }

    @Inject(method = "fireAtBlocks(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;"
        + "Lnet/minecraft/world/level/block/state/BlockState;Lrearth/oritech/block/entity/interaction/LaserArmBlockEntity;)V",
        at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$fireOnlyIntoPermittedClaims(Level level, BlockPos laserPos, BlockState laserState,
                                                  LaserArmBlockEntity laser, CallbackInfo call) {
        if (ClaimBoundary.denies(level, laserPos, currentTarget)) {
            // Drop the stale target without spending energy; the native tick re-scans every 40 ticks.
            currentTarget = null;
            call.cancel();
        }
    }
}
