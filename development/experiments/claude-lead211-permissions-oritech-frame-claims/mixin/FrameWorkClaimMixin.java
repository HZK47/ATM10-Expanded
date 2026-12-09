package dev.atmx.oritechframeclaims.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.oritechframeclaims.ClaimBoundary;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.entity.BlockEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import rearth.oritech.block.base.entity.FrameInteractionBlockEntity;

/**
 * Oritech 1.2.13 frame machines (Destroyer, Placer, Fertilizer): work only cells the machine may edit.
 *
 * <p>The shared {@code FrameInteractionBlockEntity.serverTick} asks {@code hasWorkAvailable(currentTarget)}
 * when the head arrives at a cell, and later calls {@code finishBlockWork(lastTarget)}, where every world
 * change happens. None of the three subclasses overrides {@code serverTick}. A protected cell reports no
 * work, so the head moves on as it does over an empty cell. The finish call is checked again for a cell
 * that was claimed while the head was already working on it.
 */
@Mixin(value = FrameInteractionBlockEntity.class, remap = false)
abstract class FrameWorkClaimMixin {
    @WrapOperation(method = "serverTick", at = @At(value = "INVOKE",
        target = "Lrearth/oritech/block/base/entity/FrameInteractionBlockEntity;hasWorkAvailable(Lnet/minecraft/core/BlockPos;)Z"),
        require = 1, allow = 1)
    private boolean atmx$workOnlyPermittedClaims(FrameInteractionBlockEntity machine, BlockPos cell, Operation<Boolean> original) {
        return !denies(machine, cell) && original.call(machine, cell);
    }

    @WrapOperation(method = "serverTick", at = @At(value = "INVOKE",
        target = "Lrearth/oritech/block/base/entity/FrameInteractionBlockEntity;finishBlockWork(Lnet/minecraft/core/BlockPos;)V"),
        require = 1, allow = 1)
    private void atmx$finishOnlyPermittedClaims(FrameInteractionBlockEntity machine, BlockPos cell, Operation<Void> original) {
        if (!denies(machine, cell)) {
            original.call(machine, cell);
        }
    }

    private static boolean denies(FrameInteractionBlockEntity machine, BlockPos cell) {
        var entity = (BlockEntity) machine;
        return ClaimBoundary.denies(entity.getLevel(), entity.getBlockPos(), cell);
    }
}
