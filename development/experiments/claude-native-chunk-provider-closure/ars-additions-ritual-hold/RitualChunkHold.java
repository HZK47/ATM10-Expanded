package dev.atmx.arsaddchunkhold;

import com.hollingsworth.arsnouveau.api.ritual.AbstractRitual;
import java.util.List;
import net.minecraft.world.level.Level;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;

/**
 * Testable logic for the Ars Additions Ritual of Arcane Permanence hold (controller ars_additions:chunk_loading).
 * The mixins only forward to these methods, so the detached fixture can call them without a Mixin bootstrap.
 */
public final class RitualChunkHold {
    private RitualChunkHold() {}

    /** True when a native ritual ledger or ticket add must be refused; releases (add=false) pass through. */
    public static boolean refusesAdd(boolean add) {
        return add;
    }

    /** True on the logical server, where the ritual would take player limits, Source and chunk tickets. */
    public static boolean onServer(Level level) {
        return level != null && !level.isClientSide;
    }

    /**
     * Ends a ritual on the server without running its native tick. RitualBrazierTile checks isDone first on its
     * next tick and then runs the ritual's native onEnd, which releases the ledger entries and their tickets.
     */
    public static boolean finishOnServer(AbstractRitual ritual) {
        if (!onServer(ritual.getWorld())) {
            return false;
        }
        ritual.setFinished();
        return true;
    }

    /**
     * Retires every saved ticket left in this controller's partition. NeoForge hands the validator copies of the
     * partition; removeAllTickets mutates only the saved trackers, before saved tickets are reinstated.
     * Returns the number of owners retired.
     */
    public static int retire(TicketHelper tickets) {
        var blocks = List.copyOf(tickets.getBlockTickets().keySet());
        var entities = List.copyOf(tickets.getEntityTickets().keySet());
        blocks.forEach(tickets::removeAllTickets);
        entities.forEach(tickets::removeAllTickets);
        return blocks.size() + entities.size();
    }
}
