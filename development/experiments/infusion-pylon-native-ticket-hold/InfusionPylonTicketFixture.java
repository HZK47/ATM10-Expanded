package dev.atmx.pylonhold;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ForcedChunksSavedData;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import net.permutated.pylons.util.ChunkManager;
import net.permutated.pylons.util.Location;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

public final class InfusionPylonTicketFixture {
    private static final ResourceLocation PYLONS = ResourceLocation.parse("pylons:block");
    private static final ResourceLocation OTHER = ResourceLocation.parse("mekanism:chunk_loader");
    private static final BlockPos PYLON = new BlockPos(-17, 72, 48);
    private static final BlockPos OTHER_PYLON = new BlockPos(32, 64, 48);
    private static final UUID OWNER = UUID.fromString("737a0b48-a703-47e9-9a7c-5adfa78c7253");
    private static final UUID NEXT_OWNER = UUID.fromString("c641ce4f-c99a-4cbc-98c8-c9a993b7f761");
    private static final long CELL = ChunkPos.asLong(-2, 3);
    private static final long SECOND = ChunkPos.asLong(2, 3);

    public static void main(String[] args) throws Exception {
        exerciseCompiledGuard();

        // Use the publisher's registered controller and original startup validator.
        var field = ChunkManager.class.getDeclaredField("controller");
        check(field.trySetAccessible(), "Native Pylons controller cannot be inspected");
        var controller = (TicketController) field.get(null);
        check(controller.id().equals(PYLONS) && controller.callback() != null, "Wrong native controller");
        var controllers = ForcedChunkManager.class.getDeclaredField("controllers");
        check(controllers.trySetAccessible(), "Native test registration is unavailable");
        controllers.set(null, Map.of(PYLONS, controller, OTHER, new TicketController(OTHER)));

        var pure = new ForcedChunksSavedData();
        add(pure.getBlockForcedChunks(), PYLONS, PYLON, CELL, false);
        add(pure.getBlockForcedChunks(), PYLONS, OTHER_PYLON, SECOND, false);
        pure = roundTrip(pure);
        check(!pure.getBlockForcedChunks().isEmpty() && !pure.isDirty(), "Expected clean native saves");
        // Any surviving ticket would make the real reinstaller access the absent ServerLevel.
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getBlockForcedChunks().isEmpty() && pure.isDirty(), "Native cleanup retained a Pylons block ticket");
        pure = roundTrip(pure);
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getBlockForcedChunks().isEmpty() && !pure.isDirty(), "Retired tickets replayed after another save");

        var mixed = new ForcedChunksSavedData();
        mixed.getChunks().add(CELL);
        add(mixed.getBlockForcedChunks(), PYLONS, PYLON, CELL, false);
        add(mixed.getBlockForcedChunks(), PYLONS, OTHER_PYLON, SECOND, false);
        add(mixed.getBlockForcedChunks(), OTHER, PYLON, CELL, false);
        add(mixed.getBlockForcedChunks(), OTHER, PYLON, SECOND, true);
        add(mixed.getEntityForcedChunks(), OTHER, OWNER, CELL, true);
        add(mixed.getEntityForcedChunks(), PYLONS, OWNER, CELL, false);
        var unrelatedDimension = roundTrip(mixed);
        mixed = roundTrip(mixed);
        controller.callback().validateTickets(null, helper(mixed, PYLONS));
        mixed = roundTrip(mixed);
        check(helper(mixed, PYLONS).getBlockTickets().isEmpty(), "Native validator kept an obsolete block owner");
        var foreign = helper(mixed, OTHER).getBlockTickets().get(PYLON);
        check(foreign.nonTicking().contains(CELL) && foreign.ticking().contains(SECOND), "Foreign block tickets changed");
        check(helper(mixed, OTHER).getEntityTickets().get(OWNER).ticking().contains(CELL), "Foreign entity tickets changed");
        check(helper(mixed, PYLONS).getEntityTickets().get(OWNER).nonTicking().contains(CELL), "Native block cleanup changed an entity owner");
        check(mixed.getChunks().contains(CELL), "Vanilla administrative force-load changed");
        check(helper(unrelatedDimension, PYLONS).getBlockTickets().containsKey(PYLON), "Another dimension changed");
        System.out.println("PASS compiled Pylons guard, native map lifecycle, pre-reinstatement and owner isolation");
    }

    private static void exerciseCompiledGuard() throws Exception {
        var loaded = locations("loaded");
        var unloaded = locations("unloaded");
        var overworld = ResourceKey.create(Registries.DIMENSION, ResourceLocation.parse("minecraft:overworld"));
        loaded.put(OWNER, new Location(overworld, PYLON, -2, 3));
        unloaded.put(NEXT_OWNER, new Location(overworld, OTHER_PYLON, 2, 3));
        var beforeLoaded = Map.copyOf(loaded);
        var beforeUnloaded = Map.copyOf(unloaded);

        var mixin = Class.forName("dev.atmx.pylonhold.mixin.InfusionPylonTicketMixin");
        var hold = mixin.getDeclaredMethod("atmx$holdTicketAdd", UUID.class, ServerLevel.class, BlockPos.class, CallbackInfo.class);
        check(hold.trySetAccessible(), "Compiled callback cannot be invoked");
        for (var owner : new UUID[] {OWNER, NEXT_OWNER}) {
            var callback = new CallbackInfo("loadChunk", true);
            hold.invoke(null, owner, null, PYLON, callback);
            check(callback.isCancelled(), "Compiled callback did not refuse the add");
        }
        check(loaded.equals(beforeLoaded) && unloaded.equals(beforeUnloaded), "The guard changed native lease maps");
        ChunkManager.beforeServerStopped(null);
        check(loaded.isEmpty() && unloaded.isEmpty(), "Native stop retained an in-process lease");
        loaded.putAll(beforeLoaded);
        unloaded.putAll(beforeUnloaded);
        ChunkManager.afterServerStarted(null);
        check(loaded.isEmpty() && unloaded.isEmpty(), "Native start retained an in-process lease");
    }

    @SuppressWarnings("unchecked")
    private static Map<UUID, Location> locations(String field) throws Exception {
        var member = ChunkManager.class.getDeclaredField(field);
        check(member.trySetAccessible(), "Native lease map cannot be read");
        return (Map<UUID, Location>) member.get(null);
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
