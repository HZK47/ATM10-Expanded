package atm10expanded.activity;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

import mekanism.api.Action;
import mekanism.api.AutomationType;
import mekanism.api.energy.IEnergyContainer;
import mekanism.common.tile.machine.TileEntityDimensionalStabilizer;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.AbortableIterationConsumer.Continuation;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.animal.Cow;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.Portal;
import net.minecraft.world.level.entity.EntityTickList;
import net.minecraft.world.level.entity.EntityTypeTest;
import net.minecraft.world.phys.AABB;

/** Buys a bounded set of calls to the existing native entity tick callback. */
public final class ScopedEntityTicks {
    static final long ENTITY_FE = 50_000;
    private static final int MAX_ENTITIES_PER_CELL = 8;
    private static final int MAX_EXAMINED_PER_CELL = 96;
    private static final int CELL_SCAN_MARGIN = 3;
    private static final Map<ServerLevel, State> STATES = new IdentityHashMap<>();

    enum Coverage { UNAVAILABLE, NATIVE, SUPPORTED }
    public enum Result { ADMITTED, NATURAL, NOT_READY, FOREIGN_CLAIM, OWNER_INACTIVE, NO_COMPATIBLE_ENTITIES,
        WORKLOAD_LIMIT, PRESSURE, GLOBAL_LIMIT, POWER, PAYMENT_ERROR }

    public record Payment(TileEntityDimensionalStabilizer stabilizer, ChunkPos cell, boolean residencyCovered,
                          boolean enforceOwnedMode) {
        public Payment {
            Objects.requireNonNull(stabilizer);
            Objects.requireNonNull(cell);
        }

        // Trusted test and integration entry point. The recorded owner and claims still apply.
        public Payment(TileEntityDimensionalStabilizer stabilizer, ChunkPos cell) {
            this(stabilizer, cell, false, false);
        }

        long fee() {
            return residencyCovered ? ENTITY_FE - PoweredResidency.DATA_FE : ENTITY_FE;
        }
    }

    public record Receipt(int tick, Result result, int entities, long chargedJoules) {}

    private record IdentifiedPayment(Payment payment, UUID owner, UUID team) {}
    private record EntitySnapshot(Entity entity, int nativeTickCount) {}
    private record Targets(Result result, List<EntitySnapshot> entities) {
        Targets(Result result) {
            this(result, List.of());
        }
    }
    private record ObservedPayment(IdentifiedPayment payer, Targets targets) {}
    private record Pending(int tick, List<IdentifiedPayment> payments) {}
    public record Capture(int tick, List<ObservedPayment> observed) {}

    private static final class State {
        Pending next;
        Receipt receipt;
        Map<String, Long> charged = Map.of();
    }

    private ScopedEntityTicks() {}

    public static void requestNextTick(ServerLevel level, List<Payment> payments) {
        requireThread(level);
        if (payments.isEmpty() || payments.size() > 9
                || payments.stream().map(Payment::cell).distinct().count() != payments.size()) {
            throw new IllegalArgumentException("Select up to nine distinct entity cells");
        }
        int tick = level.getServer().getTickCount() + 1;
        var state = STATES.computeIfAbsent(level, ignored -> new State());
        if (state.next != null && state.next.tick() == tick) {
            throw new IllegalStateException("Combine the dimension's entity requests before admission");
        }
        state.next = new Pending(tick, payments.stream()
                .map(payment -> new IdentifiedPayment(payment, LiveResidencyPolicy.ownerId(payment.stabilizer()),
                        LiveResidencyPolicy.ownerTeam(payment.stabilizer()).map(team -> team.getTeamId()).orElse(null)))
                .toList());
    }

    public static Receipt lastReceipt(ServerLevel level) {
        requireThread(level);
        var state = STATES.get(level);
        return state == null ? null : state.receipt;
    }

    // Record candidate identities and tick counts before vanilla's regular entity pass.
    public static Capture capture(ServerLevel level, boolean dormant) {
        var state = STATES.get(level);
        if (state == null || state.next == null) return null;
        int tick = level.getServer().getTickCount();
        var pending = state.next;
        if (pending.tick() != tick) {
            if (tick - pending.tick() > 0) state.next = null;
            return null;
        }
        requireThread(level);
        state.next = null;
        if (!level.tickRateManager().runsNormally() || !DimensionWakeGate.canStartScopedWork(level)) {
            deny(state, tick, Result.PRESSURE);
            return null;
        }
        var observed = new ArrayList<ObservedPayment>();
        for (var planned : pending.payments()) {
            var cell = planned.payment().cell();
            var targets = !dormant && level.isPositionEntityTicking(cell.getWorldPosition())
                    ? new Targets(Result.NATURAL) : targets(level, cell);
            observed.add(new ObservedPayment(planned, targets));
        }
        return new Capture(tick, List.copyOf(observed));
    }

