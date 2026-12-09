package dev.atmx.coolantcustody.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.stellar.commissioning.StellarCoolantHold;
import es.degrassi.mmreborn.common.entity.FluidInputHatchEntity;
import es.degrassi.mmreborn.common.entity.base.FluidTankEntity;
import es.degrassi.mmreborn.common.manager.handler.FluidHandler;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Re-establishes staged coolant holds on chunk load and prevents MMR fluid tank listeners
 * from force-loading an unloaded controller chunk via Level.getBlockEntity.
 */
@Mixin(value = FluidTankEntity.class, remap = false)
abstract class CoolantHatchCustodyMixin {
    @Inject(method = "loadAdditional(Lnet/minecraft/nbt/CompoundTag;Lnet/minecraft/core/HolderLookup$Provider;)V",
            at = @At("RETURN"), require = 1)
    private void atmx$linkSavedCoolantStage(CompoundTag data, HolderLookup.Provider registries, CallbackInfo callback) {
        if ((Object) this instanceof FluidInputHatchEntity hatch) {
            StellarCoolantHold.link(hatch);
        }
    }

    @Inject(method = "setTank(Les/degrassi/mmreborn/common/manager/handler/FluidHandler;)V",
            at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$keepStagedCoolantTank(FluidHandler tank, CallbackInfo callback) {
        if (StellarCoolantHold.marked((FluidTankEntity) (Object) this)) {
            callback.cancel();
        }
    }

    @Inject(method = "setControllerPos(Lnet/minecraft/core/BlockPos;)V",
            at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$keepBoundCoolantController(BlockPos controller, CallbackInfo callback) {
        if (StellarCoolantHold.marked((FluidTankEntity) (Object) this)) {
            callback.cancel();
        }
    }

    @Inject(method = "tickInventory()V", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$holdFluidItemBypass(CallbackInfo callback) {
        if (StellarCoolantHold.marked((FluidTankEntity) (Object) this)) {
            callback.cancel();
        }
    }

    @WrapOperation(
        method = {
            "lambda$new$0(Lnet/minecraft/core/BlockPos;)V",
            "lambda$loadAdditional$7(Lnet/minecraft/core/BlockPos;)V"
        },
        at = @At(
            value = "INVOKE",
            target = "Lnet/minecraft/world/level/Level;getBlockEntity(Lnet/minecraft/core/BlockPos;)Lnet/minecraft/world/level/block/entity/BlockEntity;"
        ),
        require = 2
    )
    private BlockEntity atmx$notifyLoadedControllerOnly(Level level, BlockPos controllerPos, Operation<BlockEntity> original) {
        // Limit loaded-only lookup to the actual staged Stellar hatch.
        if (level instanceof ServerLevel serverLevel && StellarCoolantHold.marked((FluidTankEntity) (Object) this)) {
            var chunk = serverLevel.getChunkSource().getChunkNow(controllerPos.getX() >> 4, controllerPos.getZ() >> 4);
            return chunk == null ? null : chunk.getBlockEntities().get(controllerPos);
        }
        return original.call(level, controllerPos);
    }
}
