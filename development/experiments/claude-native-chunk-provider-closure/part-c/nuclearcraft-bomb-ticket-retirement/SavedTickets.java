package dev.atmx.ncbombretire;

import java.util.List;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;

public final class SavedTickets {
    private SavedTickets() {}

    /** Registers the same controller id with a startup callback that retires its whole saved partition. */
    public static void register(RegisterTicketControllersEvent event, TicketController nativeController) {
        event.register(new TicketController(nativeController.id(), (level, tickets) -> retire(tickets)));
    }

    /** NeoForge passes only this controller's saved owners; removal edits saved data, not live tickets. */
    public static void retire(TicketHelper tickets) {
        for (var owner : List.copyOf(tickets.getBlockTickets().keySet())) {
            tickets.removeAllTickets(owner);
        }
        for (var owner : List.copyOf(tickets.getEntityTickets().keySet())) {
            tickets.removeAllTickets(owner);
        }
    }
}