    public static List<Entity> settle(ServerLevel level, EntityTickList nativeList, Capture capture, boolean dormant) {
        if (capture == null || capture.tick() != level.getServer().getTickCount()) return List.of();
        var state = STATES.get(level);
        var eligible = new ArrayList<Entity>();
        var energy = new IdentityHashMap<TileEntityDimensionalStabilizer, IEnergyContainer>();
        var quotes = new IdentityHashMap<TileEntityDimensionalStabilizer, Long>();
        var debited = new IdentityHashMap<TileEntityDimensionalStabilizer, Long>();
        var cells = new HashSet<Long>();
        Result refusal = Result.NATURAL;
        long billed = 0;
        for (var observed : capture.observed()) {
            var authority = validate(level, observed.payer(), observed.targets());
            if (authority != Result.ADMITTED) {
                if (refusal == Result.NATURAL) refusal = authority;
                continue;
            }
            var payment = observed.payer().payment();
            var cell = payment.cell();
            var ready = observed.targets().entities().stream().filter(candidate ->
                    candidate.entity().tickCount == candidate.nativeTickCount()
                    && (dormant || !nativeList.contains(candidate.entity()))
                    && compatible(level, cell, candidate.entity())).map(EntitySnapshot::entity).toList();
            if (ready.isEmpty()) continue;
            cells.add(cell.toLong());
            if (!DimensionWakeGate.scopedWorkFits(level, Set.of(), cells)) {
                cells.remove(cell.toLong());
                if (refusal == Result.NATURAL) refusal = Result.GLOBAL_LIMIT;
                break;
            }
            var tile = payment.stabilizer();
            var buffer = tile.getEnergyContainer();
            long fee = StabilizerPayments.joulesFor(payment.fee());
            long cumulative = Math.addExact(quotes.getOrDefault(tile, 0L), fee);
            if (buffer.extract(cumulative, Action.SIMULATE, AutomationType.INTERNAL) != cumulative) {
                cells.remove(cell.toLong());
                if (refusal == Result.NATURAL) refusal = Result.POWER;
                continue;
            }
            energy.put(tile, buffer);
            quotes.put(tile, cumulative);
            eligible.addAll(ready);
            billed = Math.addExact(billed, fee);
        }
        if (cells.isEmpty()) return deny(state, capture.tick(), refusal);
        try {
            StabilizerPayments.debit(energy, quotes, debited);
            DimensionWakeGate.commitScopedWork(level, Set.of(), cells);
            var charged = new HashMap<String, Long>();
            debited.forEach((tile, amount) -> charged.put(payerKey(level, tile), amount));
            state.charged = Map.copyOf(charged);
            state.receipt = new Receipt(capture.tick(), Result.ADMITTED, eligible.size(), billed);
            return eligible;
        } catch (StabilizerPayments.InsufficientEnergy ignored) {
            return deny(state, capture.tick(), Result.POWER);
        } catch (RuntimeException error) {
            StabilizerPayments.refund(energy, debited, error);
            com.mojang.logging.LogUtils.getLogger().error("Scoped entity payment failed", error);
            return deny(state, capture.tick(), Result.PAYMENT_ERROR);
        }
    }

    private static Result validate(ServerLevel level, IdentifiedPayment identified, Targets targets) {
        var payment = identified.payment();
        var tile = payment.stabilizer();
        var anchor = tile.getBlockPos();
        var cell = payment.cell();
        if (tile.getLevel() != level || tile.isRemoved() || !tile.canFunction() || !PoweredResidency.manages(tile)
                || !tile.getChunkSet().contains(cell)
                || level.getChunkSource().getChunkNow(anchor.getX() >> 4, anchor.getZ() >> 4) == null
                || level.getBlockEntity(anchor) != tile) return Result.NOT_READY;

        var team = LiveResidencyPolicy.ownerTeam(tile);
        var footprint = new HashSet<ChunkPos>();
        footprint.add(new ChunkPos(anchor));
        footprint.add(cell);
        if (targets.entities().stream().anyMatch(candidate -> candidate.entity() instanceof Cow)) {
            for (int x = -1; x <= 1; x++) {
                for (int z = -1; z <= 1; z++) footprint.add(new ChunkPos(cell.x + x, cell.z + z));
            }
        }
        if (team.isEmpty() || !Objects.equals(identified.owner(), LiveResidencyPolicy.ownerId(tile))
                || !team.get().getTeamId().equals(identified.team())
                || !LiveResidencyPolicy.allowedSelection(level, team.get(), footprint).containsAll(footprint)) {
            return Result.FOREIGN_CLAIM;
        }
        if (payment.enforceOwnedMode() && (!StabilizerMode.ENTITIES.equals(StabilizerMode.mode(tile))
                || !StabilizerMode.permits(tile, identified.owner(), identified.team().toString())
                || !LiveResidencyPolicy.hasConnectedMember(team.get()))) return Result.OWNER_INACTIVE;
        return targets.result();
    }

