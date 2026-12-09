package dev.atmx.pncchunkhold.mixin;

import dev.atmx.pncchunkhold.PncChunkHold;
import me.desht.pneumaticcraft.common.entity.drone.DroneEntity;
import org.objectweb.asm.Opcodes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArg;
import org.spongepowered.asm.mixin.injection.Slice;

@Mixin(value = DroneEntity.class, remap = false)
abstract class DroneEntityMixin {
    @ModifyArg(method = "tick()V",
        slice = @Slice(from = @At(value = "FIELD", opcode = Opcodes.GETSTATIC,
            target = "Lme/desht/pneumaticcraft/common/upgrades/ModUpgrades;CHUNKLOADER:Ljava/util/function/Supplier;",
            remap = false)),
        at = @At(value = "INVOKE",
            target = "Lme/desht/pneumaticcraft/common/capabilities/BasicAirHandler;addAir(I)V",
            ordinal = 0, remap = false),
        index = 0, require = 1, allow = 1, remap = false)
    private int atmx$noChunkloaderDrain(int amount) {
        // Native: addAir(-5 * getUpgrades(CHUNKLOADER)) every tick.
        return PncChunkHold.chunkloadAir(amount);
    }
}
