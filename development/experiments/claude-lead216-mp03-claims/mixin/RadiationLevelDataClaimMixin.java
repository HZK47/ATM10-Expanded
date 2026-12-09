package dev.atmx.radiationclaims.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.radiationclaims.RadiationClaims;
import java.util.Iterator;
import mekanism.common.lib.collection.IndexedCuboidMap;
import mekanism.common.lib.radiation.RadiationLevelData;
import mekanism.common.lib.radiation.RadiationSource;
import net.minecraft.core.BlockPos;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/**
 * Mekanism 10.7.19 RadiationLevelData: the sum over sources found at a position skips sources from outside the
 * position's claim. Both the level and the max magnitude then ignore them, exactly as if the source's cuboid did
 * not reach the position. Wilderness readings and the native exposure formula are unchanged.
 */
@Mixin(value = RadiationLevelData.class, remap = false)
abstract class RadiationLevelDataClaimMixin {
    @WrapOperation(method = "getRadiationLevelAndMaxMagnitude(Lnet/minecraft/core/BlockPos;)"
            + "Lmekanism/common/lib/radiation/LevelAndMaxMagnitude;",
        at = @At(value = "INVOKE",
            target = "Lmekanism/common/lib/collection/IndexedCuboidMap;find(Lnet/minecraft/core/BlockPos;)Ljava/util/Iterator;"),
        require = 1, allow = 1)
    private Iterator<RadiationSource> atmx$skipForeignSources(IndexedCuboidMap<RadiationSource> sources, BlockPos position,
                                                              Operation<Iterator<RadiationSource>> original) {
        return RadiationClaims.filter(original.call(sources, position), position);
    }
}
