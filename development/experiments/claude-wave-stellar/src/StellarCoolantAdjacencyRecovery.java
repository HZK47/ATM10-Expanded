package dev.atmx.stellar.commissioning;

import com.mojang.brigadier.context.CommandContext;
import com.mojang.logging.LogUtils;
import dev.atmx.colonyrequest.settlement.SavedChunkReader;
import dev.atmx.stellar.accounting.StellarBatchLedger;
import dev.atmx.stellar.accounting.StellarBatchLedger.Balances;
import dev.atmx.stellar.accounting.StellarBatchLedger.Port;
import dev.atmx.stellar.accounting.StellarBatchLedger.Snapshot;
import dev.atmx.stellar.commissioning.StellarBatchTwoExportPair.Coordinates;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.Handoff;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.Phase;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.Scope;
import dev.atmx.stellar.commissioning.StellarCoolantAdjacencyJournal.State;
import dev.atmx.stellar.commissioning.StellarCyclePaymentRecords.Kind;
import dev.atmx.stellarsectors.StellarChunkWorkerAccess;
import dev.atmx.stellarsectors.StellarFormationEpochAccess;
import dev.atmx.stellarsectors.StellarLoadedCoolantSite;
import dev.atmx.stellarsectors.StellarObservedWorldWrites;
import dev.atmx.stellarsectors.StellarWriteFence;
import es.degrassi.mmreborn.common.block.prop.FluidHatchSize;
import es.degrassi.mmreborn.common.entity.FluidInputHatchEntity;
import es.degrassi.mmreborn.common.entity.FluidOutputHatchEntity;
import es.degrassi.mmreborn.common.entity.base.FluidTankEntity;
import es.degrassi.mmreborn.common.machine.IOType;
import es.degrassi.mmreborn.common.machine.component.FluidComponent;
import es.degrassi.mmreborn.common.registration.EntityRegistration;
import java.io.IOException;
import java.nio.file.Path;
import java.util.IdentityHashMap;
import java.util.LinkedHashSet;
import java.util.Locale;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import mekanism.api.security.SecurityMode;
import mekanism.common.tier.FluidTankTier;
import mekanism.common.tile.TileEntityFluidTank;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.coordinates.BlockPosArgument;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.storage.ChunkSerializer;
import net.minecraft.world.level.chunk.storage.IOWorker;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.SubscribeEvent;
import net.neoforged.fml.common.EventBusSubscriber;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.level.ChunkEvent;
import net.neoforged.neoforge.event.server.ServerStoppingEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import org.slf4j.Logger;

/**
 * Resumable, claim-checked adjacent coolant transfer and cold-restart recovery
 * between an adjacent loaded fluid inventory and the loaded Stellar controller's coolant hatch.
 */
@EventBusSubscriber(modid = "atmxstellarsectors", value = Dist.DEDICATED_SERVER)
public final class StellarCoolantAdjacencyRecovery {
    private static final Logger LOGGER = LogUtils.getLogger();
    private static final Balances EMPTY = new Balances(0, 0, 0, 0, 0);
    private static final long TIMEOUT_NANOS = 15_000_000_000L;
    private static final Map<MinecraftServer, Pending> PENDING = new IdentityHashMap<>();

    private enum Action { TRANSFER, RECONCILE, RELEASE, STATUS }
    private enum Stage { PRE_TRANSFER, POST_TRANSFER, RECONCILE_READ, AUTHORIZE_RELEASE, CLEAR_DONOR_WITNESS }

    private record SavedPair(Optional<CompoundTag> hatchChunk, Optional<CompoundTag> donorChunk) {}

    private record Context(
        ServerPlayer owner,
        ServerLevel level,
        Coordinates coordinates,
        StellarLoadedCoolantSite.View siteView,
        StellarFormationEpochAccess formation,
        Object epoch,
        StellarCommissioningProfile profile,
        StellarCycleGrant grant,
        StellarFuelIntent originalCoolant,
        CompoundTag historicalDebitMarker,
        FluidInputHatchEntity hatch,
        IFluidHandler hatchCap,
        BlockEntity donorTile,
        IFluidHandler donorCap,
        Scope scope,
        Path journalPath,
        SavedChunkReader reader,
        IOWorker worker,
        StellarObservedWorldWrites writes
    ) {}

    private static final class Pending {
        final ServerLevel level;
        final UUID ownerId;
        final Coordinates coordinates;
        final BlockPos hatchPos;
        final BlockPos donorPos;
        final LevelChunk controllerChunk;
        final StellarFormationEpochAccess formation;
        final Object epoch;
        final LevelChunk hatchChunk;
        final LevelChunk donorChunk;
        final FluidInputHatchEntity hatch;
        final BlockEntity donorTile;
        final Scope scope;
        final Path journalPath;
        final Stage stage;
        final State baseline;
        final int plannedBeforeDonor;
        final int plannedDelta;
        final StellarWriteFence.Observation fence;
        final CompletableFuture<SavedPair> future;
        final long startedNanos;
        volatile boolean unloaded;

        Pending(Context ctx, Stage stage, State baseline, int plannedBeforeDonor, int plannedDelta,
                StellarWriteFence.Observation fence, CompletableFuture<SavedPair> future) {
            this.level = ctx.level();
            this.ownerId = ctx.owner().getUUID();
            this.coordinates = ctx.coordinates();
            this.hatchPos = ctx.scope().hatchPos();
            this.donorPos = ctx.scope().donorPos();
            this.controllerChunk = ctx.siteView().controllerChunk();
            this.formation = ctx.formation();
            this.epoch = ctx.epoch();
            this.hatchChunk = ctx.siteView().hatchChunk();
            this.donorChunk = ctx.siteView().donorChunk();
            this.hatch = ctx.hatch();
            this.donorTile = ctx.donorTile();
            this.scope = ctx.scope();
            this.journalPath = ctx.journalPath();
            this.stage = stage;
            this.baseline = baseline;
            this.plannedBeforeDonor = plannedBeforeDonor;
            this.plannedDelta = plannedDelta;
            this.fence = fence;
            this.future = future;
            this.startedNanos = System.nanoTime();
        }

