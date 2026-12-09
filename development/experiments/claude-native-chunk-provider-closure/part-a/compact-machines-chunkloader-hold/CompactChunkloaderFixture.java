package dev.atmx.cmchunkhold;

import static dev.atmx.chunkclosure.fixture.SavedTicketFixture.ENTITY_OWNER;
import static dev.atmx.chunkclosure.fixture.SavedTicketFixture.check;

import dev.atmx.chunkclosure.fixture.SavedTicketFixture;
import java.lang.reflect.Proxy;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.ForcedChunksSavedData;
import net.neoforged.neoforge.common.world.chunk.TicketController;

public final class CompactChunkloaderFixture {
    public static void main(String[] args) throws Exception {
        var server = Class.forName("dev.compactmods.machines.server.CompactMachinesServer");
        var controller = (TicketController) server.getField("CHUNK_TICKET_CONTROLLER").get(null);
        var id = ResourceLocation.parse("compactmachines:chunkloader_upgrade");
        check(controller.id().equals(id) && controller.callback() != null, "Wrong native Compact Machines controller");

        // Native callback is a no-op until the upgrade manager exists (set on ServerAboutToStart, before levels load).
        var api = Class.forName("dev.compactmods.machines.api.CompactMachines");
        var managerField = api.getDeclaredField("UPGRADE_MANAGER");
        check(managerField.trySetAccessible(), "Upgrade manager cannot be seeded");
        var early = new ForcedChunksSavedData();
        SavedTicketFixture.add(early.getEntityForcedChunks(), id, ENTITY_OWNER, SavedTicketFixture.CELL, true);
        SavedTicketFixture.register(java.util.Map.of(id, controller));
        controller.callback().validateTickets(null, SavedTicketFixture.helper(early, id));
        check(!early.getEntityForcedChunks().isEmpty(), "Expected the native validator to wait for its manager");

        var managerType = Class.forName("dev.compactmods.machines.api.room.upgrade.IRoomUpgradeManager");
        managerField.set(null, Proxy.newProxyInstance(managerType.getClassLoader(), new Class<?>[] {managerType},
            (proxy, method, arguments) -> { throw new AssertionError("Validator consulted the manager: " + method); }));
        // With the manager present the real callback retires every saved owner of its partition; the held
        // AppliedHandler is then the only path that could put them back.
        SavedTicketFixture.retirementCase(id, controller.callback(), false);
        System.out.println("PASS native Compact Machines retirement after manager setup, repeat restart and owner isolation");
    }
}
