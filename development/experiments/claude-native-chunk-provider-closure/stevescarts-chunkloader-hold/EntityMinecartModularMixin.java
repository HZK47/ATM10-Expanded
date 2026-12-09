package dev.atmx.sccartchunkhold.mixin;

import dev.atmx.sccartchunkhold.CartChunkHold;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;
import vswe.stevescarts.entities.EntityMinecartModular;

@Mixin(value = EntityMinecartModular.class, remap = false)
abstract class EntityMinecartModularMixin {
    @ModifyVariable(method = "updateTicket(Z)V", at = @At(value = "HEAD", remap = false),
        argsOnly = true, ordinal = 0, require = 1, allow = 1, remap = false)
    private boolean atmx$releaseOnly(boolean load) {
        // The sole native add/release gate now always takes its release branch.
        return CartChunkHold.admit(load);
    }
}