        boolean watchesChunk(LevelChunk chunk) {
            return chunk == controllerChunk || chunk == hatchChunk || chunk == donorChunk;
        }
    }

    private StellarCoolantAdjacencyRecovery() {}

    @SubscribeEvent
    public static void register(RegisterCommandsEvent event) {
        var root = Commands.literal("atmxstellar-coolant-adjacent")
            .requires(source -> source.getEntity() instanceof ServerPlayer);
        for (Action action : Action.values()) {
            var donor = Commands.argument("donor_inventory", BlockPosArgument.blockPos())
                .executes(ctx -> dispatch(ctx, action));
            var hatch = Commands.argument("coolant_hatch", BlockPosArgument.blockPos()).then(donor);
            var prevReceiver = Commands.argument("terminal_receiver", BlockPosArgument.blockPos()).then(hatch);
            var prevOutlet = Commands.argument("terminal_outlet", BlockPosArgument.blockPos()).then(prevReceiver);
            var firstReceiver = Commands.argument("first_receiver", BlockPosArgument.blockPos()).then(prevOutlet);
            var firstOutlet = Commands.argument("first_outlet", BlockPosArgument.blockPos()).then(firstReceiver);
            var controller = Commands.argument("controller", BlockPosArgument.blockPos()).then(firstOutlet);
            root.then(Commands.literal(action.name().toLowerCase(Locale.ROOT)).then(controller));
        }
        event.getDispatcher().register(root);
    }

    private static int dispatch(CommandContext<CommandSourceStack> commandCtx, Action action) {
        var source = commandCtx.getSource();
        if (!(source.getEntity() instanceof ServerPlayer owner) || source.source != owner
                || source.getLevel() != owner.serverLevel()) {
            return fail(source, "Use the direct authenticated Survival owner at the loaded Stellar site.");
        }
        var server = source.getServer();
        if (PENDING.containsKey(server)) {
            return fail(source, "A Stellar adjacent coolant readback is already pending.");
        }
        var coordinates = new Coordinates(
            BlockPosArgument.getBlockPos(commandCtx, "controller"),
            BlockPosArgument.getBlockPos(commandCtx, "first_outlet"),
            BlockPosArgument.getBlockPos(commandCtx, "first_receiver"),
            BlockPosArgument.getBlockPos(commandCtx, "terminal_outlet"),
            BlockPosArgument.getBlockPos(commandCtx, "terminal_receiver")
        );
        BlockPos hatchPos = BlockPosArgument.getBlockPos(commandCtx, "coolant_hatch");
        BlockPos donorPos = BlockPosArgument.getBlockPos(commandCtx, "donor_inventory");
        try {
            Context ctx = resolve(owner, coordinates, hatchPos, donorPos);
            State existing = StellarCoolantAdjacencyJournal.present(ctx.journalPath())
                ? StellarCoolantAdjacencyJournal.requireMatchingScope(ctx.journalPath(), ctx.scope())
                : null;
            return switch (action) {
                case STATUS -> reportStatus(source, ctx, existing);
                case TRANSFER -> startTransfer(source, ctx, existing);
                case RECONCILE -> startReconcile(source, ctx, existing);
                case RELEASE -> startRelease(source, ctx, existing);
            };
        } catch (IOException | RuntimeException problem) {
            LOGGER.debug("Stellar adjacent coolant operation suspended", problem);
            return fail(source, problem instanceof IOException
                ? problem.getMessage()
                : "Adjacent coolant transfer suspended. Verify loaded adjacency, ownership, and saved balances.");
        }
    }

    private static int reportStatus(CommandSourceStack source, Context ctx, State existing) throws IOException {
        int hatchMb = StellarCoolantHold.readPlainWaterOrEmpty(ctx.hatch().getTank(), "coolant input hatch");
        int donorMb = StellarCoolantHold.readPlainWaterOrEmpty(ctx.donorCap(), "adjacent donor inventory");
        if (existing == null) {
            return tell(source, "No adjacent coolant recovery journal for cycle " + ctx.scope().cycle()
                + ". Live hatch=" + hatchMb + " mB, donor=" + donorMb + " mB.");
        }
        String phase = existing.phase() == Phase.RELEASED && StellarCoolantHold.marked(ctx.hatch())
            ? "RELEASE_AUTHORIZED" : existing.phase().name();
        return tell(source, "Cycle " + ctx.scope().cycle() + " coolant stage phase=" + phase
            + " step=" + existing.step() + " committed=" + existing.committedHatch() + "/50 mB"
            + " liveHatch=" + hatchMb + " mB liveDonor=" + donorMb + " mB.");
    }

