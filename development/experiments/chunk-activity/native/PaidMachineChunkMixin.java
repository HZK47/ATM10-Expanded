package atm10expanded.activity.mixin;

import atm10expanded.activity.ScopedMachineTicks;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.LevelChunk;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = LevelChunk.class, remap = false)
abstract class PaidMachineChunkMixin {
    @Shadow @Final private Level level;

    @Inject(method = "isTicking(Lnet/minecraft/core/BlockPos;)Z", at = @At("RETURN"), cancellable = true, require = 1)
    private void atmx$allowResidentPaidMachine(BlockPos pos, CallbackInfoReturnable<Boolean> callback) {
        if (!callback.getReturnValueZ() && level instanceof ServerLevel server
                && ((ScopedMachineTicks.NativeTicker) level).atmx$allowsPaidMachine(pos)
                && level.getWorldBorder().isWithinBounds(pos) && server.areEntitiesLoaded(ChunkPos.asLong(pos))) {
            callback.setReturnValue(true);
        }
    }
}
