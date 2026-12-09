package dev.atmx.arsaddchunkhold;

import com.github.jarva.arsadditions.common.ritual.RitualChunkLoading;
import com.github.jarva.arsadditions.server.storage.ChunkLoadingData;
import com.hollingsworth.arsnouveau.common.block.tile.RitualBrazierTile;
import java.lang.reflect.Constructor;
import java.lang.reflect.Method;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ForcedChunksSavedData;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import net.neoforged.neoforge.common.world.chunk.LoadingValidationCallback;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Detached check with the real NeoForge saved-ticket classes and the real Ars classes. Minecraft is not started. */
public final class ArsAdditionsRitualHoldFixture {
    private static final ResourceLocation ARS = ResourceLocation.parse("ars_additions:chunk_loading");
    private static final ResourceLocation OTHER = ResourceLocation.parse("mekanism:chunk_loader");
    private static final UUID OWNER = UUID.fromString("737a0b48-a703-47e9-9a7c-5adfa78c7253");
    private static final UUID NEXT_OWNER = UUID.fromString("c641ce4f-c99a-4cbc-98c8-c9a993b7f761");
    private static final BlockPos BRAZIER = new BlockPos(-17, 72, 48);
    private static final long CELL = ChunkPos.asLong(-2, 3);
    private static final long SECOND = ChunkPos.asLong(2, 3);
    private static final String MIXIN = "dev.atmx.arsaddchunkhold.mixin.ChunkLoadingDataMixin";

    public static void main(String[] args) throws Exception {
        // The publisher's real controller: same id, with its native validator registered as the callback.
        check(ChunkLoadingData.TICKET_CONTROLLER.id().equals(ARS) && ChunkLoadingData.TICKET_CONTROLLER.callback() != null,
            "Native Ars Additions controller differs");
        compiledFlagHandlers();
        var retire = staticHandler("atmx$retireSaved", ServerLevel.class, TicketHelper.class, CallbackInfo.class);
        // Model of the native validator (keeps owners still in the ledger, here OWNER) followed by the RETURN hook.
        LoadingValidationCallback validator = (level, tickets) -> {
            for (var owner : Set.copyOf(tickets.getEntityTickets().keySet())) {
                if (!owner.equals(OWNER)) tickets.removeAllTickets(owner);
            }
            invoke(retire, level, tickets, new CallbackInfo("validateTickets", false));
        };
        savedRetirement(validator);
        ritualHelpers();
        System.out.println("PASS compiled add refusals, release pass-through, migration drop, partition retirement,"
            + " owner isolation and server ritual finish");
    }

    private static void compiledFlagHandlers() throws Exception {
        var update = staticHandler("atmx$refuseAdd", ServerLevel.class, UUID.class, ChunkPos.class, boolean.class,
            CallbackInfoReturnable.class);
        var add = new CallbackInfoReturnable<Boolean>("updateChunk", true);
        update.invoke(null, null, OWNER, new ChunkPos(-2, 3), true, add);
        check(add.isCancelled() && Boolean.FALSE.equals(add.getReturnValue()), "Ledger and ticket add was not refused");
        var release = new CallbackInfoReturnable<Boolean>("updateChunk", true);
        update.invoke(null, null, OWNER, new ChunkPos(-2, 3), false, release);
        check(!release.isCancelled(), "Native release did not pass through");

        var login = staticHandler("atmx$refuseLoginReplay", MinecraftServer.class, UUID.class, boolean.class, CallbackInfo.class);
        var replay = new CallbackInfo("loadChunks", true);
        login.invoke(null, null, OWNER, true, replay);
        check(replay.isCancelled(), "Login replay was not refused");
        var logout = new CallbackInfo("loadChunks", true);
        login.invoke(null, null, OWNER, false, logout);
        check(!logout.isCancelled(), "Logout release did not pass through");

        var migration = staticHandler("atmx$dropMigrationAdd", TicketController.class, ServerLevel.class, UUID.class,
            int.class, int.class, boolean.class, boolean.class);
        // A null controller and level prove the migration add returns without reaching NeoForge.
        check(Boolean.FALSE.equals(migration.invoke(null, null, null, OWNER, -2, 3, true, true)), "Migration add was not dropped");
    }

