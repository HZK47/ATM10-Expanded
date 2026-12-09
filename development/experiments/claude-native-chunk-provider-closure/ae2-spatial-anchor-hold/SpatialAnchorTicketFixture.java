package dev.atmx.ae2anchorhold;

import appeng.server.services.ChunkLoadingService;
import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ForcedChunksSavedData;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import net.neoforged.neoforge.common.world.chunk.LoadingValidationCallback;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Detached check with the real AE2 service, NeoForge saved-ticket data and the compiled mixin handlers. */
public final class SpatialAnchorTicketFixture {
    private static final ResourceLocation AE2 = ResourceLocation.parse("ae2:default");
    private static final ResourceLocation OTHER = ResourceLocation.parse("mekanism:chunk_loader");
    private static final BlockPos ANCHOR = new BlockPos(-17, 72, 48);
    private static final BlockPos SECOND_ANCHOR = new BlockPos(32, 64, 48);
    private static final UUID OWNER = UUID.fromString("737a0b48-a703-47e9-9a7c-5adfa78c7253");
    private static final long CELL = ChunkPos.asLong(-2, 3);
    private static final long SECOND = ChunkPos.asLong(2, 3);

    public static void main(String[] args) throws Exception {
        var service = ChunkLoadingService.getInstance();
        var field = ChunkLoadingService.class.getDeclaredField("controller");
        check(field.trySetAccessible(), "Native AE2 controller cannot be inspected");
        var controller = (TicketController) field.get(service);
        check(controller.id().equals(AE2) && controller.callback() == service, "Wrong native AE2 controller");

        var mixinClass = Class.forName("dev.atmx.ae2anchorhold.mixin.SpatialAnchorTicketMixin");
        var constructor = mixinClass.getDeclaredConstructor();
        check(constructor.trySetAccessible(), "Compiled mixin cannot be instantiated");
        var mixin = constructor.newInstance();
        var refuse = mixinClass.getDeclaredMethod("atmx$refuseAnchorTicket", ServerLevel.class, BlockPos.class,
            ChunkPos.class, CallbackInfoReturnable.class);
        var retire = mixinClass.getDeclaredMethod("atmx$retireSavedAnchorTickets", ServerLevel.class,
            TicketHelper.class, CallbackInfo.class);
        check(refuse.trySetAccessible() && retire.trySetAccessible(), "Compiled handlers cannot be invoked");

        // 1. The compiled add handler answers false and cancels before the native body runs.
        var add = new CallbackInfoReturnable<Boolean>("forceChunk", true);
        refuse.invoke(mixin, null, ANCHOR, new ChunkPos(CELL), add);
        check(add.isCancelled() && Boolean.FALSE.equals(add.getReturnValue()), "Compiled add hold did not return false");

        // 2. Without the hold the native validator consults the level for each saved anchor (keeps present ones).
        var probe = new ForcedChunksSavedData();
        add(probe.getBlockForcedChunks(), AE2, ANCHOR, CELL, true);
        try {
            service.validateTickets(null, helper(probe, AE2));
            throw new AssertionError("Native AE2 validator no longer inspects saved anchors");
        } catch (NullPointerException expected) {
            check(!probe.getBlockForcedChunks().isEmpty(), "Native validator changed data before inspecting the level");
        }

        // The mixed-in validateTickets: compiled HEAD handler runs, then the native body is skipped if cancelled.
        LoadingValidationCallback held = (level, tickets) -> {
            var info = new CallbackInfo("validateTickets", true);
            invoke(retire, mixin, level, tickets, info);
            check(info.isCancelled(), "Compiled validator hold did not cancel the native body");
        };
        register(Map.of(AE2, new TicketController(AE2, held), OTHER, new TicketController(OTHER)));

        // 3. Real NeoForge startup with a null level: any surviving ticket would dereference the absent level.
        var pure = new ForcedChunksSavedData();
        add(pure.getBlockForcedChunks(), AE2, ANCHOR, CELL, true);
        add(pure.getBlockForcedChunks(), AE2, ANCHOR, SECOND, true);
        add(pure.getBlockForcedChunks(), AE2, SECOND_ANCHOR, SECOND, false);
        add(pure.getEntityForcedChunks(), AE2, OWNER, CELL, true);
        pure = roundTrip(pure);
        check(!pure.getBlockForcedChunks().isEmpty() && !pure.isDirty(), "Expected clean native saves");
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getBlockForcedChunks().isEmpty() && pure.getEntityForcedChunks().isEmpty() && pure.isDirty(),
            "Startup validation retained an ae2:default ticket");
        pure = roundTrip(pure);
        ForcedChunkManager.reinstatePersistentChunks(null, pure);
        check(pure.getBlockForcedChunks().isEmpty() && pure.getEntityForcedChunks().isEmpty() && !pure.isDirty(),
            "Retired tickets replayed after another save");

        // 4. Owner isolation: foreign controller, vanilla /forceload and another dimension are untouched.
        var mixed = new ForcedChunksSavedData();
        mixed.getChunks().add(CELL);
        add(mixed.getBlockForcedChunks(), AE2, ANCHOR, CELL, true);
        add(mixed.getBlockForcedChunks(), AE2, SECOND_ANCHOR, SECOND, true);
        add(mixed.getBlockForcedChunks(), OTHER, ANCHOR, CELL, false);
        add(mixed.getEntityForcedChunks(), OTHER, OWNER, SECOND, true);
        var otherDimension = roundTrip(mixed);
        mixed = roundTrip(mixed);
        check(SpatialAnchorTicketRetirement.retire(helper(mixed, AE2)) == 2, "Helper retired an unexpected owner count");
        mixed = roundTrip(mixed);
        check(helper(mixed, AE2).getBlockTickets().isEmpty() && helper(mixed, AE2).getEntityTickets().isEmpty(),
            "ae2:default partition kept an owner after save and load");
        check(helper(mixed, OTHER).getBlockTickets().get(ANCHOR).nonTicking().contains(CELL)
            && helper(mixed, OTHER).getEntityTickets().get(OWNER).ticking().contains(SECOND),
            "Foreign controller tickets changed");
        check(mixed.getChunks().contains(CELL), "Vanilla administrative force-load changed");
        check(helper(otherDimension, AE2).getBlockTickets().containsKey(SECOND_ANCHOR), "Another dimension changed");
        System.out.println("PASS compiled AE2 anchor add refusal, ae2:default retirement before reattach, repeat restart and owner isolation");
    }

    private static void invoke(Method handler, Object mixin, Object... arguments) {
        try {
            handler.invoke(mixin, arguments);
        } catch (InvocationTargetException failure) {
            throw new AssertionError("Compiled handler failed", failure.getCause());
        } catch (ReflectiveOperationException failure) {
            throw new AssertionError(failure);
        }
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
