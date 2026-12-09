package dev.atmx.sccartchunkhold;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.Consumer;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ForcedChunksSavedData;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import vswe.stevescarts.helpers.ForceChunkHelper;

public final class StevesCartsChunkHoldFixture {
    private static final ResourceLocation CARTS = ResourceLocation.parse("stevescarts:ticket_controller");
    private static final ResourceLocation OTHER = ResourceLocation.parse("mekanism:chunk_loader");
    private static final UUID CART = UUID.fromString("5f0c3c1e-8d1a-4d7e-9b36-0b9d7f1d2a41");
    private static final UUID SECOND_CART = UUID.fromString("a3e2c7d4-1f60-4b8b-8a47-6c7e0e8f9b12");
    private static final BlockPos BLOCK = new BlockPos(40, 70, -12);
    private static final long CELL = ChunkPos.asLong(2, -1);

    public static void main(String[] args) throws Exception {
        // Native registration: the publisher's static controller has no validator.
        var nativeController = ForceChunkHelper.CONTROLLER;
        check(nativeController.id().equals(CARTS) && nativeController.callback() == null, "Native controller changed");
        var registered = capture(ForceChunkHelper::registerTicketController);
        check(registered.size() == 1 && registered.get(0) == nativeController, "Native registration changed");
        var wrappedList = capture(event -> RetireAll.register(event, nativeController));
        check(wrappedList.size() == 1, "Adapter registration count differs");
        var wrapped = wrappedList.get(0);
        check(wrapped.id().equals(CARTS) && wrapped.callback() != null && wrapped != nativeController,
            "Adapter did not register a retiring controller under the native id");

        check(!CartChunkHold.admit(true) && !CartChunkHold.admit(false), "A ticket add or activation was admitted");
        check(CartChunkHold.settle(false, true) && !CartChunkHold.settle(true, true) && !CartChunkHold.settle(false, false),
            "Saved-flag settling decision differs");

        var controllers = ForcedChunkManager.class.getDeclaredField("controllers");
        check(controllers.trySetAccessible(), "Native test registration is unavailable");
        controllers.set(null, Map.of(CARTS, wrapped, OTHER, new TicketController(OTHER)));

        // Saved cart tickets (3x3 ticking around two carts, plus a block owner) with a vanilla force-load.
        var pure = new ForcedChunksSavedData();
        pure.getChunks().add(CELL);
        for (int dx = -1; dx <= 1; dx++) {
            for (int dz = -1; dz <= 1; dz++) {
                add(pure.getEntityForcedChunks(), CARTS, CART, ChunkPos.asLong(2 + dx, -1 + dz), true);
                add(pure.getEntityForcedChunks(), CARTS, SECOND_CART, ChunkPos.asLong(9 + dx, 4 + dz), true);
            }
        }
        add(pure.getBlockForcedChunks(), CARTS, BLOCK, CELL, false);
        pure = roundTrip(pure);
        check(helper(pure, CARTS).getEntityTickets().size() == 2 && !pure.isDirty(), "Expected clean seeded saves");
        // Any surviving ticket would make the real reinstaller touch the absent ServerLevel.
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getEntityForcedChunks().isEmpty() && pure.getBlockForcedChunks().isEmpty() && pure.isDirty(),
            "Validator kept a saved Steve's Carts ticket");
        check(pure.getChunks().contains(CELL), "Vanilla force-load changed");
        pure = roundTrip(pure);
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getEntityForcedChunks().isEmpty() && pure.getBlockForcedChunks().isEmpty() && !pure.isDirty()
            && pure.getChunks().contains(CELL), "Retired tickets resurrected after another save");

        var mixed = new ForcedChunksSavedData();
        mixed.getChunks().add(CELL);
        add(mixed.getEntityForcedChunks(), CARTS, CART, CELL, true);
        add(mixed.getBlockForcedChunks(), CARTS, BLOCK, CELL, false);
        add(mixed.getEntityForcedChunks(), OTHER, CART, CELL, true);
        add(mixed.getBlockForcedChunks(), OTHER, BLOCK, CELL, false);
        mixed = roundTrip(mixed);
        wrapped.callback().validateTickets(null, helper(mixed, CARTS));
        mixed = roundTrip(mixed);
        check(helper(mixed, CARTS).getBlockTickets().isEmpty() && helper(mixed, CARTS).getEntityTickets().isEmpty(),
            "Validator kept a Steve's Carts owner");
        check(helper(mixed, OTHER).getEntityTickets().get(CART).ticking().contains(CELL)
            && helper(mixed, OTHER).getBlockTickets().get(BLOCK).nonTicking().contains(CELL), "Foreign tickets changed");
        check(mixed.getChunks().contains(CELL), "Vanilla force-load changed");
        System.out.println("PASS Steve's Carts retiring controller, pre-reinstatement cleanup, no resurrection, foreign and vanilla retained");
    }

    private static List<TicketController> capture(Consumer<RegisterTicketControllersEvent> action) throws Exception {
        var out = new ArrayList<TicketController>();
        Constructor<RegisterTicketControllersEvent> constructor =
            RegisterTicketControllersEvent.class.getDeclaredConstructor(Consumer.class);
        check(constructor.trySetAccessible(), "Native registration event cannot be constructed");
        Consumer<TicketController> sink = out::add;
        action.accept(constructor.newInstance(sink));
        return out;
    }

    private static ForcedChunksSavedData roundTrip(ForcedChunksSavedData data) {
        return ForcedChunksSavedData.load(data.save(new CompoundTag(), null), null);
    }

    private static void add(ForcedChunkManager.TicketTracker<?> tracker, ResourceLocation controller,
                            Comparable<?> owner, long cell, boolean ticking) throws Exception {
        var nativeOwner = Class.forName("net.neoforged.neoforge.common.world.chunk.ForcedChunkManager$TicketOwner");
        var constructor = nativeOwner.getDeclaredConstructor(ResourceLocation.class, Comparable.class);
        var method = tracker.getClass().getDeclaredMethod("add", nativeOwner, long.class, boolean.class);
        check(constructor.trySetAccessible() && method.trySetAccessible(), "Native test cannot seed ticket data");
        check(Boolean.TRUE.equals(method.invoke(tracker, constructor.newInstance(controller, owner), cell, ticking)),
            "Fixture inserted a duplicated ticket");
    }

    private static TicketHelper helper(ForcedChunksSavedData data, ResourceLocation controller) throws Exception {
        Method gather = ForcedChunkManager.class.getDeclaredMethod("gatherTicketsById", ForcedChunkManager.TicketTracker.class);
        Constructor<TicketHelper> constructor = TicketHelper.class.getDeclaredConstructor(
            ForcedChunksSavedData.class, ResourceLocation.class, Map.class, Map.class);
        check(gather.trySetAccessible() && constructor.trySetAccessible(), "Native test cannot get the controller partition");
        return constructor.newInstance(data, controller, partition(gather, data.getBlockForcedChunks(), controller),
            partition(gather, data.getEntityForcedChunks(), controller));
    }

    private static Map<?, ?> partition(Method gather, ForcedChunkManager.TicketTracker<?> tracker,
                                       ResourceLocation controller) throws Exception {
        var partitions = (Map<?, ?>) gather.invoke(null, tracker);
        var entry = partitions.get(controller);
        return entry == null ? Map.of() : Map.copyOf((Map<?, ?>) entry);
    }

    private static void check(boolean success, String message) {
        if (!success) throw new AssertionError(message);
    }
}