    private static int startTransfer(CommandSourceStack source, Context ctx, State existing) throws IOException {
        if (existing != null) {
            switch (existing.phase()) {
                case SUSPENDED -> throw new IOException("Coolant transfer is suspended (" + existing.reason()
                    + "). Restore verified balances before continuing.");
                case IN_FLIGHT -> throw new IOException(
                    "An interrupted coolant transfer step is pending reconciliation. Run reconcile first.");
                case RELEASED -> throw new IOException("This cycle's 50 mB adjacent coolant dose was already released.");
                case CHECKPOINT -> {
                    if (existing.afterHatch() >= StellarCoolantHold.TARGET_MB) {
                        throw new IOException("All 50 mB are already checkpointed. Run release to hand off the hatch.");
                    }
                    CompoundTag expectedHatch = StellarCoolantAdjacencyJournal.hatchMarker(
                        ctx.scope(), existing.sessionId(), existing.step(), existing.afterHatch(), existing.stepWitness());
                    CompoundTag expectedDonor = StellarCoolantAdjacencyJournal.donorMarker(
                        ctx.scope(), existing.sessionId(), existing.step(), existing.afterDonor(), existing.stepWitness());
                    if (!expectedHatch.equals(stageMarker(ctx.hatch(), StellarCoolantHold.HATCH_MARKER))
                            || !expectedDonor.equals(stageMarker(ctx.donorTile(), StellarCoolantHold.DONOR_MARKER))) {
                        suspendExisting(ctx.journalPath(), existing, "live_checkpoint_marker_mismatch");
                        throw new IOException("Live coolant checkpoint markers changed; suspending transfer");
                    }
                    StellarCoolantHold.link(ctx.hatch());
                }
            }
        } else if (stageMarker(ctx.hatch(), StellarCoolantHold.HATCH_MARKER) != null
                || stageMarker(ctx.donorTile(), StellarCoolantHold.DONOR_MARKER) != null) {
            throw new IOException("Unexpected residual coolant staging marker without a matching journal; suspending");
        }

        int committed = existing == null ? 0 : existing.afterHatch();
        int beforeDonor = StellarCoolantHold.readPlainWaterOrEmpty(ctx.donorCap(), "adjacent donor inventory");
        int delta = StellarCoolantHold.quoteStep(ctx.donorCap(), ctx.hatch().getTank(), ctx.hatchCap(), committed);
        queueWriteAndRead(ctx, Stage.PRE_TRANSFER, existing, beforeDonor, delta);
        return tell(source, "Verifying saved pre-transfer balances for " + delta + " mB plain-water step ("
            + committed + " -> " + (committed + delta) + " mB).");
    }

    private static int startReconcile(CommandSourceStack source, Context ctx, State existing) throws IOException {
        if (existing == null) {
            throw new IOException("No adjacent coolant transfer journal exists for this cycle.");
        }
        if (existing.phase() == Phase.SUSPENDED) {
            throw new IOException("Coolant transfer remains suspended (" + existing.reason() + ").");
        }
        if (existing.phase() == Phase.RELEASED) {
            return startHandoff(source, ctx, existing);
        }
        queueObservedReadOnly(ctx, Stage.RECONCILE_READ, existing);
        return tell(source, "Reading saved coolant hatch and adjacent donor chunks for reconciliation. No fluid is moved.");
    }

    private static int startRelease(CommandSourceStack source, Context ctx, State existing) throws IOException {
        if (existing != null && existing.phase() == Phase.RELEASED) {
            return startHandoff(source, ctx, existing);
        }
        if (existing == null || existing.phase() != Phase.CHECKPOINT
                || existing.afterHatch() != StellarCoolantHold.TARGET_MB) {
            throw new IOException("Release requires a verified 50 mB coolant checkpoint for this cycle.");
        }
        queueObservedReadOnly(ctx, Stage.AUTHORIZE_RELEASE, existing);
        return tell(source, "Verifying both saved coolant witnesses before authorizing release.");
    }

    private static int startHandoff(CommandSourceStack source, Context ctx, State released) throws IOException {
        if (!ctx.hatch().getPersistentData().contains(StellarCoolantHold.HATCH_MARKER)
                && !ctx.donorTile().getPersistentData().contains(StellarCoolantHold.DONOR_MARKER)) {
            return tell(source, "The adjacent coolant dose was already released for this cycle.");
        }
        queueObservedReadOnly(ctx, Stage.AUTHORIZE_RELEASE, released);
        return tell(source, "Checking saved witnesses for the authorized coolant handoff.");
    }

    @SubscribeEvent
    public static void tick(ServerTickEvent.Post event) {
        var server = event.getServer();
        var pending = PENDING.get(server);
        if (pending == null) {
            return;
        }
        var owner = server.getPlayerList().getPlayer(pending.ownerId);
        if (owner == null || owner.serverLevel() != pending.level) {
            closePending(server, pending);
            return;
        }
        if (pending.unloaded) {
            closePending(server, pending);
            owner.sendSystemMessage(Component.literal(
                "Adjacent coolant transfer suspended because a watched chunk unloaded. Reload and reconcile."));
            return;
        }
        if (System.nanoTime() - pending.startedNanos >= TIMEOUT_NANOS) {
            closePending(server, pending);
            owner.sendSystemMessage(Component.literal(
                "Saved coolant readback timed out. Operation suspended; run reconcile while chunks are loaded."));
            return;
        }
        if (!pending.future.isDone()) {
            return;
        }
        PENDING.remove(server, pending);
        try {
            SavedPair saved = pending.future.join();
            if (saved.hatchChunk().isEmpty() || saved.donorChunk().isEmpty()) {
                throw new IOException("Concurrent chunk write or missing saved region invalidated coolant readback");
            }
            Context ctx = resolve(owner, pending.coordinates, pending.hatchPos, pending.donorPos);
            if (ctx.formation() != pending.formation || ctx.epoch() != pending.epoch
                    || ctx.siteView().controllerChunk() != pending.controllerChunk
                    || ctx.siteView().hatchChunk() != pending.hatchChunk
                    || ctx.siteView().donorChunk() != pending.donorChunk
                    || ctx.hatch() != pending.hatch || ctx.donorTile() != pending.donorTile
                    || !ctx.scope().equals(pending.scope)) {
                throw new IOException("Live loaded tiles or chunks changed during coolant readback");
            }
            pending.formation.atmx$whileStellarFormationEpoch(pending.epoch, () -> pending.fence.whileUnchanged(true, () -> {
                CompoundTag hatch = saved.hatchChunk().orElseThrow();
                CompoundTag donor = saved.donorChunk().orElseThrow();
                switch (pending.stage) {
                    case PRE_TRANSFER -> completePreTransfer(ctx, pending, hatch, donor);
                    case POST_TRANSFER -> completePostTransfer(ctx, pending, hatch, donor);
                    case RECONCILE_READ -> completeReconcile(ctx, pending, hatch, donor);
                    case AUTHORIZE_RELEASE, CLEAR_DONOR_WITNESS -> completeHandoff(ctx, pending, hatch, donor);
                }
                return null;
            }));
        } catch (IOException | RuntimeException failure) {
            LOGGER.warn("Stellar adjacent coolant step held at durable boundary", failure);
            owner.sendSystemMessage(Component.literal(
                "Adjacent coolant transfer suspended: " + failure.getMessage()));
        } finally {
            pending.fence.close();
        }
    }

