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
import rearth.oritech.block.entity.interaction.PumpBlockEntity;

/**
 * Oritech 1.2.13 Pump: drain only fluid sources the machine may edit.
 *
 * <p>{@code serverTick} peeks the next flood-filled position and reads its block state once. If the fluid
 * there is not a source, the position is dropped and the tick ends; otherwise the source is drained and its
 * fluid added to the tank. A protected position reads as air here, so it is dropped the native way: nothing is
 * drained and no fluid is credited, which also rules out free fluid from a foreign lake.
 */
@Mixin(value = PumpBlockEntity.class, remap = false)
abstract class PumpClaimMixin {
    @WrapOperation(method = "serverTick", at = @At(value = "INVOKE",
        target = "Lnet/minecraft/world/level/Level;getBlockState(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/state/BlockState;"),
        require = 1, allow = 1)
    private BlockState atmx$drainOnlyPermittedClaims(Level level, BlockPos source, Operation<BlockState> original) {
        var machine = (BlockEntity) (Object) this;
        if (ClaimBoundary.denies(level, machine.getBlockPos(), source)) {
            return Blocks.AIR.defaultBlockState();
        }
        return original.call(level, source);
    }
}
