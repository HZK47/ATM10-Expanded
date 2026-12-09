package dev.atmx.ae2anchorhold;

import java.util.List;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;

/** Testable logic of the AE2 Spatial Anchor hold, kept outside the mixin package. */
public final class SpatialAnchorTicketRetirement {
    private SpatialAnchorTicketRetirement() {}

    /**
     * Retire every saved owner of the ae2:default partition. NeoForge hands the validator a helper whose
     * maps are copies of this controller's partition; removeAllTickets edits only the saved trackers, so the
     * copied key lists stay valid while owners are removed. Returns the number of owners retired.
     */
    public static int retire(TicketHelper tickets) {
        var blocks = List.copyOf(tickets.getBlockTickets().keySet());
        var entities = List.copyOf(tickets.getEntityTickets().keySet());
        blocks.forEach(tickets::removeAllTickets);
        entities.forEach(tickets::removeAllTickets);
        return blocks.size() + entities.size();
    }
}