    private static void completePreTransfer(Context ctx, Pending pending,
                                            CompoundTag savedHatch, CompoundTag savedDonor) throws IOException {
        State prior = pending.baseline;
        if (prior == null) {
            if (StellarCoolantAdjacencyJournal.present(ctx.journalPath())) {
                throw new IOException("Unexpected concurrent coolant journal creation");
            }
        } else if (!StellarCoolantAdjacencyJournal.read(ctx.journalPath()).equals(prior)) {
            throw new IOException("Coolant journal changed during pre-transfer readback");
        }
        int committed = prior == null ? 0 : prior.afterHatch();
        CompoundTag priorHatchMark = prior == null ? null : StellarCoolantAdjacencyJournal.hatchMarker(
            ctx.scope(), prior.sessionId(), prior.step(), prior.afterHatch(), prior.stepWitness());
        CompoundTag priorDonorMark = prior == null ? null : StellarCoolantAdjacencyJournal.donorMarker(
            ctx.scope(), prior.sessionId(), prior.step(), prior.afterDonor(), prior.stepWitness());

        var registries = ctx.level().registryAccess();
        if (!StellarCoolantAdjacencyJournal.verifySavedHatch(savedHatch, ctx.coordinates().controller(),
                ctx.scope().hatchPos(), ctx.historicalDebitMarker(), priorHatchMark, committed, registries)
                || !StellarCoolantAdjacencyJournal.verifySavedDonor(savedDonor, ctx.scope().donorPos(),
                ctx.scope().donorType(), ctx.scope().owner(), priorDonorMark, pending.plannedBeforeDonor, registries)) {
            if (prior != null) {
                suspendExisting(ctx.journalPath(), prior, "pre_transfer_saved_balance_mismatch");
            }
            throw new IOException("Saved pre-transfer balances could not be verified");
        }

        if (StellarCoolantHold.readPlainWaterOrEmpty(ctx.donorCap(), "adjacent donor inventory")
                != pending.plannedBeforeDonor) {
            throw new IOException("The live coolant donor balance changed during readback");
        }
        int recheckedDelta = StellarCoolantHold.quoteStep(
            ctx.donorCap(), ctx.hatch().getTank(), ctx.hatchCap(), committed);
        int delta = Math.min(pending.plannedDelta, recheckedDelta);
        if (delta != pending.plannedDelta) {
            throw new IOException("Available plain-water step changed during readback");
        }

        UUID stepWitness = UUID.randomUUID();
        State inFlight = StellarCoolantAdjacencyJournal.beginStep(
            ctx.scope(), prior, pending.plannedBeforeDonor, delta, stepWitness);
        StellarCoolantAdjacencyJournal.write(ctx.journalPath(), inFlight);

        ctx.hatch().getPersistentData().put(StellarCoolantHold.HATCH_MARKER,
            StellarCoolantAdjacencyJournal.hatchMarker(ctx.scope(), inFlight.sessionId(),
                inFlight.step(), inFlight.afterHatch(), stepWitness));
        StellarCoolantHold.link(ctx.hatch());
        ctx.hatch().setChanged();
        try {
            StellarCoolantHold.executeStep(ctx.donorCap(), ctx.hatch().getTank(), ctx.hatchCap(),
                inFlight.beforeHatch(), inFlight.beforeDonor(), delta);
        } catch (StellarCoolantHold.StepRefused refused) {
            // Both balances are exactly pre-step. Put back the verified prior marker in the same tick, so the
            // saved image matches the journal's pre-step frame and reconcile rolls the unsaved step back
            // instead of suspending a sealed hatch that never moved water.
            StellarCoolantHold.restorePriorStage(ctx.hatch().getPersistentData(), ctx.hatch().getTank(), priorHatchMark);
            ctx.hatch().setChanged();
            throw new IOException(refused.getMessage() + ". No water moved; run reconcile to roll back the step.", refused);
        }
        ctx.donorTile().getPersistentData().put(StellarCoolantHold.DONOR_MARKER,
            StellarCoolantAdjacencyJournal.donorMarker(ctx.scope(), inFlight.sessionId(),
                inFlight.step(), inFlight.afterDonor(), stepWitness));
        ctx.hatch().setChanged();
        ctx.donorTile().setChanged();

        queueWriteAndRead(ctx, Stage.POST_TRANSFER, inFlight, inFlight.afterDonor(), delta);
    }

