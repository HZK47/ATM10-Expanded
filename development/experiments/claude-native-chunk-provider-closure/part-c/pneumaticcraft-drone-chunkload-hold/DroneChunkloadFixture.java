package dev.atmx.pncdronehold;

import static dev.atmx.chunkclosure.fixture.SavedTicketFixture.check;

import dev.atmx.chunkclosure.fixture.SavedTicketFixture;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;

public final class DroneChunkloadFixture {
    public static void main(String[] args) throws Exception {
        var constructor = RegisterTicketControllersEvent.class.getDeclaredConstructor(Consumer.class);
        check(constructor.trySetAccessible(), "Registration event cannot be built");

        // Run the real, unpatched PneumaticCraft registration to capture its native controllers.
        var natives = new ArrayList<TicketController>();
        var forced = Class.forName("me.desht.pneumaticcraft.common.util.chunkloading.ForcedChunks");
        var instance = forced.getField("INSTANCE").get(null);
        forced.getMethod("registerTicketController", RegisterTicketControllersEvent.class)
            .invoke(instance, constructor.newInstance((Consumer<TicketController>) natives::add));
        var ids = List.of(ResourceLocation.parse("pneumaticcraft:programmable_controller"),
            ResourceLocation.parse("pneumaticcraft:drone_controller"));
        check(natives.stream().map(TicketController::id).toList().equals(ids)
            && natives.stream().allMatch(controller -> controller.callback() == null),
            "Native PneumaticCraft controllers changed (expected two without startup validation)");

        var registered = new ArrayList<TicketController>();
        var event = constructor.newInstance((Consumer<TicketController>) registered::add);
        for (var controller : natives) {
            SavedTickets.register(event, controller);
        }
        check(registered.stream().map(TicketController::id).toList().equals(ids)
            && registered.stream().allMatch(controller -> controller.callback() != null),
            "Expected the same two ids with startup callbacks");
        for (var controller : registered) {
            SavedTicketFixture.retirementCase(controller.id(), controller.callback());
        }
        System.out.println("PASS PneumaticCraft drone and controller same-id retiring registration, repeat restart and owner isolation");
    }
}
