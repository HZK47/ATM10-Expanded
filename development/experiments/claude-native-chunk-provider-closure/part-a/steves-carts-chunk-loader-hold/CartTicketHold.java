package dev.atmx.sccarthold.mixin;

import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

/**
 * Steve's Carts 1.2.18 EntityMinecartModular.updateTicket(boolean) is the sole gate for its 3x3 ticking cart
 * tickets (controller stevescarts:ticket_controller). With the argument forced to false every request takes the
 * native release branch, so a cart can drop tickets it holds but never gain new ones.
 */
@Mixin(targets = "vswe.stevescarts.entities.EntityMinecartModular", remap = false)
abstract class CartTicketHold {
    @ModifyVariable(method = "updateTicket(Z)V", at = @At("HEAD"), argsOnly = true, ordinal = 0,
        require = 1, allow = 1, remap = false)
    private boolean atmx$releaseOnly(boolean acquire) {
        return false;
    }
}
