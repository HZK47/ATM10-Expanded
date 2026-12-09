package dev.atmx.radiationclaims.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import dev.atmx.radiationclaims.RadiationClaims;
import mekanism.common.lib.radiation.LevelAndMaxMagnitude;
import mekanism.common.lib.radiation.RadiationLevelData;
import mekanism.common.lib.radiation.RadiationManager;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.Level;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/**
 * Mekanism 10.7.19 RadiationManager: record the level around both native position readings so the data mixin
 * can look up claims. The native reading itself runs unchanged.
 */
@Mixin(value = RadiationManager.class, remap = false)
abstract class RadiationManagerClaimMixin {
    @WrapOperation(method = "getRadiationLevel(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;)D",
        at = @At(value = "INVOKE", target = "Lmekanism/common/lib/radiation/RadiationLevelData;"
            + "getRadiationLevelAndMaxMagnitude(Lnet/minecraft/core/BlockPos;)Lmekanism/common/lib/radiation/LevelAndMaxMagnitude;"),
        require = 1, allow = 1)
    private LevelAndMaxMagnitude atmx$readAtPosition(RadiationLevelData data, BlockPos position,
                                                     Operation<LevelAndMaxMagnitude> original,
                                                     @Local(argsOnly = true) Level level) {
        return RadiationClaims.within(level, () -> original.call(data, position));
    }

    @WrapOperation(method = "getRadiationLevelAndMaxMagnitude(Lnet/minecraft/world/entity/Entity;)"
            + "Lmekanism/common/lib/radiation/LevelAndMaxMagnitude;",
        at = @At(value = "INVOKE", target = "Lmekanism/common/lib/radiation/RadiationLevelData;"
            + "getRadiationLevelAndMaxMagnitude(Lnet/minecraft/core/BlockPos;)Lmekanism/common/lib/radiation/LevelAndMaxMagnitude;"),
        require = 1, allow = 1)
    private LevelAndMaxMagnitude atmx$readAtEntity(RadiationLevelData data, BlockPos position,
                                                   Operation<LevelAndMaxMagnitude> original,
                                                   @Local(argsOnly = true) Entity entity) {
        return RadiationClaims.within(entity.level(), () -> original.call(data, position));
    }
}
