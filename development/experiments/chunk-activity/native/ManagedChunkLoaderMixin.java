package atm10expanded.activity.mixin;

import atm10expanded.activity.NativeLeaseExperiment;
import mekanism.common.tile.machine.TileEntityDimensionalStabilizer;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(targets = "mekanism.common.tile.machine.TileEntityDimensionalStabilizer$ChunkLoader", remap = false)
abstract class ManagedChunkLoaderMixin {
    @Shadow @Final TileEntityDimensionalStabilizer this$0;

    @Inject(method = "canOperate", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$preventNativeTicket(CallbackInfoReturnable<Boolean> result) {
        if (NativeLeaseExperiment.suppressesLegacy(this$0)) result.setReturnValue(false);
    }
}