    private static void completePostTransfer(Context ctx, Pending pending,
                                             CompoundTag savedHatch, CompoundTag savedDonor) throws IOException {
        State inFlight = StellarCoolantAdjacencyJournal.requireMatchingScope(ctx.journalPath(), ctx.scope());
        if (!inFlight.equals(pending.baseline) || inFlight.phase() != Phase.IN_FLIGHT) {
            throw new IOException("In-flight coolant journal changed before post-transfer verification");
        }
        CompoundTag expectedHatch = StellarCoolantAdjacencyJournal.hatchMarker(
            ctx.scope(), inFlight.sessionId(), inFlight.step(), inFlight.afterHatch(), inFlight.stepWitness());
        CompoundTag expectedDonor = StellarCoolantAdjacencyJournal.donorMarker(
            ctx.scope(), inFlight.sessionId(), inFlight.step(), inFlight.afterDonor(), inFlight.stepWitness());
        var registries = ctx.level().registryAccess();
        int liveHatch = StellarCoolantHold.readPlainWaterOrEmpty(ctx.hatch().getTank(), "coolant input hatch");
        int liveDonor = StellarCoolantHold.readPlainWaterOrEmpty(ctx.donorCap(), "adjacent donor inventory");
        if (liveHatch != inFlight.afterHatch() || liveDonor != inFlight.afterDonor()
                || !expectedHatch.equals(stageMarker(ctx.hatch(), StellarCoolantHold.HATCH_MARKER))
                || !expectedDonor.equals(stageMarker(ctx.donorTile(), StellarCoolantHold.DONOR_MARKER))
                || !StellarCoolantAdjacencyJournal.verifySavedHatch(savedHatch, ctx.coordinates().controller(),
                    ctx.scope().hatchPos(), ctx.historicalDebitMarker(), expectedHatch, inFlight.afterHatch(), registries)
                || !StellarCoolantAdjacencyJournal.verifySavedDonor(savedDonor, ctx.scope().donorPos(),
                    ctx.scope().donorType(), ctx.scope().owner(), expectedDonor, inFlight.afterDonor(), registries)) {
            suspendExisting(ctx.journalPath(), inFlight, "post_transfer_saved_balance_mismatch");
            throw new IOException("Post-transfer saved balances did not verify; coolant stage suspended");
        }
        State checkpoint = StellarCoolantAdjacencyJournal.toCheckpoint(inFlight);
        StellarCoolantAdjacencyJournal.write(ctx.journalPath(), checkpoint);
        ctx.owner().sendSystemMessage(Component.literal("Saved coolant checkpoint step " + checkpoint.step()
            + ": " + checkpoint.afterHatch() + "/50 mB plain water verified (donor remaining "
            + checkpoint.afterDonor() + " mB)."));
    }

    private static void completeReconcile(Context ctx, Pending pending,
                                          CompoundTag savedHatch, CompoundTag savedDonor) throws IOException {
        State current = StellarCoolantAdjacencyJournal.requireMatchingScope(ctx.journalPath(), ctx.scope());
        if (!current.equals(pending.baseline)) {
            throw new IOException("Coolant journal changed while reconciliation readback was pending");
        }
        int liveHatch = StellarCoolantHold.readPlainWaterOrEmpty(ctx.hatch().getTank(), "coolant input hatch");
        int liveDonor = StellarCoolantHold.readPlainWaterOrEmpty(ctx.donorCap(), "adjacent donor inventory");
        var outcome = StellarCoolantAdjacencyJournal.reconcileState(
            current, savedHatch, savedDonor, ctx.coordinates().controller(), ctx.historicalDebitMarker(),
            liveHatch, stageMarker(ctx.hatch(), StellarCoolantHold.HATCH_MARKER),
            liveDonor, stageMarker(ctx.donorTile(), StellarCoolantHold.DONOR_MARKER),
            ctx.level().registryAccess()
        );
        switch (outcome.outcome()) {
            case RETIRED_UNSAVED_FIRST_STEP -> {
                StellarCoolantAdjacencyJournal.deleteIfUnstarted(ctx.journalPath(), current);
                StellarCoolantHold.unlink(ctx.hatch());
                ctx.owner().sendSystemMessage(Component.literal(
                    "Reconciled unstarted step 1 at 0/50 mB. Ready for a fresh transfer."));
            }
            case ADVANCED_TO_CHECKPOINT, ROLLED_BACK_UNSAVED_STEP, VERIFIED_CHECKPOINT -> {
                StellarCoolantAdjacencyJournal.write(ctx.journalPath(), outcome.updated());
                StellarCoolantHold.link(ctx.hatch());
                ctx.owner().sendSystemMessage(Component.literal("Reconciled coolant checkpoint at "
                    + outcome.updated().afterHatch() + "/50 mB (step " + outcome.updated().step() + ")."));
            }
            case SUSPENDED -> {
                StellarCoolantAdjacencyJournal.write(ctx.journalPath(), outcome.updated());
                StellarCoolantHold.link(ctx.hatch());
                throw new IOException("Saved balances could not be verified (" + outcome.updated().reason() + ")");
            }
        }
    }