    private static void savedRetirement(LoadingValidationCallback validator) throws Exception {
        var controllers = ForcedChunkManager.class.getDeclaredField("controllers");
        check(controllers.trySetAccessible(), "Native test registration is unavailable");
        controllers.set(null, Map.of(ARS, new TicketController(ARS, validator), OTHER, new TicketController(OTHER)));

        // Only Ars tickets: the real reinstaller must find nothing left to attach (a survivor would touch the null level).
        var pure = new ForcedChunksSavedData();
        add(pure.getEntityForcedChunks(), ARS, OWNER, CELL, true);
        add(pure.getEntityForcedChunks(), ARS, OWNER, SECOND, true);
        add(pure.getEntityForcedChunks(), ARS, NEXT_OWNER, SECOND, true);
        add(pure.getBlockForcedChunks(), ARS, BRAZIER, CELL, false);
        pure = roundTrip(pure);
        check(!pure.getEntityForcedChunks().isEmpty() && !pure.isDirty(), "Expected clean native saves");
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getEntityForcedChunks().isEmpty() && pure.getBlockForcedChunks().isEmpty() && pure.isDirty(),
            "Startup kept a saved Ars ticket");
        pure = roundTrip(pure);
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getEntityForcedChunks().isEmpty() && pure.getBlockForcedChunks().isEmpty() && !pure.isDirty(),
            "Retired tickets came back after another save");

        // Mixed data: foreign controller, vanilla /forceload and another dimension are retained.
        var mixed = new ForcedChunksSavedData();
        mixed.getChunks().add(CELL);
        add(mixed.getEntityForcedChunks(), ARS, OWNER, CELL, true);
        add(mixed.getEntityForcedChunks(), ARS, NEXT_OWNER, SECOND, true);
        add(mixed.getBlockForcedChunks(), ARS, BRAZIER, CELL, true);
        add(mixed.getEntityForcedChunks(), OTHER, OWNER, CELL, true);
        add(mixed.getBlockForcedChunks(), OTHER, BRAZIER, SECOND, false);
        var otherDimension = roundTrip(mixed);
        mixed = roundTrip(mixed);
        var view = helper(mixed, ARS);
        validator.validateTickets(null, view);
        check(view.getEntityTickets().size() == 2 && view.getBlockTickets().size() == 1,
            "The validator view is not a copy of the saved partition");
        mixed = roundTrip(mixed);
        check(helper(mixed, ARS).getEntityTickets().isEmpty() && helper(mixed, ARS).getBlockTickets().isEmpty(),
            "Ars partition survived the save/load roundtrip");
        check(helper(mixed, OTHER).getEntityTickets().get(OWNER).ticking().contains(CELL), "Foreign entity ticket changed");
        check(helper(mixed, OTHER).getBlockTickets().get(BRAZIER).nonTicking().contains(SECOND), "Foreign block ticket changed");
        check(mixed.getChunks().contains(CELL), "Vanilla administrative force-load changed");
        check(helper(otherDimension, ARS).getEntityTickets().containsKey(OWNER), "Another dimension changed");
        check(RitualChunkHold.retire(helper(mixed, ARS)) == 0, "Repeat retirement found owners");
    }

    private static void ritualHelpers() throws Exception {
        check(!RitualChunkHold.refusesAdd(false) && RitualChunkHold.refusesAdd(true), "Add flag decision differs");
        var ritual = new RitualChunkLoading();
        check(!RitualChunkHold.onServer(ritual.getWorld()) && !RitualChunkHold.finishOnServer(ritual)
            && !ritual.isDone(), "A ritual without a world was changed");

        // ServerLevel's class initialiser needs the vanilla registries (no world, no server is created).
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        var unsafeField = Class.forName("sun.misc.Unsafe").getDeclaredField("theUnsafe");
        check(unsafeField.trySetAccessible(), "Fixture cannot allocate detached level objects");
        var unsafe = (sun.misc.Unsafe) unsafeField.get(null);
        var server = (ServerLevel) unsafe.allocateInstance(ServerLevel.class);
        var tile = (RitualBrazierTile) unsafe.allocateInstance(RitualBrazierTile.class);
        var level = BlockEntity.class.getDeclaredField("level");
        check(level.trySetAccessible(), "Fixture cannot place the brazier");
        level.set(tile, server);
        ritual.tile = tile;
        check(ritual.getWorld() == server && RitualChunkHold.onServer(server), "Server ritual not recognised");

        // A ritual started before install (isStarted, not done) is running; the tick hook finishes it.
        ritual.getContext().isStarted = true;
        check(ritual.isRunning() && !ritual.isDone(), "Fixture ritual not running");
        check(RitualChunkHold.finishOnServer(ritual), "Server ritual was not finished");
        check(ritual.isDone() && !ritual.isRunning() && ritual.getContext().isDone,
            "Brazier would not see isDone and run native onEnd");
        ritual.tryTick(tile); // native tryTick returns before tick() once done
        check(ritual.isDone(), "Finished ritual changed state");

        var clientField = Level.class.getDeclaredField("isClientSide");
        check(clientField.trySetAccessible(), "Fixture cannot model a client level");
        var client = (ServerLevel) unsafe.allocateInstance(ServerLevel.class);
        clientField.setBoolean(client, true);
        check(!RitualChunkHold.onServer(client), "Client-side level treated as server");
    }

    private static Method staticHandler(String name, Class<?>... types) throws Exception {
        var handler = Class.forName(MIXIN).getDeclaredMethod(name, types);
        check(handler.trySetAccessible(), "Compiled handler cannot be invoked: " + name);
        return handler;
    }

    private static void invoke(Method method, Object... args) {
        try {
            method.invoke(null, args);
        } catch (ReflectiveOperationException failure) {
            throw new IllegalStateException(failure);
        }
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
