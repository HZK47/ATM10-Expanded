package dev.atmx.railspikehold.mixin;

import java.util.UUID;
import mods.railcraft.world.entity.vehicle.WorldSpikeMinecart;
import net.minecraft.server.level.ServerLevel;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(value = WorldSpikeMinecart.class, remap = false)
abstract class WorldSpikeCartHold {
    @Redirect(method = "tick()V", at = @At(value = "INVOKE",
        target = "Lnet/neoforged/neoforge/common/world/chunk/TicketController;forceChunk("
            + "Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;IIZZ)Z",
        ordinal = 0), require = 1, allow = 1, remap = false)
    private boolean atmx$holdAdd(TicketController controller, ServerLevel level, UUID cart,
                                 int x, int z, boolean add, boolean forceTicks) {
        return !add && controller.forceChunk(level, cart, x, z, false, forceTicks);
    }
}
