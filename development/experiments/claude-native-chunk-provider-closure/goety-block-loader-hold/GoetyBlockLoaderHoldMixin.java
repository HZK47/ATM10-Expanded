package dev.atmx.goetyblockhold.mixin;

import com.Polarice3.Goety.common.blocks.entities.NightBeaconBlockEntity;
import com.Polarice3.Goety.common.blocks.entities.OminousIdolBlockEntity;
import com.Polarice3.Goety.common.blocks.entities.ResonanceCrystalBlockEntity;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Goety 3.2.3 Night Beacon, Resonance Crystal and Ominous Idol keep goety:block region tickets alive and save their
 * position in ChunkLoadData while their own shouldChunkLoad() is true. Answering false sends the native
 * IChunkLoader.chunkLoadBlock() into its release branch (removeRegionTicket + ChunkLoadData.removePosition), and the
 * native ModEvents.worldLoad replay retires positions saved before installation.
 *
 * Only the three concrete overrides are targeted. The IChunkLoader interface default, the Pithos (boss arena while
 * TRIGGERED) and the Arca (open hold: remote Soul Energy storage) are left unchanged.
 */
@Mixin(value = {NightBeaconBlockEntity.class, ResonanceCrystalBlockEntity.class, OminousIdolBlockEntity.class}, remap = false)
class GoetyBlockLoaderHoldMixin {
    @Inject(method = "shouldChunkLoad()Z", at = @At(value = "HEAD", remap = false), cancellable = true, require = 1, remap = false)
    private void atmx$holdBlockLoader(CallbackInfoReturnable<Boolean> callback) {
        callback.setReturnValue(false);
    }
}
