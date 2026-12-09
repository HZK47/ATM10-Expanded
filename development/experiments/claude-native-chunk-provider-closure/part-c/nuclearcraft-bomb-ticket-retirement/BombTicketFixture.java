package dev.atmx.ncbombretire;

import static dev.atmx.chunkclosure.fixture.SavedTicketFixture.check;

import dev.atmx.chunkclosure.fixture.SavedTicketFixture;
import java.util.ArrayList;
import java.util.function.Consumer;
import net.minecraft.resources.ResourceLocation;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;

public final class BombTicketFixture {
    public static void main(String[] args) throws Exception {
        // The id and absent callback are asserted from bytecode by build.py; the fixture uses the same shape.
        var id = ResourceLocation.parse("nuclearcraft:pu_239_bomb");
        var nativeController = new TicketController(id);
        var registered = new ArrayList<TicketController>();
        var constructor = RegisterTicketControllersEvent.class.getDeclaredConstructor(Consumer.class);
        check(constructor.trySetAccessible(), "Registration event cannot be built");
        SavedTickets.register(constructor.newInstance((Consumer<TicketController>) registered::add), nativeController);
        check(registered.size() == 1 && registered.get(0).id().equals(id) && registered.get(0).callback() != null,
            "Expected exactly one same-id controller with a startup callback");
        SavedTicketFixture.retirementCase(id, registered.get(0).callback());
        System.out.println("PASS NuclearCraft pu_239_bomb same-id retiring registration, repeat restart and owner isolation");
    }
}
