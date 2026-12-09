package dev.atmx.oritechmachineclaims.mixin;

import dev.atmx.oritechmachineclaims.ClaimBoundary;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import rearth.oritech.block.entity.accelerator.AcceleratorControllerBlockEntity;
import rearth.oritech.block.entity.accelerator.AcceleratorParticleLogic;

/**
 * Oritech 1.2.13 Particle Accelerator: an exited particle stops at land the controller may not edit.
 *
 * <p>{@code AcceleratorParticleLogic.exitParticle} flies a particle out of the ring and calls
 * {@code handleParticleBlockCollision} for each block it meets: it destroys the block, or creates a black hole
 * at a portal, and returns the speed spent. {@code checkParticleEntityCollision} calls
 * {@code handleParticleEntityCollision}, which deals magic damage. For a protected position both handlers now
 * return the particle's whole speed, which is the native answer for an unbreakable block. The particle stops
 * there, and nothing is destroyed, created or damaged.
 */
@Mixin(value = AcceleratorControllerBlockEntity.class, remap = false)
abstract class AcceleratorClaimMixin {
    @Inject(method = "handleParticleBlockCollision(Lnet/minecraft/core/BlockPos;"
        + "Lrearth/oritech/block/entity/accelerator/AcceleratorParticleLogic$ActiveParticle;J"
        + "Lnet/minecraft/world/level/block/state/BlockState;)F", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$collideOnlyInPermittedClaims(BlockPos target, AcceleratorParticleLogic.ActiveParticle particle,
                                                   long speed, BlockState state, CallbackInfoReturnable<Float> result) {
        if (denies(target)) {
            result.setReturnValue((float) speed);
        }
    }

    @Inject(method = "handleParticleEntityCollision(Lnet/minecraft/core/BlockPos;"
        + "Lrearth/oritech/block/entity/accelerator/AcceleratorParticleLogic$ActiveParticle;J"
        + "Lnet/minecraft/world/entity/LivingEntity;)F", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$hitOnlyInPermittedClaims(BlockPos position, AcceleratorParticleLogic.ActiveParticle particle,
                                               long speed, LivingEntity target, CallbackInfoReturnable<Float> result) {
        if (denies(target.blockPosition())) {
            result.setReturnValue((float) speed);
        }
    }

    private boolean denies(BlockPos target) {
        var controller = (BlockEntity) (Object) this;
        return ClaimBoundary.denies(controller.getLevel(), controller.getBlockPos(), target);
    }
}
