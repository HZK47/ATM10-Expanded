package atm10expanded.activity.mixin;

import atm10expanded.activity.NativeLeaseExperiment;
import mekanism.common.config.value.CachedBooleanValue;
import mekanism.common.tile.machine.TileEntityDimensionalStabilizer;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = TileEntityDimensionalStabilizer.class, remap = false)
abstract class ManagedStabilizerMixin {
    @Inject(method = "onUpdateServer", at = @At("HEAD"), require = 1)
    private void atmx$observeControlledMode(CallbackInfoReturnable<Boolean> callback) {
        NativeLeaseExperiment.observe((TileEntityDimensionalStabilizer) (Object) this);
    }

    @Redirect(method = "onUpdateServer", at = @At(value = "INVOKE",
            target = "Lmekanism/common/config/value/CachedBooleanValue;get()Z"), require = 1)
    private boolean atmx$allowLegacyCharge(CachedBooleanValue flag) {
        return !NativeLeaseExperiment.suppressesLegacy((TileEntityDimensionalStabilizer) (Object) this) && flag.get();
    }
}
