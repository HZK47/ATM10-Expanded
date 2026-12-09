package dev.atmx.sccarthold.mixin;

import dev.atmx.sccarthold.SavedTickets;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * Steve's Carts registers its controller without a validation callback, so NeoForge would reattach every saved
 * cart ticket on each start, forever. Register the same id with a callback that retires the saved partition.
 * NeoForge resolves controllers by id, so the cart's own CONTROLLER instance keeps working for releases.
 */
@Mixin(targets = "vswe.stevescarts.helpers.ForceChunkHelper", remap = false)
abstract class TicketControllerHold {
    @Redirect(method = "registerTicketController(Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;)V",
        at = @At(value = "INVOKE", target = "Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;"
            + "register(Lnet/neoforged/neoforge/common/world/chunk/TicketController;)V"),
        require = 1, allow = 1, remap = false)
    private static void atmx$registerWithRetirement(RegisterTicketControllersEvent event, TicketController controller) {
        event.register(SavedTickets.retiring(controller));
    }
}