    private static void completeHandoff(Context ctx, Pending pending,
                                        CompoundTag savedHatch, CompoundTag savedDonor) throws IOException {
        State current = StellarCoolantAdjacencyJournal.requireMatchingScope(ctx.journalPath(), ctx.scope());
        if (!current.equals(pending.baseline)) {
            throw new IOException("The coolant journal changed during handoff");
        }
        Handoff decision = StellarCoolantAdjacencyJournal.prepareHandoff(
            current, savedHatch, savedDonor, ctx.coordinates().controller(), ctx.historicalDebitMarker(),
            StellarCoolantHold.readPlainWaterOrEmpty(ctx.hatch().getTank(), "coolant input hatch"),
            stageMarker(ctx.hatch(), StellarCoolantHold.HATCH_MARKER),
            StellarCoolantHold.readPlainWaterOrEmpty(ctx.donorCap(), "adjacent donor inventory"),
            stageMarker(ctx.donorTile(), StellarCoolantHold.DONOR_MARKER), ctx.level().registryAccess());
        if (decision == Handoff.CLEAR_HATCH_HOLD) {
            ctx.hatch().getPersistentData().remove(StellarCoolantHold.HATCH_MARKER);
            StellarCoolantHold.unlink(ctx.hatch());
            ctx.hatch().setChanged();
            ctx.owner().sendSystemMessage(Component.literal(
                "Released the verified 50 mB coolant dose for cycle " + ctx.scope().cycle() + "."));
            return;
        }
        if (pending.stage == Stage.CLEAR_DONOR_WITNESS) {
            throw new IOException("The saved donor witness cleanup did not verify. Reconcile the authorized handoff.");
        }
        if (decision == Handoff.RECORD_AUTHORIZATION) {
            current = StellarCoolantAdjacencyJournal.authorizeRelease(current);
            StellarCoolantAdjacencyJournal.write(ctx.journalPath(), current);
        }
        // Until donor cleanup is durable, the saved and live 50 mB hatch stays sealed.
        ctx.donorTile().getPersistentData().remove(StellarCoolantHold.DONOR_MARKER);
        ctx.donorTile().setChanged();
        queueWriteAndRead(ctx, Stage.CLEAR_DONOR_WITNESS, current, 0, 0);
    }

    private static void queueWriteAndRead(Context ctx, Stage stage, State baseline,
                                          int plannedBeforeDonor, int plannedDelta) throws IOException {
        var hatchChunk = ctx.siteView().hatchChunk();
        var donorChunk = ctx.siteView().donorChunk();
        var storage = ctx.level().getChunkSource().chunkMap;
        CompoundTag hatchSnapshot = ChunkSerializer.write(ctx.level(), hatchChunk);
        CompoundTag donorSnapshot = donorChunk == hatchChunk ? null : ChunkSerializer.write(ctx.level(), donorChunk);
        CompletableFuture<Void> writes = storage.write(hatchChunk.getPos(), hatchSnapshot);
        if (donorSnapshot != null) {
            writes = CompletableFuture.allOf(writes, storage.write(donorChunk.getPos(), donorSnapshot));
        }
        queueObserved(ctx, stage, baseline, plannedBeforeDonor, plannedDelta, writes);
    }

    private static void queueObservedReadOnly(Context ctx, Stage stage, State baseline) {
        queueObserved(ctx, stage, baseline, 0, 0, CompletableFuture.completedFuture(null));
    }

    private static void queueObserved(Context ctx, Stage stage, State baseline, int donorMb, int delta,
                                      CompletableFuture<Void> explicitWrites) {
        var hatch = ctx.siteView().hatchChunk();
        var donor = ctx.siteView().donorChunk();
        var fence = ctx.writes().atmx$observeWrites(watchedChunks(ctx.siteView().controllerChunk(), hatch, donor));
        try {
            var future = explicitWrites.thenCompose(ignored -> fence.priorWrites())
                .thenCompose(ignored -> ctx.worker().synchronize(true))
                .thenCompose(ignored -> readBothSaved(ctx.reader(), hatch.getPos(), donor.getPos()));
            PENDING.put(ctx.level().getServer(), new Pending(ctx, stage, baseline, donorMb, delta, fence, future));
        } catch (RuntimeException failure) {
            fence.close();
            throw failure;
        }
    }

    private static CompletableFuture<SavedPair> readBothSaved(SavedChunkReader reader, ChunkPos hatchPos, ChunkPos donorPos) {
        CompletableFuture<Optional<CompoundTag>> hatchRead = reader.atmx$readSavedChunk(hatchPos);
        if (hatchPos.equals(donorPos)) {
            return hatchRead.thenApply(tag -> new SavedPair(tag, tag));
        }
        return hatchRead.thenCombine(reader.atmx$readSavedChunk(donorPos),
            SavedPair::new);
    }

    private static Set<Long> watchedChunks(LevelChunk controller, LevelChunk hatchChunk, LevelChunk donorChunk) {
        var set = new LinkedHashSet<Long>();
        set.add(controller.getPos().toLong());
        set.add(hatchChunk.getPos().toLong());
        set.add(donorChunk.getPos().toLong());
        return Set.copyOf(set);
    }

    @SubscribeEvent
    public static void unload(ChunkEvent.Unload event) {
        if (!(event.getLevel() instanceof ServerLevel level) || !(event.getChunk() instanceof LevelChunk chunk)) {
            return;
        }
        Pending pending = PENDING.get(level.getServer());
        if (pending != null && pending.level == level && pending.watchesChunk(chunk)) {
            pending.unloaded = true;
        }
    }

    @SubscribeEvent
    public static void stopping(ServerStoppingEvent event) {
        Pending pending = PENDING.remove(event.getServer());
        if (pending != null && pending.fence != null) {
            pending.fence.close();
        }
    }

    private static void closePending(MinecraftServer server, Pending pending) {
        PENDING.remove(server, pending);
        if (pending.fence != null) {
            pending.fence.close();
        }
    }

