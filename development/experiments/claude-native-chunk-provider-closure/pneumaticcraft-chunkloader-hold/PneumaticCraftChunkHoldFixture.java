package dev.atmx.pncchunkhold;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.function.Consumer;
import me.desht.pneumaticcraft.common.util.chunkloading.ForcedChunks;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ForcedChunksSavedData;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import net.neoforged.neoforge.common.world.chunk.RegisterTicketControllersEvent;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;

public final class PneumaticCraftChunkHoldFixture {
    private static final ResourceLocation PC = ResourceLocation.parse("pneumaticcraft:programmable_controller");
    private static final ResourceLocation DRONE = ResourceLocation.parse("pneumaticcraft:drone_controller");
    private static final ResourceLocation OTHER = ResourceLocation.parse("mekanism:chunk_loader");
    private static final BlockPos CONTROLLER = new BlockPos(-80, 64, 33);
    private static final BlockPos SECOND_CONTROLLER = new BlockPos(150, 40, -7);
    private static final UUID DRONE_ID = UUID.fromString("0c6b6f2e-3e4a-4f0a-a5d5-1f4c8e2d7b90");
    private static final long CELL = ChunkPos.asLong(-5, 2);

    public static void main(String[] args) throws Exception {
        // Native registration: two callback-less controllers stored in the enum singleton.
        var registered = capture(ForcedChunks.INSTANCE::registerTicketController);
        check(registered.size() == 2 && registered.get(0) == ForcedChunks.INSTANCE.getPcController()
            && registered.get(1) == ForcedChunks.INSTANCE.getDroneController(), "Native registration changed");
        check(registered.get(0).id().equals(PC) && registered.get(1).id().equals(DRONE)
            && registered.get(0).callback() == null && registered.get(1).callback() == null, "Native controllers changed");
        var wrapped = capture(event -> registered.forEach(controller -> RetireAll.register(event, controller)));
        check(wrapped.size() == 2 && wrapped.get(0).id().equals(PC) && wrapped.get(1).id().equals(DRONE)
            && wrapped.get(0).callback() != null && wrapped.get(1).callback() != null,
            "Adapter did not register retiring controllers under the native ids");

        check(!PncChunkHold.admit(), "A chunk was admitted");
        for (int amount : new int[] {-5, -20, -30, -10}) {
            check(PncChunkHold.chunkloadAir(amount) == 0, "Chunk-loading air charge kept");
        }

        var controllers = ForcedChunkManager.class.getDeclaredField("controllers");
        check(controllers.trySetAccessible(), "Native test registration is unavailable");
        controllers.set(null, Map.of(PC, wrapped.get(0), DRONE, wrapped.get(1), OTHER, new TicketController(OTHER)));

        var pure = new ForcedChunksSavedData();
        pure.getChunks().add(CELL);
        for (int dx = -1; dx <= 1; dx++) {
            for (int dz = -1; dz <= 1; dz++) {
                add(pure.getBlockForcedChunks(), PC, CONTROLLER, ChunkPos.asLong(-5 + dx, 2 + dz), true);
                add(pure.getEntityForcedChunks(), DRONE, DRONE_ID, ChunkPos.asLong(12 + dx, 3 + dz), true);
            }
        }
        add(pure.getBlockForcedChunks(), PC, SECOND_CONTROLLER, CELL, true);
        add(pure.getEntityForcedChunks(), PC, DRONE_ID, CELL, false);
        add(pure.getBlockForcedChunks(), DRONE, CONTROLLER, CELL, false);
        pure = roundTrip(pure);
        check(helper(pure, PC).getBlockTickets().size() == 2 && helper(pure, DRONE).getEntityTickets().size() == 1
            && !pure.isDirty(), "Expected clean seeded saves");
        // Any surviving ticket would make the real reinstaller touch the absent ServerLevel.
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getBlockForcedChunks().isEmpty() && pure.getEntityForcedChunks().isEmpty() && pure.isDirty(),
            "Validator kept a saved PneumaticCraft ticket");
        pure = roundTrip(pure);
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getBlockForcedChunks().isEmpty() && pure.getEntityForcedChunks().isEmpty() && !pure.isDirty()
            && pure.getChunks().contains(CELL), "Retired tickets resurrected after another save");

        var mixed = new ForcedChunksSavedData();
        mixed.getChunks().add(CELL);
        add(mixed.getBlockForcedChunks(), PC, CONTROLLER, CELL, true);
        add(mixed.getEntityForcedChunks(), DRONE, DRONE_ID, CELL, true);
        add(mixed.getBlockForcedChunks(), OTHER, CONTROLLER, CELL, false);
        add(mixed.getEntityForcedChunks(), OTHER, DRONE_ID, CELL, true);
        mixed = roundTrip(mixed);
        wrapped.get(0).callback().validateTickets(null, helper(mixed, PC));
        wrapped.get(1).callback().validateTickets(null, helper(mixed, DRONE));
        mixed = roundTrip(mixed);
        for (var id : new ResourceLocation[] {PC, DRONE}) {
            check(helper(mixed, id).getBlockTickets().isEmpty() && helper(mixed, id).getEntityTickets().isEmpty(),
                "Validator kept a PneumaticCraft owner: " + id);
        }
        check(helper(mixed, OTHER).getBlockTickets().get(CONTROLLER).nonTicking().contains(CELL)
            && helper(mixed, OTHER).getEntityTickets().get(DRONE_ID).ticking().contains(CELL), "Foreign tickets changed");
        check(mixed.getChunks().contains(CELL), "Vanilla force-load changed");
        System.out.println("PASS PneumaticCraft retiring controllers, pre-reinstatement cleanup, no resurrection, foreign and vanilla retained");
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
