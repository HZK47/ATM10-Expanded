package dev.atmx.sccartchunkhold;

import java.util.List;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.neoforged.neoforge.common.world.chunk.LoadingValidationCallback;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;

/** Startup validator that retires every saved ticket of the controller it is registered for. */
public final class RetireAll {
    private RetireAll() {
    }

    public static LoadingValidationCallback callback() {
        return (level, tickets) -> {
            // TicketHelper partitions are copies; removeAllTickets mutates only the saved trackers.
            for (BlockPos owner : List.copyOf(tickets.getBlockTickets().keySet())) {
                tickets.removeAllTickets(owner);
            }
            for (UUID owner : List.copyOf(tickets.getEntityTickets().keySet())) {
                tickets.removeAllTickets(owner);
            }
        };
    }

    /** Same id as the native controller (forceChunk only uses the id), plus the retiring validator. */
    public static TicketController wrap(TicketController nativeController) {
        return new TicketController(nativeController.id(), callback());
    }

    public static void register(RegisterTicketControllersEvent event, TicketController nativeController) {
        event.register(wrap(nativeController));
    }
}
