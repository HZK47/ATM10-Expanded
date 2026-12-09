package dev.atmx.ncbombretire.mixin;

import dev.atmx.ncbombretire.SavedTickets;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * NuclearCraft 1.3.14 registers nuclearcraft:pu_239_bomb (Bomb.TICKET_CONTROLLER) without a validation callback,
 * so every saved ticket of that controller (leaked multitool TNT preloads, armed-bomb and blast tickets) is
 * reattached on every start, forever. Register the same id with a callback that retires that partition only.
 * NeoForge resolves controllers by id, so Pu239BombBE and PrimedFissionBombEntity keep adding and releasing
 * their live tickets through the original Bomb.TICKET_CONTROLLER instance.
 */
@Mixin(targets = "igentuman.nc.NuclearCraft", remap = false)
abstract class BombTicketRetirementHold {
    @Redirect(method = "registerTicketControllers(Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;)V",
        at = @At(value = "INVOKE", target = "Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;"
            + "register(Lnet/neoforged/neoforge/common/world/chunk/TicketController;)V"),
        require = 1, allow = 1, remap = false)
    private void atmx$registerWithRetirement(RegisterTicketControllersEvent event, TicketController controller) {
        SavedTickets.register(event, controller);
    }
}
