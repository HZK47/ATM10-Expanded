package dev.atmx.sccarthold;

import static dev.atmx.chunkclosure.fixture.SavedTicketFixture.check;

import dev.atmx.chunkclosure.fixture.SavedTicketFixture;
import java.util.ArrayList;
import java.util.function.Consumer;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;

public final class CartTicketFixture {
    public static void main(String[] args) throws Exception {
        var helper = Class.forName("vswe.stevescarts.helpers.ForceChunkHelper");
        var nativeController = (TicketController) helper.getField("CONTROLLER").get(null);
        var id = ResourceLocation.parse("stevescarts:ticket_controller");
        check(nativeController.id().equals(id) && nativeController.callback() == null,
            "Native Steve's Carts controller changed (expected no startup validation)");

        // Drive the compiled redirect handler with a real NeoForge registration event.
        var registered = new ArrayList<TicketController>();
        var constructor = RegisterTicketControllersEvent.class.getDeclaredConstructor(Consumer.class);
        check(constructor.trySetAccessible(), "Registration event cannot be built");
        var event = constructor.newInstance((Consumer<TicketController>) registered::add);
        var mixin = Class.forName("dev.atmx.sccarthold.mixin.TicketControllerHold");
        var handler = mixin.getDeclaredMethod("atmx$registerWithRetirement",
            RegisterTicketControllersEvent.class, TicketController.class);
        check(handler.trySetAccessible(), "Compiled redirect cannot be invoked");
        handler.invoke(null, event, nativeController);
        check(registered.size() == 1 && registered.get(0).id().equals(id) && registered.get(0).callback() != null,
            "Redirect did not register exactly one same-id controller with a callback");

        SavedTicketFixture.retirementCase(id, registered.get(0).callback());
        System.out.println("PASS Steve's Carts same-id retiring registration, repeat restart and owner isolation");
    }
}
