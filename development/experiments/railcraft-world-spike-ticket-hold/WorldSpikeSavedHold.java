package dev.atmx.railspikehold.mixin;

import dev.atmx.railspikehold.RailcraftSavedTickets;
import net.minecraft.server.level.ServerLevel;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(targets = "mods.railcraft.world.level.block.entity.worldspike.WorldSpikeBlockEntity$RailcraftValidationTicket",
    remap = false)
abstract class WorldSpikeSavedHold {
    @Inject(method = "validateTickets(Lnet/minecraft/server/level/ServerLevel;"
        + "Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private void atmx$retireBeforeRestore(ServerLevel level, TicketHelper tickets, CallbackInfo callback) {
        RailcraftSavedTickets.retire(tickets);
        callback.cancel();
    }
}
