package dev.atmx.sccartchunkhold.mixin;

import dev.atmx.sccartchunkhold.RetireAll;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;
import vswe.stevescarts.helpers.ForceChunkHelper;

@Mixin(value = ForceChunkHelper.class, remap = false)
abstract class ForceChunkHelperMixin {
    @Redirect(method = "registerTicketController(Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;)V",
        at = @At(value = "INVOKE",
            target = "Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;register(Lnet/neoforged/neoforge/common/world/chunk/TicketController;)V",
            remap = false),
        require = 1, allow = 1, remap = false)
    private static void atmx$registerRetiring(RegisterTicketControllersEvent event, TicketController nativeController) {
        // Registers stevescarts:ticket_controller with a validator; the static CONTROLLER keeps working by id.
        RetireAll.register(event, nativeController);
    }
}
