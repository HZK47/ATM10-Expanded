package dev.atmx.pncdronehold.mixin;

import dev.atmx.pncdronehold.SavedTickets;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * ForcedChunks registers pneumaticcraft:programmable_controller and pneumaticcraft:drone_controller without
 * validation callbacks, so saved drone and controller tickets are reattached on every start. Register the same
 * ids with callbacks that retire their saved partitions. NeoForge resolves controllers by id, so the original
 * instances held in ForcedChunks keep releasing through unloadAll and updateLoadedChunks.
 */
@Mixin(targets = "me.desht.pneumaticcraft.common.util.chunkloading.ForcedChunks", remap = false)
abstract class ForcedChunksRetirementHold {
    @Redirect(method = "registerTicketController(Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;)V",
        at = @At(value = "INVOKE", target = "Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;"
            + "register(Lnet/neoforged/neoforge/common/world/chunk/TicketController;)V"),
        require = 2, allow = 2, remap = false)
    private void atmx$registerWithRetirement(RegisterTicketControllersEvent event, TicketController controller) {
        SavedTickets.register(event, controller);
    }
}
