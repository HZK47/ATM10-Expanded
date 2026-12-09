package dev.atmx.railspikehold;

import java.util.List;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;

public final class RailcraftSavedTickets {
    private RailcraftSavedTickets() {}

    public static void retire(TicketHelper tickets) {
        // NeoForge passes only the selected Railcraft controller's saved owners.
        for (var owner : List.copyOf(tickets.getBlockTickets().keySet())) {
            tickets.removeAllTickets(owner);
        }
        for (var owner : List.copyOf(tickets.getEntityTickets().keySet())) {
            tickets.removeAllTickets(owner);
        }
    }
}
