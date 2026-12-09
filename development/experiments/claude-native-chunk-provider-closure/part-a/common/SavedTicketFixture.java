package dev.atmx.chunkclosure.fixture;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ForcedChunksSavedData;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import net.neoforged.neoforge.common.world.chunk.LoadingValidationCallback;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;

/**
 * Detached NeoForge 21.1.266 saved-ticket harness shared by the part-a holds. It drives the real
 * ForcedChunkManager startup path without a ServerLevel: any ticket that survives validation would make the
 * real reinstaller dereference the absent level, so a clean return proves the partition was retired first.
 */
public final class SavedTicketFixture {
    public static final ResourceLocation FOREIGN = ResourceLocation.parse("mekanism:chunk_loader");
    public static final BlockPos BLOCK_OWNER = new BlockPos(-17, 72, 48);
    public static final BlockPos SECOND_BLOCK_OWNER = new BlockPos(32, 64, 48);
    public static final UUID ENTITY_OWNER = UUID.fromString("737a0b48-a703-47e9-9a7c-5adfa78c7253");
    public static final UUID SECOND_ENTITY_OWNER = UUID.fromString("c641ce4f-c99a-4cbc-98c8-c9a993b7f761");
    public static final long CELL = ChunkPos.asLong(-2, 3);
    public static final long SECOND = ChunkPos.asLong(2, 3);

    private SavedTicketFixture() {}

    /** Proves that a controller registered with {@code callback} retires every saved owner of its partition. */
    public static void retirementCase(ResourceLocation id, LoadingValidationCallback callback) throws Exception {
        retirementCase(id, callback, true);
    }

    /** {@code blockOwners=false} for providers whose bytecode only ever issues UUID (entity) tickets. */
    public static void retirementCase(ResourceLocation id, LoadingValidationCallback callback, boolean blockOwners)
            throws Exception {
        register(Map.of(id, new TicketController(id, callback), FOREIGN, new TicketController(FOREIGN)));

        var pure = new ForcedChunksSavedData();
        if (blockOwners) {
            add(pure.getBlockForcedChunks(), id, BLOCK_OWNER, CELL, true);
            add(pure.getBlockForcedChunks(), id, SECOND_BLOCK_OWNER, SECOND, false);
        }
        add(pure.getEntityForcedChunks(), id, ENTITY_OWNER, CELL, true);
        add(pure.getEntityForcedChunks(), id, SECOND_ENTITY_OWNER, SECOND, false);
        pure = roundTrip(pure);
        check(pure.getBlockForcedChunks().isEmpty() != blockOwners && !pure.getEntityForcedChunks().isEmpty()
            && !pure.isDirty(), "Expected clean native saves");
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getBlockForcedChunks().isEmpty() && pure.getEntityForcedChunks().isEmpty() && pure.isDirty(),
            "Startup validation retained a held ticket");
        pure = roundTrip(pure);
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getBlockForcedChunks().isEmpty() && pure.getEntityForcedChunks().isEmpty() && !pure.isDirty(),
            "Retired tickets replayed after another save");

        var mixed = new ForcedChunksSavedData();
        mixed.getChunks().add(CELL);
        if (blockOwners) {
            add(mixed.getBlockForcedChunks(), id, BLOCK_OWNER, CELL, true);
        }
        add(mixed.getEntityForcedChunks(), id, ENTITY_OWNER, SECOND, true);
        add(mixed.getBlockForcedChunks(), FOREIGN, BLOCK_OWNER, CELL, false);
        add(mixed.getEntityForcedChunks(), FOREIGN, ENTITY_OWNER, SECOND, true);
        var otherDimension = roundTrip(mixed);
        mixed = roundTrip(mixed);
        callback.validateTickets(null, helper(mixed, id));
        mixed = roundTrip(mixed);
        check(helper(mixed, id).getBlockTickets().isEmpty() && helper(mixed, id).getEntityTickets().isEmpty(),
            "Held partition kept an owner");
        check(helper(mixed, FOREIGN).getBlockTickets().get(BLOCK_OWNER).nonTicking().contains(CELL)
            && helper(mixed, FOREIGN).getEntityTickets().get(ENTITY_OWNER).ticking().contains(SECOND),
            "Foreign controller tickets changed");
        check(mixed.getChunks().contains(CELL), "Vanilla administrative force-load changed");
        check(helper(otherDimension, id).getEntityTickets().containsKey(ENTITY_OWNER), "Another dimension changed");
    }

    @SuppressWarnings("unchecked")
    public static Map<ResourceLocation, TicketController> register(Map<ResourceLocation, TicketController> selected)
            throws Exception {
        var controllers = ForcedChunkManager.class.getDeclaredField("controllers");
        check(controllers.trySetAccessible(), "Native test registration is unavailable");
        var previous = (Map<ResourceLocation, TicketController>) controllers.get(null);
        controllers.set(null, new HashMap<>(selected));
        return previous;
    }

    public static ForcedChunksSavedData roundTrip(ForcedChunksSavedData data) {
        return ForcedChunksSavedData.load(data.save(new CompoundTag(), null), null);
    }

    public static void add(ForcedChunkManager.TicketTracker<?> tracker, ResourceLocation controller,
                           Comparable<?> owner, long cell, boolean ticking) throws Exception {
        var nativeOwner = Class.forName("net.neoforged.neoforge.common.world.chunk.ForcedChunkManager$TicketOwner");
        var constructor = nativeOwner.getDeclaredConstructor(ResourceLocation.class, Comparable.class);
        var insert = tracker.getClass().getDeclaredMethod("add", nativeOwner, long.class, boolean.class);
        check(constructor.trySetAccessible() && insert.trySetAccessible(), "Native test cannot seed ticket data");
        check(Boolean.TRUE.equals(insert.invoke(tracker, constructor.newInstance(controller, owner), cell, ticking)),
            "Fixture inserted a duplicated ticket");
    }

    public static TicketHelper helper(ForcedChunksSavedData data, ResourceLocation controller) throws Exception {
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

    public static void check(boolean success, String message) {
        if (!success) throw new AssertionError(message);
    }
}
