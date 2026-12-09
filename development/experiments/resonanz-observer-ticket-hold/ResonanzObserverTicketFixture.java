package dev.atmx.resonanzhold;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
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

public final class ResonanzObserverTicketFixture {
    private static final ResourceLocation OBSERVER = ResourceLocation.parse("immersiveengineering:resonanz_observer");
    private static final ResourceLocation OTHER = ResourceLocation.parse("mekanism:chunk_loader");
    private static final BlockPos MASTER = new BlockPos(-17, 72, 48);
    private static final BlockPos SECOND = new BlockPos(-16, 64, 48);
    private static final UUID ENTITY_OWNER = UUID.fromString("a8628f70-4f4d-4241-9b2b-2b916fdc7c5c");
    private static final long CELL = ChunkPos.asLong(-2, 3);
    private static final long OLD_RADIUS_CELL = ChunkPos.asLong(-5, 7);

    public static void main(String[] args) throws Exception {
        var hold = ResonanzObserverHold.holdSavedTickets((level, helper) -> {
            throw new AssertionError("Denied startup must never run IE's master block lookup.");
        });
        try {
            ResonanzObserverHold.holdSavedTickets(null);
            throw new AssertionError("The expected pinned native validator was absent.");
        } catch (IllegalStateException expected) {
            check(expected.getMessage().contains("missing"), "Unexpected validation failure");
        }

        var controllers = ForcedChunkManager.class.getDeclaredField("controllers");
        check(controllers.trySetAccessible(), "Native test registration is unavailable");
        controllers.set(null, Map.of(OBSERVER, new TicketController(OBSERVER, hold), OTHER, new TicketController(OTHER)));

        var saved = new ForcedChunksSavedData();
        add(saved.getBlockForcedChunks(), OBSERVER, MASTER, CELL, true);
        add(saved.getBlockForcedChunks(), OBSERVER, MASTER, OLD_RADIUS_CELL, false);
        add(saved.getBlockForcedChunks(), OBSERVER, SECOND, OLD_RADIUS_CELL, true);
        saved = roundTrip(saved);
        check(!saved.getBlockForcedChunks().isEmpty() && !saved.isDirty(), "Expected clean native saves");
        // Any surviving saved ticket would cause the real reinstaller to access this absent ServerLevel.
        ForcedChunkManager.reinstatePersistentChunks(null, saved);
        check(saved.getBlockForcedChunks().isEmpty() && saved.isDirty(), "Startup failed to retire the Observer before loading");
        var restored = roundTrip(saved);
        ForcedChunkManager.reinstatePersistentChunks(null, restored);
        check(restored.getBlockForcedChunks().isEmpty() && !restored.isDirty(), "Retired tickets replayed after another save");

        var mixed = new ForcedChunksSavedData();
        mixed.getChunks().add(CELL);
        add(mixed.getBlockForcedChunks(), OBSERVER, MASTER, CELL, true);
        add(mixed.getBlockForcedChunks(), OBSERVER, MASTER, OLD_RADIUS_CELL, false);
        add(mixed.getBlockForcedChunks(), OTHER, MASTER, CELL, true);
        add(mixed.getBlockForcedChunks(), OTHER, MASTER, OLD_RADIUS_CELL, false);
        add(mixed.getEntityForcedChunks(), OBSERVER, ENTITY_OWNER, CELL, true);
        add(mixed.getEntityForcedChunks(), OTHER, ENTITY_OWNER, CELL, true);
        var unrelatedDimension = roundTrip(mixed);
        mixed = roundTrip(mixed);
        hold.validateTickets(null, helper(mixed, OBSERVER));
        mixed = roundTrip(mixed);
        check(helper(mixed, OBSERVER).getBlockTickets().isEmpty(), "Observer retained obsolete saved block tickets");
        var foreign = helper(mixed, OTHER).getBlockTickets().get(MASTER);
        check(foreign.ticking().contains(CELL) && foreign.nonTicking().contains(OLD_RADIUS_CELL), "Foreign block tickets changed");
        check(helper(mixed, OBSERVER).getEntityTickets().get(ENTITY_OWNER).ticking().contains(CELL),
            "Observer's block cleanup modified an entity owner record");
        check(helper(mixed, OTHER).getEntityTickets().get(ENTITY_OWNER).ticking().contains(CELL), "Foreign entity tickets changed");
        check(mixed.getChunks().contains(CELL), "Vanilla administrative force-load changed");
        check(helper(unrelatedDimension, OBSERVER).getBlockTickets().containsKey(MASTER), "Another dimension changed");
        System.out.println("PASS native Observer pre-reinstatement, repeated saves, and block owner isolation");
    }

    private static ForcedChunksSavedData roundTrip(ForcedChunksSavedData data) {
        return ForcedChunksSavedData.load(data.save(new CompoundTag(), null), null);
    }

    private static void add(ForcedChunkManager.TicketTracker<?> tracker, ResourceLocation controller,
                            Comparable<?> owner, long cell, boolean ticking) throws Exception {
        Class<?> nativeOwner = Class.forName("net.neoforged.neoforge.common.world.chunk.ForcedChunkManager$TicketOwner");
        Constructor<?> constructor = nativeOwner.getDeclaredConstructor(ResourceLocation.class, Comparable.class);
        Method add = tracker.getClass().getDeclaredMethod("add", nativeOwner, long.class, boolean.class);
        check(constructor.trySetAccessible() && add.trySetAccessible(), "Native test setup cannot seed ticket data");
        check(Boolean.TRUE.equals(add.invoke(tracker, constructor.newInstance(controller, owner), cell, ticking)),
            "Fixture inserted a duplicated ticket");
    }

    private static TicketHelper helper(ForcedChunksSavedData data, ResourceLocation controller) throws Exception {
        Method gather = ForcedChunkManager.class.getDeclaredMethod("gatherTicketsById", ForcedChunkManager.TicketTracker.class);
        var constructor = TicketHelper.class.getDeclaredConstructor(ForcedChunksSavedData.class, ResourceLocation.class, Map.class, Map.class);
        check(gather.trySetAccessible() && constructor.trySetAccessible(), "Native test setup cannot get the controller partition");
        return constructor.newInstance(data, controller, partition(gather, data.getBlockForcedChunks(), controller),
            partition(gather, data.getEntityForcedChunks(), controller));
    }

    private static Map<?, ?> partition(Method gather, ForcedChunkManager.TicketTracker<?> tracker,
                                       ResourceLocation controller) throws Exception {
        var partitions = (Map<?, ?>) gather.invoke(null, tracker);
        var bucket = partitions.get(controller);
        return bucket == null ? Map.of() : Map.copyOf((Map<?, ?>) bucket);
    }

    private static void check(boolean success, String message) {
        if (!success) throw new AssertionError(message);
    }
}
