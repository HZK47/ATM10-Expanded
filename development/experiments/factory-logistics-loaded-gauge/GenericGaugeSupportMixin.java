package dev.atmx.loadedgauge.mixin;

import com.llamalad7.mixinextras.sugar.Local;
import dev.atmx.loadedgauge.GaugeSupportResidency;
import net.minecraft.core.BlockPos;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import ru.zznty.create_factory_abstractions.logistics.panel.AbstractFactoryPanelBlockEntity;

@Mixin(value = AbstractFactoryPanelBlockEntity.class, remap = false)
abstract class GenericGaugeSupportMixin {
    @Inject(method = "lazyTick()V", at = @At(value = "INVOKE", target =
        "Lnet/minecraft/world/level/Level;getBlockEntity(Lnet/minecraft/core/BlockPos;)"
        + "Lnet/minecraft/world/level/block/entity/BlockEntity;"), cancellable = true, require = 1)
    private void atmx$deferUnavailableSupport(CallbackInfo callback, @Local(index = 1) BlockPos support) {
        var gauge = (AbstractFactoryPanelBlockEntity) (Object) this;
        if (!GaugeSupportResidency.canRead(gauge.getLevel(), support)) {
            callback.cancel();
        }
    }
}
