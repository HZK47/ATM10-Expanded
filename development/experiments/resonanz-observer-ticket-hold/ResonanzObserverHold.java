package dev.atmx.resonanzhold;

import java.util.List;
import net.minecraft.server.level.ServerLevel;
import net.neoforged.neoforge.common.world.chunk.LoadingValidationCallback;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;

public final class ResonanzObserverHold {
    private ResonanzObserverHold() {}

    public static LoadingValidationCallback holdSavedTickets(LoadingValidationCallback nativeValidation) {
        if (nativeValidation == null) {
            throw new IllegalStateException("The pinned Resonanz Observer ticket validator is missing.");
        }
        return ResonanzObserverHold::retireBlockTickets;
    }

    private static void retireBlockTickets(ServerLevel level, TicketHelper tickets) {
        // NeoForge passes this exact controller's owner partition before restoring native region tickets.
        // The original check reads the master block entity and could load a denied observer.
        for (var master : List.copyOf(tickets.getBlockTickets().keySet())) {
            tickets.removeAllTickets(master);
        }
    }
}