    private static Context resolve(ServerPlayer owner, Coordinates coordinates,
                                   BlockPos hatchPos, BlockPos donorPos) throws IOException {
        Direction face = adjacencyFace(hatchPos, donorPos);
        var siteView = StellarLoadedCoolantSite.resolve(owner, coordinates.controller(), hatchPos, donorPos);
        if (!((Object) siteView.controller() instanceof StellarFormationEpochAccess formation)) {
            throw new IOException("The native Stellar formation guard is unavailable");
        }
        var epoch = formation.atmx$stellarFormationEpoch();
        if (epoch == null) {
            throw new IOException("The native Stellar formation epoch is unavailable");
        }
        var level = owner.serverLevel();
        var server = level.getServer();
        var profile = StellarCommissioningProfile.load();
        profile.requireBlueprint(server);
        StellarFacilityPermit.require(server, siteView.identity(), owner.getUUID(), profile);

        var limits = profile.limits();
        if (limits.capacity().coolant() != StellarCoolantHold.TARGET_MB
                || limits.perCall().coolant() != StellarCoolantHold.TARGET_MB) {
            throw new IOException("The commissioning profile's 50 mB coolant budget changed");
        }

        if (!(siteView.hatchChunk().getBlockEntities().get(hatchPos) instanceof FluidInputHatchEntity hatch)
                || hatch.getClass() != FluidInputHatchEntity.class
                || hatch.getType() != EntityRegistration.FLUID_INPUT_HATCH.get()
                || hatch.isRemoved() || hatch.getLevel() != level
                || hatch.getMode() != IOType.INPUT || hatch.getHatchSize() != FluidHatchSize.TINY
                || !coordinates.controller().equals(hatch.getControllerPos())
                || hatch.getConfig().isEnabled() || !hatch.getCapabilityInventory().isEmpty()
                || hatch.getTank().getTanks() != 1
                || hatch.getTank().getTankCapacity(0) != StellarCoolantHold.TINY_CAPACITY
                || !hatch.getTank().isFluidValid(0, new FluidStack(Fluids.WATER, 1))) {
            throw new IOException("Use the controller's bound Tiny MMR Fluid Input Hatch with auto-IO off, empty items, and plain-water filter compatibility");
        }
        var component = siteView.controller().getFoundComponentsMap().get(hatchPos);
        if (component == null || !(component.orElse(null) instanceof FluidComponent fluidComp)
                || fluidComp.getIOType() != IOType.INPUT || fluidComp.getContainerProvider() != hatch.getTank()) {
            throw new IOException("The loaded Stellar controller does not currently bind this coolant input handler");
        }

        StellarFuelIntent originalCoolant = StellarFuelIntent.read(
            StellarFuelIntent.path(server, siteView.identity(), Port.COOLANT));
        StellarFuelIntent originalFuel = StellarFuelIntent.read(
            StellarFuelIntent.path(server, siteView.identity(), Port.FUSION_FUEL));
        var hatchType = BuiltInRegistries.BLOCK_ENTITY_TYPE.getKey(hatch.getType());
        if (originalCoolant.port() != Port.COOLANT
                || !originalCoolant.site().equals(siteView.identity())
                || !originalCoolant.owner().equals(owner.getUUID())
                || !originalCoolant.hatch().equals(hatchPos)
                || !originalCoolant.tileType().equals(hatchType)
                || originalFuel.hatch().equals(hatchPos)) {
            throw new IOException("Coolant staging must target the site's original surveyed coolant input hatch");
        }
        CompoundTag historicalMarker = StellarNativeFuelIntake.marker(originalCoolant);
        if (!hatch.getPersistentData().getCompound("atmx_stellar_coolant_debit").equals(historicalMarker)) {
            throw new IOException("The original coolant hatch historical debit witness is missing");
        }

        IFluidHandler hatchCap = level.getCapability(Capabilities.FluidHandler.BLOCK, hatchPos, face);
        if (hatchCap != hatch.getTank()) {
            throw new IOException("The coolant hatch does not expose its native fluid capability on the touching face");
        }

        BlockEntity donorTile = siteView.donorChunk().getBlockEntities().get(donorPos);
        if (donorTile == null || donorTile.isRemoved() || donorTile.getLevel() != level) {
            throw new IOException("The adjacent loaded donor fluid inventory is absent");
        }
        ResourceLocation donorType = BuiltInRegistries.BLOCK_ENTITY_TYPE.getKey(donorTile.getType());
        if (donorType == null) {
            throw new IOException("Unregistered adjacent donor block entity");
        }
        verifyDonorOwnershipAndSafety(owner, donorTile, donorType);

        IFluidHandler donorCap = level.getCapability(Capabilities.FluidHandler.BLOCK, donorPos, face.getOpposite());
        if (donorCap == null || donorCap == hatchCap || donorCap.getTanks() != 1) {
            throw new IOException("The adjacent donor does not expose a single-tank native fluid capability on the touching face");
        }
        StellarCoolantHold.readPlainWaterOrEmpty(donorCap, "adjacent donor inventory");
        StellarCoolantHold.readPlainWaterOrEmpty(hatch.getTank(), "coolant input hatch");

        final StellarSettledCycle closed;
        try (var ledger = StellarBatchLedger.openExisting(siteView.ledgerPath(), siteView.identity(), limits)) {
            Snapshot current = ledger.snapshot();
            Snapshot prior = ledger.requirePreviousFrame();
            closed = unpaidCoolantFrontier(current, prior, profile);
        }
        var outletType = BuiltInRegistries.BLOCK_ENTITY_TYPE.getKey(EntityRegistration.ENERGY_OUTPUT_HATCH.get());
        if (outletType == null) {
            throw new IOException("Canonical native export outlet type is unavailable");
        }
        var terminal = StellarCycleAdmission.readLatestPublication(
            owner, siteView.identity(), profile.digest(), outletType, coordinates, closed);
        var grant = StellarCycleGrant.require(
            owner, siteView.identity(), profile.digest(), closed, terminal, coordinates);

        var coolantPayment = StellarCyclePaymentRecords.of(grant, Kind.COOLANT, originalCoolant);
        if (StellarCycleGrant.present(coolantPayment.intent()) || StellarCycleGrant.present(coolantPayment.settled())
                || hatch.getPersistentData().contains(coolantPayment.nativeMarker())) {
            throw new IOException("This admitted cycle has already initiated or settled its coolant ledger debit");
        }

        var storage = level.getChunkSource().chunkMap;
        if (!(storage.chunkScanner() instanceof SavedChunkReader reader)
                || !(storage instanceof StellarChunkWorkerAccess access)
                || !(access.atmx$stellarWorker() instanceof StellarObservedWorldWrites writes)) {
            throw new IOException("Saved region readback or chunk write fence is unavailable");
        }

        Scope scope = new Scope(siteView.identity(), grant.digest(), closed.next(), closed.terminalRevision(),
            owner.getUUID(), siteView.team(), hatchPos.immutable(), donorPos.immutable(), face, donorType);
        return new Context(owner, level, coordinates, siteView, formation, epoch, profile, grant, originalCoolant, historicalMarker,
            hatch, hatchCap, donorTile, donorCap, scope, StellarCoolantAdjacencyJournal.path(grant.path()),
            reader, access.atmx$stellarWorker(), writes);
    }