    private static Targets targets(ServerLevel level, ChunkPos cell) {
        if (level.getChunkSource().getChunkNow(cell.x, cell.z) == null || !level.areEntitiesLoaded(cell.toLong())) {
            return new Targets(Result.NOT_READY);
        }
        var candidates = new ArrayList<EntitySnapshot>();
        int[] examined = {0};
        boolean[] limit = {false};
        var area = new AABB(cell.getMinBlockX() + CELL_SCAN_MARGIN, level.getMinBuildHeight(),
                cell.getMinBlockZ() + CELL_SCAN_MARGIN,
                cell.getMaxBlockX() + 1 - CELL_SCAN_MARGIN, level.getMaxBuildHeight(),
                cell.getMaxBlockZ() + 1 - CELL_SCAN_MARGIN);
        level.getEntities().get(EntityTypeTest.forClass(Entity.class), area, entity -> {
            if (++examined[0] > MAX_EXAMINED_PER_CELL) {
                limit[0] = true;
                return Continuation.ABORT;
            }
            if (!compatible(level, cell, entity)) return Continuation.CONTINUE;
            if (candidates.size() == MAX_ENTITIES_PER_CELL) {
                limit[0] = true;
                return Continuation.ABORT;
            }
            candidates.add(new EntitySnapshot(entity, entity.tickCount));
            return Continuation.CONTINUE;
        });
        if (limit[0]) return new Targets(Result.WORKLOAD_LIMIT);
        return candidates.isEmpty() ? new Targets(Result.NO_COMPATIBLE_ENTITIES)
                : new Targets(Result.ADMITTED, List.copyOf(candidates));
    }

    private static boolean compatible(ServerLevel level, ChunkPos cell, Entity entity) {
        if (entity.getClass() != ItemEntity.class && entity.getClass() != Cow.class) return false;
        if (entity instanceof Cow && !level.getServer().isSpawningAnimals()) return false;
        if (entity.level() != level || !entity.chunkPosition().equals(cell) || !entity.isAlive()
                || entity.isPassenger() || entity.isVehicle() || entity.portalProcess != null || entity.isOnPortalCooldown()
                || level.tickRateManager().isEntityFrozen(entity) || !level.getWorldBorder().isWithinBounds(entity.blockPosition())) return false;
        var speed = entity.getDeltaMovement();
        if (!Double.isFinite(speed.lengthSqr()) || speed.lengthSqr() > 1) return false;
        if (entity instanceof ItemEntity item
                && !"minecraft".equals(BuiltInRegistries.ITEM.getKey(item.getItem().getItem()).getNamespace())) return false;
        var movement = entity.getBoundingBox().expandTowards(speed).inflate(.5);
        if (movement.minX < cell.getMinBlockX() + 2 || movement.maxX > cell.getMaxBlockX() - 1
                || movement.minZ < cell.getMinBlockZ() + 2 || movement.maxZ > cell.getMaxBlockZ() - 1) return false;
        var min = BlockPos.containing(movement.minX, movement.minY, movement.minZ);
        var max = BlockPos.containing(movement.maxX, movement.maxY, movement.maxZ);
        for (var pos : BlockPos.betweenClosed(min, max)) {
            var block = level.getBlockState(pos).getBlock();
            if (block instanceof Portal || !"minecraft".equals(BuiltInRegistries.BLOCK.getKey(block).getNamespace())) return false;
        }
        return true;
    }

    static Coverage coverage(ServerLevel level, ChunkPos cell) {
        if (level.areEntitiesLoaded(cell.toLong())
                && !((DimensionWakeGate.DormancyView) level).atmx$isDormant()
                && level.isPositionEntityTicking(cell.getWorldPosition())) return Coverage.NATIVE;
        return targets(level, cell).result() == Result.ADMITTED ? Coverage.SUPPORTED : Coverage.UNAVAILABLE;
    }

    static long chargedTo(ServerLevel level, TileEntityDimensionalStabilizer tile) {
        var state = STATES.get(level);
        if (state == null || state.receipt == null
                || state.receipt.tick() != level.getServer().getTickCount()) return 0;
        return state.charged.getOrDefault(payerKey(level, tile), 0L);
    }

    private static String payerKey(ServerLevel level, TileEntityDimensionalStabilizer tile) {
        return PoweredResidency.sourceKey(tile, level) + "/" + LiveResidencyPolicy.ownerId(tile);
    }

    private static List<Entity> deny(State state, int tick, Result result) {
        state.charged = Map.of();
        state.receipt = new Receipt(tick, result, 0, 0);
        return List.of();
    }

    static void cancelNextTick(ServerLevel level) {
        var state = STATES.get(level);
        if (state != null) state.next = null;
    }

    static void release(ServerLevel level) {
        STATES.remove(level);
    }

    static void stop(MinecraftServer server) {
        STATES.keySet().removeIf(level -> level.getServer() == server);
    }

    private static void requireThread(ServerLevel level) {
        if (!level.getServer().isSameThread()) throw new IllegalStateException("Entity activity requires the server thread");
    }
}
