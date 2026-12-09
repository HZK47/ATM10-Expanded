package dev.atmx.oritechmachineclaims.mixin;

import dev.atmx.oritechmachineclaims.ClaimBoundary;
import net.minecraft.core.BlockPos;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;
import rearth.oritech.block.entity.interaction.TreefellerBlockEntity;

/**
 * Oritech 1.2.13 Treefeller: clear only tree blocks the machine may edit.
 *
 * <p>{@code serverTick} pops each flood-filled tree block and calls {@code breakTreeBlock(state, pos)}, which
 * clears it with {@code setBlockAndUpdate}. A {@code PASS} result is the native "not a tree block" answer: the
 * position is dropped without spending energy and the next one is tried.
 */
@Mixin(value = TreefellerBlockEntity.class, remap = false)
abstract class TreefellerClaimMixin {
    @Inject(method = "breakTreeBlock(Lnet/minecraft/world/level/block/state/BlockState;Lnet/minecraft/core/BlockPos;)"
        + "Lnet/minecraft/world/InteractionResult;", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$fellOnlyPermittedClaims(BlockState state, BlockPos target, CallbackInfoReturnable<InteractionResult> result) {
        var machine = (BlockEntity) (Object) this;
        if (ClaimBoundary.denies(machine.getLevel(), machine.getBlockPos(), target)) {
            result.setReturnValue(InteractionResult.PASS);
        }
    }
}
