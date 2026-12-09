package dev.atmx.oritechportalclaims.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.oritechportalclaims.ClaimBoundary;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import rearth.oritech.block.entity.accelerator.AcceleratorControllerBlockEntity;

/**
 * Oritech 1.2.13 Particle Accelerator: collision portals change only blocks the controller may edit.
 *
 * <p>When two particles collide fast enough, {@code onParticleCollided} calls {@code spawnEndPortal} (two Ender
 * Pearl particles) or {@code spawnNetherPortal} (two Fire Charge particles) at the collision point. Each one
 * rewrites blocks up to 8 or 12 blocks away with {@code Level.setBlockAndUpdate}, which can reach a neighbouring
 * claim. Every one of those writes (7 in the End variant, 5 in the Nether variant) is wrapped: a write into a
 * protected position is skipped and reported as "not changed", and the rest of the effect runs as before.
 *
 * <p>The exited-particle block and entity hits ({@code handleParticleBlockCollision}, which also creates black
 * holes, and {@code handleParticleEntityCollision}) are owned by the {@code oritech-machine-claims} companion and
 * are not touched here.
 */
@Mixin(value = AcceleratorControllerBlockEntity.class, remap = false)
abstract class CollisionPortalClaimMixin {
    private static final String SET_BLOCK =
        "Lnet/minecraft/world/level/Level;setBlockAndUpdate(Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/block/state/BlockState;)Z";

    @WrapOperation(method = "spawnEndPortal(Lnet/minecraft/core/BlockPos;)V", at = @At(value = "INVOKE", target = SET_BLOCK),
        require = 7, allow = 7)
    private boolean atmx$endPortalOnlyInPermittedClaims(Level level, BlockPos target, BlockState state,
                                                       Operation<Boolean> original) {
        return !denies(level, target) && original.call(level, target, state);
    }

    @WrapOperation(method = "spawnNetherPortal(Lnet/minecraft/core/BlockPos;)V", at = @At(value = "INVOKE", target = SET_BLOCK),
        require = 5, allow = 5)
    private boolean atmx$netherPortalOnlyInPermittedClaims(Level level, BlockPos target, BlockState state,
                                                          Operation<Boolean> original) {
        return !denies(level, target) && original.call(level, target, state);
    }

    private boolean denies(Level level, BlockPos target) {
        var controller = (BlockEntity) (Object) this;
        return ClaimBoundary.denies(level, controller.getBlockPos(), target);
    }
}