    private static StellarSettledCycle unpaidCoolantFrontier(Snapshot current, Snapshot prior,
                                                             StellarCommissioningProfile profile) throws IOException {
        if (current.active() != null || prior.active() != null
                || current.issuedBatches() != current.lastCompletedBatch()) {
            throw new IOException("Coolant staging requires an idle admitted Stellar ledger with no active production batch");
        }
        if (current.balance().equals(EMPTY)) {
            return StellarSettledCycle.fromFrames(current, prior, profile);
        }
        if (current.balance().equals(Kind.FUEL.after()) && prior.balance().equals(Kind.FUEL.before())
                && prior.issuedBatches() == current.issuedBatches()
                && prior.lastCompletedBatch() == current.lastCompletedBatch()) {
            return StellarSettledCycle.fromClosedFrame(prior, profile);
        }
        throw new IOException("The Stellar ledger is not at an unpaid coolant frontier for an admitted cycle");
    }

    private static void verifyDonorOwnershipAndSafety(ServerPlayer owner, BlockEntity donorTile,
                                                      ResourceLocation donorType) throws IOException {
        if (donorTile instanceof TileEntityFluidTank tank && donorTile.getClass() == TileEntityFluidTank.class
                && "mekanism".equals(donorType.getNamespace())) {
            if (tank.tier == FluidTankTier.CREATIVE || tank.getActive()) {
                throw new IOException("Use a finite Mekanism Fluid Tank with auto-eject disabled");
            }
            var security = tank.getSecurity();
            if (security == null || !owner.getUUID().equals(security.getOwnerUUID())
                    || security.getMode() != SecurityMode.PRIVATE) {
                throw new IOException("Set the adjacent Mekanism Fluid Tank to Private under the Stellar owner");
            }
            for (var slot : tank.getInventorySlots(null)) {
                if (!slot.isEmpty()) {
                    throw new IOException("Empty the adjacent Mekanism Fluid Tank's item slots");
                }
            }
            return;
        }
        if (donorTile instanceof FluidOutputHatchEntity hatch
                && donorTile.getClass() == FluidOutputHatchEntity.class
                && donorTile.getType() == EntityRegistration.FLUID_OUTPUT_HATCH.get()
                && hatch.getMode() == IOType.OUTPUT && hatch.getControllerPos() == null
                && !StellarSteamHold.marked(hatch) && !hatch.getConfig().isEnabled()
                && hatch.getCapabilityInventory().isEmpty()) {
            return;
        }
        throw new IOException("Use a private finite Mekanism Fluid Tank or an unbound MMR Fluid Output Hatch with auto-IO off");
    }

    private static Direction adjacencyFace(BlockPos hatchPos, BlockPos donorPos) throws IOException {
        for (Direction side : Direction.values()) {
            if (hatchPos.relative(side).equals(donorPos)) {
                return side;
            }
        }
        throw new IOException("The coolant donor inventory must share a direct block face with the surveyed coolant input hatch");
    }

    private static CompoundTag stageMarker(BlockEntity tile, String key) throws IOException {
        CompoundTag data = tile.getPersistentData();
        if (!data.contains(key)) {
            return null;
        }
        if (!data.contains(key, Tag.TAG_COMPOUND)) {
            throw new IOException("An unexpected coolant transfer marker type was found");
        }
        return data.getCompound(key).copy();
    }

    private static void suspendExisting(Path journalPath, State existing, String reason) throws IOException {
        StellarCoolantAdjacencyJournal.write(journalPath, StellarCoolantAdjacencyJournal.suspend(existing, reason));
    }

    private static int tell(CommandSourceStack source, String text) {
        source.sendSuccess(() -> Component.literal(text), false);
        return 1;
    }

    private static int fail(CommandSourceStack source, String text) {
        source.sendFailure(Component.literal(text));
        return 0;
    }
}
