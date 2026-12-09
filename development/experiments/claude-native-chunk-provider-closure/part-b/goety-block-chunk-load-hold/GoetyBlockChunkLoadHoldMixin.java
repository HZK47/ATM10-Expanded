package dev.atmx.goetyblockhold.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Goety 3.2.3 block entities that implement IChunkLoader add self-renewing goety:block region tickets
 * (radius 5, or 9 for the Ominous Idol) and record their position in ChunkLoadData, which ModEvents.worldLoad
 * replays on every level load. No configuration gates this. Answering false from shouldChunkLoad() makes the
 * native IChunkLoader.chunkLoadBlock() remove the ticket and the saved position, and the native worldLoad replay
 * retires positions saved before installation. The block entities keep every other behaviour.
 * The Pithos (structure trap, loads only while TRIGGERED) is deliberately not targeted.
 */
@Mixin(targets = {
    "com.Polarice3.Goety.common.blocks.entities.ArcaBlockEntity",
    "com.Polarice3.Goety.common.blocks.entities.NightBeaconBlockEntity",
    "com.Polarice3.Goety.common.blocks.entities.OminousIdolBlockEntity",
    "com.Polarice3.Goety.common.blocks.entities.ResonanceCrystalBlockEntity"
}, remap = false)
abstract class GoetyBlockChunkLoadHoldMixin {
    @Inject(method = "shouldChunkLoad()Z", at = @At("HEAD"), cancellable = true, require = 1, remap = false)
    private void atmx$holdBlockChunkLoad(CallbackInfoReturnable<Boolean> callback) {
        callback.setReturnValue(false);
    }
}
