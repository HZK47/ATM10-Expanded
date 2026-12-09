package dev.atmx.loadedgauge.mixin;

import com.simibubi.create.content.logistics.factoryBoard.FactoryPanelBlock;
import com.simibubi.create.content.logistics.factoryBoard.FactoryPanelBlockEntity;
import dev.atmx.loadedgauge.GaugeSupportResidency;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = FactoryPanelBlockEntity.class, remap = false)
abstract class ItemGaugeSupportMixin {
    @Inject(method = "lazyTick()V", at = @At(value = "INVOKE", target =
        "Lnet/minecraft/world/level/Level;getBlockState(Lnet/minecraft/core/BlockPos;)"
        + "Lnet/minecraft/world/level/block/state/BlockState;"), cancellable = true, require = 1)
    private void atmx$deferUnavailableSupport(CallbackInfo callback) {
        var gauge = (FactoryPanelBlockEntity) (Object) this;
        var direction = FactoryPanelBlock.connectedDirection(gauge.getBlockState()).getOpposite();
        var support = gauge.getBlockPos().relative(direction);
        if (!GaugeSupportResidency.canRead(gauge.getLevel(), support)) {
            callback.cancel();
        }
    }
}
