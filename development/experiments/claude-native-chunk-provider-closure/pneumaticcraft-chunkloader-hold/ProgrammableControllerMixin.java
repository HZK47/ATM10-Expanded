package dev.atmx.pncchunkhold.mixin;

import dev.atmx.pncchunkhold.PncChunkHold;
import me.desht.pneumaticcraft.common.block.entity.drone.ProgrammableControllerBlockEntity;
import org.objectweb.asm.Opcodes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArg;
import org.spongepowered.asm.mixin.injection.Slice;

@Mixin(value = ProgrammableControllerBlockEntity.class, remap = false)
abstract class ProgrammableControllerMixin {
    @ModifyArg(method = "tickServer()V",
        slice = @Slice(
            from = @At(value = "FIELD", opcode = Opcodes.GETFIELD,
                target = "Lme/desht/pneumaticcraft/common/block/entity/drone/ProgrammableControllerBlockEntity;chunkloadWorkingChunk3x3:Z",
                remap = false),
            to = @At(value = "INVOKE",
                target = "Lme/desht/pneumaticcraft/common/block/entity/drone/ProgrammableControllerBlockEntity;getActiveAIManager()Lme/desht/pneumaticcraft/common/drone/ai/DroneAIManager;",
                ordinal = 0, remap = false)),
        at = @At(value = "INVOKE",
            target = "Lme/desht/pneumaticcraft/common/block/entity/drone/ProgrammableControllerBlockEntity;addAir(I)V",
            remap = false),
        index = 0, require = 3, allow = 3, remap = false)
    private int atmx$noChunkloadFlagDrain(int amount) {
        // Native: -30 (working chunk 3x3) or -10 (working chunk), and -10 (self) per tick for chunk loading.
        return PncChunkHold.chunkloadAir(amount);
    }
}
