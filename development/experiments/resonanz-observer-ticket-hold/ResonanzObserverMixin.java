package dev.atmx.resonanzhold.mixin;

import blusunrize.immersiveengineering.api.multiblocks.blocks.component.RedstoneControl;
import blusunrize.immersiveengineering.api.multiblocks.blocks.env.IMultiblockContext;
import blusunrize.immersiveengineering.common.blocks.multiblocks.logic.ChunkLoaderLogic;
import dev.atmx.resonanzhold.ResonanzObserverHold;
import net.neoforged.neoforge.common.world.chunk.LoadingValidationCallback;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArg;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(value = ChunkLoaderLogic.class, remap = false)
abstract class ResonanzObserverMixin {
    @ModifyArg(method = "<clinit>()V", at = @At(value = "INVOKE",
        target = "Lnet/neoforged/neoforge/common/world/chunk/TicketController;<init>("
            + "Lnet/minecraft/resources/ResourceLocation;"
            + "Lnet/neoforged/neoforge/common/world/chunk/LoadingValidationCallback;)V"),
        index = 1, require = 1, allow = 1, remap = false)
    private static LoadingValidationCallback atmx$holdRestart(LoadingValidationCallback nativeValidation) {
        return ResonanzObserverHold.holdSavedTickets(nativeValidation);
    }

    @Redirect(method = "tickServer(Lblusunrize/immersiveengineering/api/multiblocks/blocks/env/IMultiblockContext;)V",
        at = @At(value = "INVOKE",
            target = "Lblusunrize/immersiveengineering/api/multiblocks/blocks/component/RedstoneControl$RSState;isEnabled("
                + "Lblusunrize/immersiveengineering/api/multiblocks/blocks/env/IMultiblockContext;)Z"),
        require = 1, allow = 1, remap = false)
    private boolean atmx$holdRemoteActivity(RedstoneControl.RSState redstone,
                                           IMultiblockContext<ChunkLoaderLogic.State> context) {
        if (context.getState().refreshTimer > 0) {
            // The native disabled branch clears the positive timer, releases its tickets and synchronizes rendering.
            context.markMasterDirty();
        }
        return false;
    }
}
