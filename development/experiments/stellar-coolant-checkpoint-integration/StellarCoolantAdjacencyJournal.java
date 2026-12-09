package dev.atmx.stellar.commissioning;

import dev.atmx.stellar.accounting.StellarBatchLedger.Identity;
import es.degrassi.mmreborn.common.block.prop.FluidHatchSize;
import es.degrassi.mmreborn.common.machine.IOType;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import mekanism.api.security.SecurityMode;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.neoforge.fluids.FluidStack;

/**
 * Durable, hash-authenticated cross-inventory recovery journal and saved-chunk NBT verifier
 * for interrupted partial coolant transfers into the surveyed Stellar Tiny Fluid Input Hatch.
 */
public final class StellarCoolantAdjacencyJournal {
    private static final String HEADER = "stellar-coolant-adjacency-v2";
    private static final String MMR_INPUT_ID = "modular_machinery_reborn:fluid_hatch_input";
    private static final String MMR_OUTPUT_ID = "modular_machinery_reborn:fluid_hatch_output";
    private static final String WATER_ID = "minecraft:water";
    private static final String CREATIVE_TANK_ID = "mekanism:creative_fluid_tank";
    private static final UUID ZERO_UUID = new UUID(0L, 0L);

    public enum Phase {
        IN_FLIGHT,
        CHECKPOINT,
        RELEASED,
        SUSPENDED
    }

    public record Scope(
        Identity site,
        String grantDigest,
        long cycle,
        long terminalRevision,
        UUID owner,
        UUID team,
        BlockPos hatchPos,
        BlockPos donorPos,
        Direction face,
        ResourceLocation donorType
    ) {
        public Scope {
            Objects.requireNonNull(site, "site");
            Objects.requireNonNull(grantDigest, "grantDigest");
            Objects.requireNonNull(owner, "owner");
            Objects.requireNonNull(team, "team");
            Objects.requireNonNull(hatchPos, "hatchPos");
            Objects.requireNonNull(donorPos, "donorPos");
            Objects.requireNonNull(face, "face");
            Objects.requireNonNull(donorType, "donorType");
            if (!hatchPos.relative(face).equals(donorPos)) {
                throw new IllegalArgumentException("Donor position is not directly adjacent to the coolant hatch");
            }
        }
    }

    public record State(
        Scope scope,
        UUID sessionId,
        Phase phase,
        int step,
        int beforeHatch,
        int afterHatch,
        int beforeDonor,
        int afterDonor,
        int priorDonorAfter,
        UUID priorWitness,
        UUID stepWitness,
        String reason
    ) {
        public State {
            Objects.requireNonNull(scope, "scope");
            Objects.requireNonNull(sessionId, "sessionId");
            Objects.requireNonNull(phase, "phase");
            Objects.requireNonNull(priorWitness, "priorWitness");
            Objects.requireNonNull(stepWitness, "stepWitness");
            Objects.requireNonNull(reason, "reason");
            if (step < 1 || beforeHatch < 0 || afterHatch < beforeHatch
                    || afterHatch > StellarCoolantHold.TARGET_MB
                    || beforeDonor < 0 || afterDonor < 0 || beforeDonor < afterDonor
                    || (afterHatch - beforeHatch) != (beforeDonor - afterDonor)
                    || priorDonorAfter < 0 || (ZERO_UUID.equals(priorWitness) && priorDonorAfter != 0)
                    || (phase == Phase.RELEASED && afterHatch != StellarCoolantHold.TARGET_MB)) {
                throw new IllegalArgumentException("Invalid conserved coolant journal amounts");
            }
        }

        public int committedHatch() {
            return switch (phase) {
                case CHECKPOINT, RELEASED -> afterHatch;
                case IN_FLIGHT, SUSPENDED -> beforeHatch;
            };
        }
    }

    public enum ReconcileOutcome {
        ADVANCED_TO_CHECKPOINT,
        ROLLED_BACK_UNSAVED_STEP,
        RETIRED_UNSAVED_FIRST_STEP,
        VERIFIED_CHECKPOINT,
        SUSPENDED
    }

