package dev.atmx.ae2anchorhold;

import static dev.atmx.chunkclosure.fixture.SavedTicketFixture.check;

import dev.atmx.chunkclosure.fixture.SavedTicketFixture;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.neoforge.common.world.chunk.TicketController;

public final class Ae2AnchorTicketFixture {
    public static void main(String[] args) throws Exception {
        // The real AE2 service owns controller ae2:default and is its own validation callback, so the
        // HEAD-cancelled validateTickets is the one NeoForge calls for that partition.
        var service = Class.forName("appeng.server.services.ChunkLoadingService");
        var instance = service.getMethod("getInstance").invoke(null);
        var field = service.getDeclaredField("controller");
        check(field.trySetAccessible(), "Native AE2 controller cannot be inspected");
        var controller = (TicketController) field.get(instance);
        var id = ResourceLocation.parse("ae2:default");
        check(controller.id().equals(id) && controller.callback() == instance, "Wrong native AE2 controller");

        SavedTicketFixture.retirementCase(id, (level, tickets) -> SavedTickets.retire(tickets));
        System.out.println("PASS AE2 ae2:default retirement before reattach, repeat restart and owner isolation");
    }
}
