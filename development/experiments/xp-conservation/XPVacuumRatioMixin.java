package atm10expanded.xp.mixin;

import net.p3pp3rf1y.sophisticatedcore.util.XpHelper;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(targets = "me.desht.modularrouters.integration.XPCollection$XPCollectionType", remap = false)
abstract class XPVacuumRatioMixin {
    @Inject(method = "getXpRatio()I", at = @At("HEAD"), cancellable = true, require = 1, allow = 1)
    private void atmx$useReceiverXpRatio(CallbackInfoReturnable<Integer> result) {
        if (((Enum<?>) (Object) this).name().equals("SOPHISTICATED_EXPERIENCE")) {
            result.setReturnValue(XpHelper.experienceToLiquid(1.0f));
        }
    }
}
