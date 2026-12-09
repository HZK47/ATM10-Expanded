package dev.atmx.oritechmachineclaims.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.oritechmachineclaims.ClaimBoundary;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import rearth.oritech.block.entity.accelerator.BlackHoleBlockEntity;

/**
 * Oritech 1.2.13 Black Hole: pull only blocks the black hole may edit.
 *
 * <p>{@code serverTick} scans {@code BlockPos.withinManhattan(pos, pullRange)} and reads each candidate's block
 * state once; the first non-air, non-blacklisted, fluid-free candidate is replaced with air and pulled in. A
 * protected candidate reads as air here, so the native scan skips it like empty space.
 */
@Mixin(value = BlackHoleBlockEntity.class, remap = false)
abstract class BlackHoleClaimMixin {
    @WrapOperation(method = "serverTick", at = @At(value = "INVOKE",
        target = "Lnet/minecraft/world/level/Level;getBlockState(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/state/BlockState;"),
        require = 1, allow = 1)
    private BlockState atmx$pullOnlyPermittedClaims(Level level, BlockPos candidate, Operation<BlockState> original) {
        var hole = (BlockEntity) (Object) this;
        if (ClaimBoundary.denies(level, hole.getBlockPos(), candidate)) {
            return Blocks.AIR.defaultBlockState();
        }
        return original.call(level, candidate);
    }
}
