package dev.atmx.cmchunkhold;

import dev.compactmods.machines.api.CompactMachines;
import dev.compactmods.machines.api.room.upgrade.IRoomUpgradeManager;
import dev.compactmods.machines.api.room.upgrade.RoomUpgradeInstance;
import dev.compactmods.machines.room.upgrade.example.ChunkLoaderUpgradeComponent;
import dev.compactmods.machines.server.CompactMachinesServer;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ForcedChunksSavedData;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Detached check with the real Compact Machines controller and validator, NeoForge saved data and the compiled hold. */
public final class ChunkLoaderUpgradeTicketFixture {
    private static final ResourceLocation CM = ResourceLocation.parse("compactmachines:chunkloader_upgrade");
    private static final ResourceLocation OTHER = ResourceLocation.parse("mekanism:chunk_loader");
    private static final BlockPos BLOCK = new BlockPos(-17, 72, 48);
    private static final UUID UPGRADE = UUID.fromString("737a0b48-a703-47e9-9a7c-5adfa78c7253");
    private static final UUID SECOND_UPGRADE = UUID.fromString("c641ce4f-c99a-4cbc-98c8-c9a993b7f761");
    private static final long CELL = ChunkPos.asLong(-2, 3);
    private static final long SECOND = ChunkPos.asLong(2, 3);

    public static void main(String[] args) throws Exception {
        // 1. Compiled hold cancels before the native body touches the upgrade instance.
        var mixinClass = Class.forName("dev.atmx.cmchunkhold.mixin.ChunkLoaderUpgradeTicketMixin");
        var constructor = mixinClass.getDeclaredConstructor();
        var hold = mixinClass.getDeclaredMethod("atmx$holdRoomTickets", RoomUpgradeInstance.class, CallbackInfo.class);
        check(constructor.trySetAccessible() && hold.trySetAccessible(), "Compiled hold cannot be invoked");
        var info = new CallbackInfo("handle", true);
        hold.invoke(constructor.newInstance(), null, info);
        check(info.isCancelled(), "Compiled hold did not cancel AppliedHandler.handle");
        try {
            new ChunkLoaderUpgradeComponent.AppliedHandler().handle(null);
            throw new AssertionError("Native AppliedHandler no longer reads the upgrade instance first");
        } catch (NullPointerException expected) {
            // Without the hold the native body runs and immediately resolves the room.
        }

        // 2. Real controller and native validator.
        var controller = CompactMachinesServer.CHUNK_TICKET_CONTROLLER;
        check(controller.id().equals(CM) && controller.callback() != null, "Wrong native Compact Machines controller");
        var managerField = CompactMachines.class.getDeclaredField("UPGRADE_MANAGER");
        check(managerField.trySetAccessible(), "Upgrade manager cannot be seeded");
        register(Map.of(CM, controller, OTHER, new TicketController(OTHER)));

        // Before ServerAboutToStart the manager is null and the native validator keeps everything.
        managerField.set(null, null);
        var early = new ForcedChunksSavedData();
        add(early.getEntityForcedChunks(), CM, UPGRADE, CELL, true);
        controller.callback().validateTickets(null, helper(early, CM));
        check(!early.getEntityForcedChunks().isEmpty() && !early.isDirty(), "Expected the validator to wait for its manager");

        // CompactMachines.reloadServices sets the manager on ServerAboutToStart, before levels load.
        managerField.set(null, Proxy.newProxyInstance(IRoomUpgradeManager.class.getClassLoader(),
            new Class<?>[] {IRoomUpgradeManager.class},
            (proxy, method, arguments) -> { throw new AssertionError("Validator consulted the manager: " + method); }));

        // 3. Real NeoForge startup with a null level: any surviving ticket would dereference the absent level.
        var pure = new ForcedChunksSavedData();
        add(pure.getEntityForcedChunks(), CM, UPGRADE, CELL, true);
        add(pure.getEntityForcedChunks(), CM, UPGRADE, SECOND, true);
        add(pure.getEntityForcedChunks(), CM, SECOND_UPGRADE, SECOND, false);
        pure = roundTrip(pure);
        check(!pure.getEntityForcedChunks().isEmpty() && !pure.isDirty(), "Expected clean native saves");
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getEntityForcedChunks().isEmpty() && pure.isDirty(), "Native startup retained a room ticket");
        pure = roundTrip(pure);
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getEntityForcedChunks().isEmpty() && !pure.isDirty(), "Retired room tickets replayed after another save");

        // 4. Owner isolation.
        var mixed = new ForcedChunksSavedData();
        mixed.getChunks().add(CELL);
        add(mixed.getEntityForcedChunks(), CM, UPGRADE, CELL, true);
        add(mixed.getEntityForcedChunks(), CM, SECOND_UPGRADE, SECOND, true);
        add(mixed.getBlockForcedChunks(), CM, BLOCK, CELL, true);
        add(mixed.getBlockForcedChunks(), OTHER, BLOCK, CELL, false);
        add(mixed.getEntityForcedChunks(), OTHER, UPGRADE, SECOND, true);
        var otherDimension = roundTrip(mixed);
        mixed = roundTrip(mixed);
        controller.callback().validateTickets(null, helper(mixed, CM));
        mixed = roundTrip(mixed);
        check(helper(mixed, CM).getEntityTickets().isEmpty(), "Native validator kept a room owner");
        // Native validator is entity-only; Compact Machines never issues block tickets (asserted statically).
        check(helper(mixed, CM).getBlockTickets().containsKey(BLOCK), "Native validator semantics changed");
        check(helper(mixed, OTHER).getBlockTickets().get(BLOCK).nonTicking().contains(CELL)
            && helper(mixed, OTHER).getEntityTickets().get(UPGRADE).ticking().contains(SECOND),
            "Foreign controller tickets changed");
        check(mixed.getChunks().contains(CELL), "Vanilla administrative force-load changed");
        check(helper(otherDimension, CM).getEntityTickets().containsKey(SECOND_UPGRADE), "Another dimension changed");
        System.out.println("PASS compiled Compact Machines applied-handler hold, native room-ticket retirement before reattach, repeat restart and owner isolation");
    }

    private static void register(Map<ResourceLocation, TicketController> selected) throws Exception {
        var controllers = ForcedChunkManager.class.getDeclaredField("controllers");
        check(controllers.trySetAccessible(), "Native test registration is unavailable");
        controllers.set(null, new HashMap<>(selected));
    }

    private static ForcedChunksSavedData roundTrip(ForcedChunksSavedData data) {
        return ForcedChunksSavedData.load(data.save(new CompoundTag(), null), null);
    }

    private static void add(ForcedChunkManager.TicketTracker<?> tracker, ResourceLocation controller,
                            Comparable<?> owner, long cell, boolean ticking) throws Exception {
        var nativeOwner = Class.forName("net.neoforged.neoforge.common.world.chunk.ForcedChunkManager$TicketOwner");
        var constructor = nativeOwner.getDeclaredConstructor(ResourceLocation.class, Comparable.class);
        var insert = tracker.getClass().getDeclaredMethod("add", nativeOwner, long.class, boolean.class);
        check(constructor.trySetAccessible() && insert.trySetAccessible(), "Native test cannot seed ticket data");
        check(Boolean.TRUE.equals(insert.invoke(tracker, constructor.newInstance(controller, owner), cell, ticking)),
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
