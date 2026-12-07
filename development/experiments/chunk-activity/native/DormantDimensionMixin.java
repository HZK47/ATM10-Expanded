package atm10expanded.activity.mixin;

import atm10expanded.activity.DimensionWakeGate;
import atm10expanded.activity.ScopedMachineTicks;
import net.minecraft.server.level.ServerLevel;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Constant;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.ModifyConstant;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

import java.util.function.BooleanSupplier;

@Mixin(value = ServerLevel.class, remap = false)
abstract class DormantDimensionMixin implements DimensionWakeGate.DormancyView {
    @Shadow private int emptyTime;

    @Override
    public boolean atmx$isDormant() {
        var level = (ServerLevel) (Object) this;
        return emptyTime >= 300 && level.players().isEmpty() && !ForcedChunkManager.hasForcedChunks(level);
    }

    @Inject(method = "tick(Ljava/util/function/BooleanSupplier;)V", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/world/level/entity/PersistentEntitySectionManager;tick()V"),
            require = 1, allow = 1)
    private void atmx$runDormantMachinery(BooleanSupplier hasTime, CallbackInfo callback) {
        if (atmx$isDormant()) {
            ((ScopedMachineTicks.NativeTicker) (Object) this).atmx$tickDormantMachinery();
        }
    }

    @ModifyConstant(method = "tick(Ljava/util/function/BooleanSupplier;)V",
            constant = @Constant(intValue = 300), require = 1, allow = 1)
    private int atmx$boundedDormantThreshold(int original) {
        // Vanilla has incremented the field once and is comparing its previous value.
        if (emptyTime <= original) return original;
        return DimensionWakeGate.admitDormantTick((ServerLevel) (Object) this) ? emptyTime : original;
    }
}
