package dev.atmx.pncchunkhold.mixin;

import dev.atmx.pncchunkhold.RetireAll;
import me.desht.pneumaticcraft.common.util.chunkloading.ForcedChunks;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(value = ForcedChunks.class, remap = false)
abstract class ForcedChunksMixin {
    @Redirect(method = "registerTicketController(Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;)V",
        at = @At(value = "INVOKE",
            target = "Lnet/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent;register(Lnet/neoforged/neoforge/common/world/chunk/TicketController;)V",
            remap = false),
        require = 2, allow = 2, remap = false)
    private void atmx$registerRetiring(RegisterTicketControllersEvent event, TicketController nativeController) {
        // programmable_controller and drone_controller get validators; the stored fields keep working by id.
        RetireAll.register(event, nativeController);
    }
}