    public record ReconcileResult(ReconcileOutcome outcome, State updated) {}

    private StellarCoolantAdjacencyJournal() {}

    public static Path path(Path grantPath) {
        return grantPath.resolveSibling(grantPath.getFileName().toString() + ".coolant-adjacency");
    }

    public static boolean present(Path journalPath) {
        return Files.exists(journalPath, LinkOption.NOFOLLOW_LINKS);
    }

    public static void write(Path journalPath, State state) throws IOException {
        if (Files.isSymbolicLink(journalPath)) {
            throw new IOException("Refusing symbolic-link coolant recovery journal");
        }
        Path parent = journalPath.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        byte[] payload = encode(state);
        Path staging = journalPath.resolveSibling(journalPath.getFileName().toString() + ".tmp-" + UUID.randomUUID());
        try {
            try (FileChannel channel = FileChannel.open(staging,
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
                ByteBuffer buffer = ByteBuffer.wrap(payload);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }
            try {
                Files.move(staging, journalPath, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException unsupported) {
                throw new IOException("Coolant recovery requires atomic journal replacement", unsupported);
            }
        } finally {
            Files.deleteIfExists(staging);
        }
        if (!read(journalPath).equals(state)) {
            throw new IOException("Persisted coolant adjacency journal readback differed");
        }
    }

    public static void deleteIfUnstarted(Path journalPath, State expected) throws IOException {
        if (!read(journalPath).equals(expected) || expected.phase() != Phase.IN_FLIGHT || expected.step() != 1
                || expected.beforeHatch() != 0) {
            throw new IOException("Only an unstarted step-1 in-flight journal can be retired cleanly");
        }
        Files.delete(journalPath);
    }

    public static State read(Path journalPath) throws IOException {
        if (!Files.isRegularFile(journalPath, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Coolant adjacency journal is missing");
        }
        long size = Files.size(journalPath);
        if (size <= 0 || size > 8_192) {
            throw new IOException("Unexpected coolant adjacency journal size");
        }
        String raw = Files.readString(journalPath, StandardCharsets.UTF_8);
        String[] lines = raw.split("\n", -1);
        if (lines.length < 3 || !lines[lines.length - 1].isEmpty() || !HEADER.equals(lines[0])) {
            throw new IOException("Malformed coolant adjacency journal header");
        }
        Map<String, String> fields = new LinkedHashMap<>();
        StringBuilder canonical = new StringBuilder(HEADER).append('\n');
        String recordedSha = null;
        for (int i = 1; i < lines.length - 1; i++) {
            String line = lines[i];
            int eq = line.indexOf('=');
            if (eq <= 0) {
                throw new IOException("Malformed coolant adjacency journal entry");
            }
            String key = line.substring(0, eq);
            String value = line.substring(eq + 1);
            if ("sha256".equals(key)) {
                if (i != lines.length - 2 || recordedSha != null) {
                    throw new IOException("Misplaced coolant adjacency journal digest");
                }
                recordedSha = value;
            } else {
                if (fields.putIfAbsent(key, value) != null) {
                    throw new IOException("Duplicate coolant adjacency journal field: " + key);
                }
                canonical.append(line).append('\n');
            }
        }
        if (recordedSha == null || !sha256Hex(canonical.toString()).equals(recordedSha)) {
            throw new IOException("Coolant adjacency journal integrity digest mismatch");
        }
        try {
            var site = new Identity(
                UUID.fromString(req(fields, "incarnation")),
                req(fields, "dimension"),
                Long.parseLong(req(fields, "controller")),
                req(fields, "formation")
            );
            var face = Direction.byName(req(fields, "face"));
            if (face == null) {
                throw new IOException("Invalid adjacency face in coolant journal");
            }
            var scope = new Scope(
                site,
                req(fields, "grant"),
                Long.parseLong(req(fields, "cycle")),
                Long.parseLong(req(fields, "terminalRevision")),
                UUID.fromString(req(fields, "owner")),
                UUID.fromString(req(fields, "team")),
                BlockPos.of(Long.parseLong(req(fields, "hatch"))),
                BlockPos.of(Long.parseLong(req(fields, "donor"))),
                face,
                ResourceLocation.parse(req(fields, "donorType"))
            );
            return new State(
                scope,
                UUID.fromString(req(fields, "session")),
                Phase.valueOf(req(fields, "phase")),
                Integer.parseInt(req(fields, "step")),
                Integer.parseInt(req(fields, "beforeHatch")),
                Integer.parseInt(req(fields, "afterHatch")),
                Integer.parseInt(req(fields, "beforeDonor")),
                Integer.parseInt(req(fields, "afterDonor")),
                Integer.parseInt(req(fields, "priorDonorAfter")),
                UUID.fromString(req(fields, "priorWitness")),
                UUID.fromString(req(fields, "stepWitness")),
                req(fields, "reason")
            );
        } catch (IllegalArgumentException badValue) {
            throw new IOException("Invalid typed value in coolant adjacency journal", badValue);
        }
    }

    public static State requireMatchingScope(Path journalPath, Scope current) throws IOException {
        State state = read(journalPath);
        if (!state.scope().equals(current)) {
            throw new IOException("The active coolant transfer journal is bound to a different owner, claim, donor, or face");
        }
        return state;
    }

    public static State beginStep(Scope scope, State previous, int beforeDonor, int delta, UUID nextWitness)
            throws IOException {
        if (delta <= 0) {
            throw new IOException("Coolant transfer delta must be positive");
        }
        final UUID sessionId;
        final int step;
        final int beforeHatch;
        final int priorDonorAfter;
        final UUID priorWitness;
        if (previous == null) {
            sessionId = UUID.randomUUID();
            step = 1;
            beforeHatch = 0;
            priorDonorAfter = 0;
            priorWitness = ZERO_UUID;
        } else {
            if (!previous.scope().equals(scope) || previous.phase() != Phase.CHECKPOINT) {
                throw new IOException("Cannot begin a new coolant step without a verified prior checkpoint");
            }
            if (previous.afterHatch() >= StellarCoolantHold.TARGET_MB) {
                throw new IOException("The full 50 mB coolant dose is already staged; release it instead");
            }
            sessionId = previous.sessionId();
            step = Math.addExact(previous.step(), 1);
            beforeHatch = previous.afterHatch();
            priorDonorAfter = previous.afterDonor();
            priorWitness = previous.stepWitness();
        }
        int afterHatch = Math.addExact(beforeHatch, delta);
        if (afterHatch > StellarCoolantHold.TARGET_MB || beforeDonor < delta) {
            throw new IOException("Coolant transfer step exceeds the 50 mB cap or available donor water");
        }
        return new State(scope, sessionId, Phase.IN_FLIGHT, step, beforeHatch, afterHatch,
            beforeDonor, beforeDonor - delta, priorDonorAfter, priorWitness, nextWitness, "ok");
    }

    public static State toCheckpoint(State inFlight) throws IOException {
        if (inFlight.phase() != Phase.IN_FLIGHT) {
            throw new IOException("Expected an in-flight coolant step");
        }
        return new State(inFlight.scope(), inFlight.sessionId(), Phase.CHECKPOINT, inFlight.step(),
            inFlight.beforeHatch(), inFlight.afterHatch(), inFlight.beforeDonor(), inFlight.afterDonor(),
            inFlight.priorDonorAfter(), inFlight.priorWitness(), inFlight.stepWitness(), "ok");
    }

    public static State authorizeRelease(State checkpoint) throws IOException {
        if (checkpoint.phase() != Phase.CHECKPOINT || checkpoint.afterHatch() != StellarCoolantHold.TARGET_MB) {
            throw new IOException("Release requires a saved 50 mB coolant checkpoint");
        }
        return new State(checkpoint.scope(), checkpoint.sessionId(), Phase.RELEASED, checkpoint.step(),
            checkpoint.beforeHatch(), checkpoint.afterHatch(), checkpoint.beforeDonor(), checkpoint.afterDonor(),
            checkpoint.priorDonorAfter(), checkpoint.priorWitness(), checkpoint.stepWitness(), "ok");
    }

    enum Handoff { RECORD_AUTHORIZATION, RETIRE_DONOR_WITNESS, CLEAR_HATCH_HOLD }

    static Handoff prepareHandoff(State state, CompoundTag savedHatch, CompoundTag savedDonor,
                                  BlockPos controller, CompoundTag historicalDebit,
                                  int hatchMb, CompoundTag liveHatchMarker,
                                  int donorMb, CompoundTag liveDonorMarker, HolderLookup.Provider registries)
            throws IOException {
        if ((state.phase() != Phase.CHECKPOINT && state.phase() != Phase.RELEASED)
                || state.afterHatch() != StellarCoolantHold.TARGET_MB || hatchMb != state.afterHatch()) {
            throw new IOException("Handoff requires a verified 50 mB coolant checkpoint");
        }
        Scope scope = state.scope();
        var hatchMarker = hatchMarker(scope, state.sessionId(), state.step(), hatchMb, state.stepWitness());
        if (!hatchMarker.equals(liveHatchMarker)
                || !verifySavedHatch(savedHatch, controller, scope.hatchPos(),
                    historicalDebit, hatchMarker, hatchMb, registries)) {
            throw new IOException("The exact held coolant dose could not be verified for handoff");
        }
        var donorMarker = donorMarker(scope, state.sessionId(), state.step(), state.afterDonor(), state.stepWitness());
        if (state.phase() == Phase.RELEASED && liveDonorMarker == null
                && verifySavedDonor(savedDonor, scope.donorPos(), scope.donorType(), scope.owner(), null, donorMb, registries)) {
            return Handoff.CLEAR_HATCH_HOLD;
        }
        if ((donorMarker.equals(liveDonorMarker) || state.phase() == Phase.RELEASED && liveDonorMarker == null)
                && verifySavedDonor(savedDonor, scope.donorPos(), scope.donorType(), scope.owner(), donorMarker, donorMb,
                    registries)) {
            return state.phase() == Phase.CHECKPOINT ? Handoff.RECORD_AUTHORIZATION : Handoff.RETIRE_DONOR_WITNESS;
        }
        throw new IOException("The exact saved donor witness could not be verified for handoff");
    }

    public static State suspend(State state, String reason) {
        String safeReason = (reason == null || reason.isBlank()) ? "unverified_state"
            : reason.replace('\n', ' ').replace('\r', ' ').replace('=', ':');
        return new State(state.scope(), state.sessionId(), Phase.SUSPENDED, state.step(),
            state.beforeHatch(), state.afterHatch(), state.beforeDonor(), state.afterDonor(),
            state.priorDonorAfter(), state.priorWitness(), state.stepWitness(), safeReason);
    }

    public static CompoundTag hatchMarker(Scope scope, UUID sessionId, int step, int waterMb, UUID witness) {
        var tag = new CompoundTag();
        tag.putUUID("session", sessionId);
        tag.putUUID("witness", witness);
        tag.putUUID("site", scope.site().incarnation());
        tag.putUUID("owner", scope.owner());
        tag.putLong("cycle", scope.cycle());
        tag.putLong("hatch", scope.hatchPos().asLong());
        tag.putLong("donor", scope.donorPos().asLong());
        tag.putString("face", scope.face().getName());
        tag.putInt("step", step);
        tag.putInt("mb", waterMb);
        return tag;
    }

    public static CompoundTag donorMarker(Scope scope, UUID sessionId, int step, int donorRemainingMb, UUID witness) {
        var tag = new CompoundTag();
        tag.putUUID("session", sessionId);
        tag.putUUID("witness", witness);
        tag.putUUID("site", scope.site().incarnation());
        tag.putUUID("owner", scope.owner());
        tag.putLong("cycle", scope.cycle());
        tag.putLong("hatch", scope.hatchPos().asLong());
        tag.putLong("donor", scope.donorPos().asLong());
        tag.putString("face", scope.face().getOpposite().getName());
        tag.putInt("step", step);
        tag.putInt("donorAfterMb", donorRemainingMb);
        return tag;
    }

    /** Verifies the saved Anvil chunk NBT for the controller's Tiny Fluid Input Hatch. */
    public static boolean verifySavedHatch(CompoundTag chunkTag, BlockPos controllerPos, BlockPos hatchPos,
                                           CompoundTag historicalDebitMarker, CompoundTag expectedStageMarker,
                                           int expectedWaterMb, HolderLookup.Provider registries) {
        if (!matchesChunkCoords(chunkTag, hatchPos) || expectedWaterMb < 0
                || expectedWaterMb > StellarCoolantHold.TARGET_MB) {
            return false;
        }
        CompoundTag tile = uniqueTileAt(chunkTag, hatchPos);
        if (tile == null || !MMR_INPUT_ID.equals(tile.getString("id"))
                || !IOType.INPUT.getSerializedName().equals(tile.getString("ioType"))
                || !FluidHatchSize.TINY.getSerializedName().equals(tile.getString("size"))
                || !tile.contains("controllerPos", Tag.TAG_LONG)
                || tile.getLong("controllerPos") != controllerPos.asLong()) {
            return false;
        }
        CompoundTag neoData = tile.getCompound("NeoForgeData");
        if (historicalDebitMarker != null
                && !neoData.getCompound("atmx_stellar_coolant_debit").equals(historicalDebitMarker)) {
            return false;
        }
        if (expectedStageMarker == null) {
            if (neoData.contains(StellarCoolantHold.HATCH_MARKER)) {
                return false;
            }
        } else if (!neoData.getCompound(StellarCoolantHold.HATCH_MARKER).equals(expectedStageMarker)) {
            return false;
        }
        return verifySavedMmrTank(tile.getCompound("tank"), StellarCoolantHold.TINY_CAPACITY, expectedWaterMb, registries);
    }

    /**
     * Verifies the saved Anvil chunk NBT for the adjacent donor inventory across supported native providers
     * (Mekanism owned private Fluid Tanks, standalone MMR Fluid Output Hatches).
     */
    public static boolean verifySavedDonor(CompoundTag chunkTag, BlockPos donorPos, ResourceLocation donorType,
                                           UUID owner, CompoundTag expectedDonorMarker, int expectedWaterMb,
                                           HolderLookup.Provider registries) {
        if (!matchesChunkCoords(chunkTag, donorPos) || expectedWaterMb < 0) {
            return false;
        }
        CompoundTag tile = uniqueTileAt(chunkTag, donorPos);
        if (tile == null || !donorType.toString().equals(tile.getString("id"))
                || CREATIVE_TANK_ID.equals(donorType.toString())) {
            return false;
        }
        CompoundTag neoData = tile.getCompound("NeoForgeData");
        if (expectedDonorMarker == null) {
            if (neoData.contains(StellarCoolantHold.DONOR_MARKER)) {
                return false;
            }
        } else if (!neoData.getCompound(StellarCoolantHold.DONOR_MARKER).equals(expectedDonorMarker)) {
            return false;
        }

        if (MMR_OUTPUT_ID.equals(donorType.toString())) {
            if (!IOType.OUTPUT.getSerializedName().equals(tile.getString("ioType"))
                    || tile.contains("controllerPos")
                    || neoData.contains(StellarSteamHold.MARKER)) {
                return false;
            }
            return verifySavedMmrTank(tile.getCompound("tank"), -1, expectedWaterMb, registries);
        }

        if ("mekanism".equals(donorType.getNamespace()) && donorType.getPath().endsWith("_fluid_tank")) {
            CompoundTag security = tile.getCompound("component_security");
            if (!security.hasUUID("owner") || !owner.equals(security.getUUID("owner"))
                    || !security.contains("security_mode", Tag.TAG_INT)
                    || security.getInt("security_mode") != SecurityMode.PRIVATE.ordinal()) {
                return false;
            }
            if (expectedWaterMb == 0) {
                if (!tile.contains("fluid_tanks")) {
                    return true;
                }
                if (!(tile.get("fluid_tanks") instanceof ListTag emptyList)) {
                    return false;
                }
                if (emptyList.isEmpty()) {
                    return true;
                }
                if (emptyList.size() != 1 || !(emptyList.getFirst() instanceof CompoundTag tankEntry)) {
                    return false;
                }
                return tankEntry.getByte("tank") == 0 && !tankEntry.contains("stored");
            }
            if (!(tile.get("fluid_tanks") instanceof ListTag tanks) || tanks.size() != 1
                    || !(tanks.getFirst() instanceof CompoundTag entry)
                    || !entry.contains("tank", Tag.TAG_BYTE) || entry.getByte("tank") != 0
                    || !entry.contains("stored", Tag.TAG_COMPOUND)) {
                return false;
            }
            FluidStack parsed = FluidStack.parseOptional(registries, entry.getCompound("stored"));
            return StellarCoolantHold.isPlainWater(parsed) && parsed.getAmount() == expectedWaterMb;
        }

        return false;
    }

    /**
     * Reconciles a persisted coolant adjacency journal against saved and live balances without moving fluid.
     * Suspends whenever saved and live states diverge or reflect a torn cross-chunk write.
     */
    public static ReconcileResult reconcileState(
        State state,
        CompoundTag savedHatchChunk,
        CompoundTag savedDonorChunk,
        BlockPos controllerPos,
        CompoundTag historicalDebitMarker,
        int liveHatchMb,
        CompoundTag liveHatchStageMarker,
        int liveDonorMb,
        CompoundTag liveDonorStageMarker,
        HolderLookup.Provider registries
    ) {
        Scope scope = state.scope();
        if (state.phase() == Phase.SUSPENDED) {
            return new ReconcileResult(ReconcileOutcome.SUSPENDED, state);
        }
        if (state.phase() == Phase.IN_FLIGHT) {
            CompoundTag postHatchMark = hatchMarker(scope, state.sessionId(), state.step(),
                state.afterHatch(), state.stepWitness());
            CompoundTag postDonorMark = donorMarker(scope, state.sessionId(), state.step(),
                state.afterDonor(), state.stepWitness());
            boolean postSaved = verifySavedHatch(savedHatchChunk, controllerPos, scope.hatchPos(),
                    historicalDebitMarker, postHatchMark, state.afterHatch(), registries)
                && verifySavedDonor(savedDonorChunk, scope.donorPos(), scope.donorType(), scope.owner(),
                    postDonorMark, state.afterDonor(), registries);
            boolean postLive = liveHatchMb == state.afterHatch() && postHatchMark.equals(liveHatchStageMarker)
                && liveDonorMb == state.afterDonor() && postDonorMark.equals(liveDonorStageMarker);
            if (postSaved && postLive) {
                State committed = new State(scope, state.sessionId(), Phase.CHECKPOINT, state.step(),
                    state.beforeHatch(), state.afterHatch(), state.beforeDonor(), state.afterDonor(),
                    state.priorDonorAfter(), state.priorWitness(), state.stepWitness(), "ok");
                return new ReconcileResult(ReconcileOutcome.ADVANCED_TO_CHECKPOINT, committed);
            }

            CompoundTag preHatchMark = state.step() == 1 ? null
                : hatchMarker(scope, state.sessionId(), state.step() - 1, state.beforeHatch(), state.priorWitness());
            boolean preHatchSaved = verifySavedHatch(savedHatchChunk, controllerPos, scope.hatchPos(),
                historicalDebitMarker, preHatchMark, state.beforeHatch(), registries);
            boolean preHatchLive = liveHatchMb == state.beforeHatch()
                && (preHatchMark == null ? liveHatchStageMarker == null : preHatchMark.equals(liveHatchStageMarker));
            CompoundTag preDonorMark = state.step() == 1 ? null
                : donorMarker(scope, state.sessionId(), state.step() - 1, state.priorDonorAfter(), state.priorWitness());
            boolean preDonorSaved = verifySavedDonor(savedDonorChunk, scope.donorPos(), scope.donorType(),
                scope.owner(), preDonorMark, state.beforeDonor(), registries);
            boolean preDonorLive = liveDonorMb == state.beforeDonor() && Objects.equals(preDonorMark, liveDonorStageMarker);

            if (preHatchSaved && preHatchLive && preDonorSaved && preDonorLive) {
                if (state.step() == 1) {
                    return new ReconcileResult(ReconcileOutcome.RETIRED_UNSAVED_FIRST_STEP, state);
                }
                int priorDonorAfter = state.priorDonorAfter();
                State restored = new State(scope, state.sessionId(), Phase.CHECKPOINT, state.step() - 1,
                    state.beforeHatch(), state.beforeHatch(), priorDonorAfter, priorDonorAfter,
                    0, ZERO_UUID, state.priorWitness(), "ok");
                return new ReconcileResult(ReconcileOutcome.ROLLED_BACK_UNSAVED_STEP, restored);
            }
            return new ReconcileResult(ReconcileOutcome.SUSPENDED,
                suspend(state, "torn_or_unverified_in_flight_balances"));
        }

        if (state.phase() == Phase.CHECKPOINT) {
            CompoundTag expectedHatchMark = hatchMarker(scope, state.sessionId(), state.step(),
                state.afterHatch(), state.stepWitness());
            boolean hatchOk = liveHatchMb == state.afterHatch()
                && expectedHatchMark.equals(liveHatchStageMarker)
                && verifySavedHatch(savedHatchChunk, controllerPos, scope.hatchPos(),
                    historicalDebitMarker, expectedHatchMark, state.afterHatch(), registries);
            // Between committed partial steps, donor may still hold afterDonor OR a saved plain-water refill,
            // provided liveDonor == savedDonor and the donor tile still carries this step's donor marker.
            CompoundTag expectedDonorMark = donorMarker(scope, state.sessionId(), state.step(),
                state.afterDonor(), state.stepWitness());
            boolean donorOk = liveDonorMb >= 0
                && expectedDonorMark.equals(liveDonorStageMarker)
                && verifySavedDonor(savedDonorChunk, scope.donorPos(), scope.donorType(),
                    scope.owner(), expectedDonorMark, liveDonorMb, registries);
            if (hatchOk && donorOk) {
                return new ReconcileResult(ReconcileOutcome.VERIFIED_CHECKPOINT, state);
            }
            return new ReconcileResult(ReconcileOutcome.SUSPENDED,
                suspend(state, "checkpoint_balance_or_marker_mismatch"));
        }

        throw new IllegalArgumentException("Use terminal handoff for a released coolant journal");
    }

    private static boolean verifySavedMmrTank(CompoundTag tankTag, int expectedCapacity, int expectedWaterMb,
                                              HolderLookup.Provider registries) {
        if (tankTag == null || !tankTag.contains("slots", Tag.TAG_LIST)) {
            return false;
        }
        ListTag slots = tankTag.getList("slots", Tag.TAG_COMPOUND);
        if (slots.size() != 1) {
            return false;
        }
        CompoundTag only = slots.getCompound(0);
        if (!only.contains("slot", Tag.TAG_INT) || only.getInt("slot") != 0 || !only.contains("capacity", Tag.TAG_INT)) {
            return false;
        }
        int capacity = only.getInt("capacity");
        if ((expectedCapacity > 0 && capacity != expectedCapacity) || capacity < expectedWaterMb) {
            return false;
        }
        if (expectedWaterMb == 0) {
            if (only.contains("fluid")) {
                return false;
            }
        } else {
            if (!only.contains("fluid", Tag.TAG_COMPOUND)) {
                return false;
            }
            CompoundTag fluid = only.getCompound("fluid");
            if (!WATER_ID.equals(fluid.getString("id"))
                    || !fluid.contains("count", Tag.TAG_INT) || fluid.getInt("count") != expectedWaterMb) {
                return false;
            }
            if (fluid.contains("components", Tag.TAG_COMPOUND) && !fluid.getCompound("components").isEmpty()) {
                return false;
            }
        }
        if (registries != null) {
            var rebuilt = FluidHatchSize.TINY.buildTank(null, true, true);
            rebuilt.readNBT(tankTag, registries);
            FluidStack stack = rebuilt.getFluidInTank(0);
            if (expectedWaterMb == 0) {
                return stack.isEmpty();
            }
            return StellarCoolantHold.isPlainWater(stack) && stack.getAmount() == expectedWaterMb;
        }
        return true;
    }

    private static boolean matchesChunkCoords(CompoundTag chunkTag, BlockPos pos) {
        return chunkTag != null
            && chunkTag.contains("xPos", Tag.TAG_INT) && chunkTag.contains("zPos", Tag.TAG_INT)
            && chunkTag.getInt("xPos") == ChunkPos.getX(ChunkPos.asLong(pos))
            && chunkTag.getInt("zPos") == ChunkPos.getZ(ChunkPos.asLong(pos));
    }

    private static CompoundTag uniqueTileAt(CompoundTag chunkTag, BlockPos pos) {
        CompoundTag match = null;
        for (Tag entry : chunkTag.getList("block_entities", Tag.TAG_COMPOUND)) {
            if (!(entry instanceof CompoundTag tile)
                    || !tile.contains("x", Tag.TAG_INT)
                    || !tile.contains("y", Tag.TAG_INT)
                    || !tile.contains("z", Tag.TAG_INT)
                    || tile.getInt("x") != pos.getX()
                    || tile.getInt("y") != pos.getY()
                    || tile.getInt("z") != pos.getZ()) {
                continue;
            }
            if (match != null) {
                return null;
            }
            match = tile;
        }
        return match;
    }

    private static String req(Map<String, String> fields, String key) throws IOException {
        String value = fields.get(key);
        if (value == null) {
            throw new IOException("Missing coolant adjacency journal field: " + key);
        }
        return value;
    }

    private static byte[] encode(State state) {
        Scope s = state.scope();
        StringBuilder body = new StringBuilder(HEADER).append('\n')
            .append("incarnation=").append(s.site().incarnation()).append('\n')
            .append("dimension=").append(s.site().dimension()).append('\n')
            .append("controller=").append(s.site().controllerPosition()).append('\n')
            .append("formation=").append(s.site().formationSha256()).append('\n')
            .append("grant=").append(s.grantDigest()).append('\n')
            .append("cycle=").append(s.cycle()).append('\n')
            .append("terminalRevision=").append(s.terminalRevision()).append('\n')
            .append("owner=").append(s.owner()).append('\n')
            .append("team=").append(s.team()).append('\n')
            .append("hatch=").append(s.hatchPos().asLong()).append('\n')
            .append("donor=").append(s.donorPos().asLong()).append('\n')
            .append("face=").append(s.face().getName()).append('\n')
            .append("donorType=").append(s.donorType()).append('\n')
            .append("session=").append(state.sessionId()).append('\n')
            .append("phase=").append(state.phase().name()).append('\n')
            .append("step=").append(state.step()).append('\n')
            .append("beforeHatch=").append(state.beforeHatch()).append('\n')
            .append("afterHatch=").append(state.afterHatch()).append('\n')
            .append("beforeDonor=").append(state.beforeDonor()).append('\n')
            .append("afterDonor=").append(state.afterDonor()).append('\n')
            .append("priorDonorAfter=").append(state.priorDonorAfter()).append('\n')
            .append("priorWitness=").append(state.priorWitness()).append('\n')
            .append("stepWitness=").append(state.stepWitness()).append('\n')
            .append("reason=").append(state.reason()).append('\n');
        String digest = sha256Hex(body.toString());
        body.append("sha256=").append(digest).append('\n');
        return body.toString().getBytes(StandardCharsets.UTF_8);
    }

    private static String sha256Hex(String input) {
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(md.digest(input.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException impossible) {
            throw new AssertionError("Java must support SHA-256", impossible);
        }
    }
}
