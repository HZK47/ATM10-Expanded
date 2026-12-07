package atm10expanded.activity;

import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.UUID;

import atm10expanded.activity.mixin.ChunkHoldersAccessor;
import dev.ftb.mods.ftbchunks.api.FTBChunksAPI;
import dev.ftb.mods.ftblibrary.math.ChunkDimPos;
import mekanism.api.energy.IEnergyContainer;
import mekanism.common.tile.machine.TileEntityDimensionalStabilizer;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ChunkHolder;
import net.minecraft.server.level.ChunkLevel;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;

/** One-tick admission for a dormant dimension's native processing branch. */
public final class DimensionWakeGate {
    public enum Result { ADMITTED, PRESSURE, SCAN_LIMIT, WORKLOAD_LIMIT, GLOBAL_LIMIT, DEFERRED, FOREIGN_CLAIM, UNVERIFIED_CLAIMS, NOT_READY, POWER, PAYMENT_ERROR }

    public interface DormancyView {
        boolean atmx$isDormant();
    }

    public record Budget(int scannedHolders, int block, int entity, int incidentalBlock, int incidentalEntity) {
        public Budget {
            if (scannedHolders < 1 || scannedHolders > 4096
                    || block < 0 || block > 256 || entity < 0 || entity > 9
                    || incidentalBlock < 0 || incidentalBlock > block || incidentalEntity < 0 || incidentalEntity > entity) {
                throw new IllegalArgumentException("Invalid dormant dimension workload budget");
            }
        }
    }

    public enum Tier {
        MACHINERY(5_000), ENTITIES(50_000);

        private final long fee;

        Tier(long fee) {
            this.fee = fee;
        }
    }

    public record Payment(TileEntityDimensionalStabilizer stabilizer, ChunkPos center, Tier tier) {
        public Payment {
            Objects.requireNonNull(stabilizer);
            Objects.requireNonNull(center);
            Objects.requireNonNull(tier);
        }
    }

    public record Receipt(int tick, Result result, WakePressure.Band pressure, int scanned,
                          int block, int entity, int incidentalBlock, int incidentalEntity, long chargedJoules) {
        private Receipt withPayment(Result outcome, long joules) {
            return new Receipt(tick, outcome, pressure, scanned, block, entity, incidentalBlock, incidentalEntity, joules);
        }
    }

    private record Grant(int tick, Set<ChunkPos> blocks, Set<ChunkPos> entities, Set<UUID> teams,
                         Budget budget, List<Payment> payments) {
        int requested() {
            return payments.isEmpty() ? blocks.size() : payments.size();
        }
    }
    private record Previous(int tick, Set<ChunkPos> blocks, Set<ChunkPos> entities, Set<UUID> teams) {}
    private static final class LevelState {
        Grant next;
        Previous prior;
        Receipt receipt;
    }
    private static final class ServerPressure {
        final WakePressure machine = new WakePressure();
        final WakeBudgetLedger budget = new WakeBudgetLedger();
        final WakeBudgetLedger reservations = new WakeBudgetLedger();
        final Map<String, Receipt> reserved = new HashMap<>();
        String lastPriority;
        Integer reservedTick;
        int sampledAt;
        boolean sampled;
    }
    private static final Map<ServerLevel, LevelState> STATES = new IdentityHashMap<>();
    private static final Map<MinecraftServer, ServerPressure> PRESSURE = new IdentityHashMap<>();

    private DimensionWakeGate() {}

    // Scope-only fixture input. Game-facing admission must use the paid, owner-checked path.
    public static void requestNextTick(ServerLevel level, Set<ChunkPos> blocks, Set<ChunkPos> entities,
                                       Set<UUID> teams, Budget budget) {
        queue(level, blocks, entities, teams, budget, List.of());
    }

    public static void requestPaidNextTick(ServerLevel level, List<Payment> payments, Set<UUID> teams, Budget budget) {
        requireThread(level);
        var copy = List.copyOf(payments);
        if (copy.isEmpty() || copy.size() > 25) throw new IllegalArgumentException("Select one to twenty-five paid cells");
        var centers = new HashSet<ChunkPos>();
        var blocks = new HashSet<ChunkPos>();
        var entities = new HashSet<ChunkPos>();
        for (var payment : copy) {
            if (!centers.add(payment.center())) throw new IllegalArgumentException("Choose one payer per selected cell");
            blocks.addAll(paidBlocks(payment));
            if (payment.tier() == Tier.ENTITIES) entities.add(payment.center());
        }
        queue(level, blocks, entities, teams, budget, copy);
    }

    private static void queue(ServerLevel level, Set<ChunkPos> blocks, Set<ChunkPos> entities,
                              Set<UUID> teams, Budget budget, List<Payment> payments) {
        requireThread(level);
        Objects.requireNonNull(budget);
        if (blocks.isEmpty() || blocks.size() > 225 || entities.size() > 9
                || !blocks.containsAll(entities) || teams.isEmpty() || teams.size() > 25) {
            throw new IllegalArgumentException("Invalid dimension grant footprint");
        }
        var state = STATES.computeIfAbsent(level, ignored -> new LevelState());
        int tick = level.getServer().getTickCount() + 1;
        if (state.next != null && state.next.tick() == tick) {
            throw new IllegalStateException("Combine all paid dimension work into one grant per tick");
        }
        state.next = new Grant(tick, Set.copyOf(blocks), Set.copyOf(entities), Set.copyOf(teams), budget, payments);
    }

    public static Receipt lastReceipt(ServerLevel level) {
        requireThread(level);
        var state = STATES.get(level);
        return state == null ? null : state.receipt;
    }

    public static boolean admitDormantTick(ServerLevel level) {
        requireThread(level);
        var state = STATES.get(level);
        if (state == null || state.next == null) return false;
        int tick = level.getServer().getTickCount();
        var grant = state.next;
        if (grant.tick() != tick) {
            if (tick - grant.tick() > 0) state.next = null;
            return false;
        }
        var server = PRESSURE.computeIfAbsent(level.getServer(), ignored -> new ServerPressure());
        var band = pressure(level.getServer(), server, tick);
        boolean firstGrantThisTick = server.reservedTick == null || server.reservedTick != tick;
        if (firstGrantThisTick) reserveWorkload(level.getServer(), server, tick, band);
        state.next = null;

        var dimension = level.dimension().location().toString();
        var reservation = server.reserved.get(dimension);
        if (reservation == null) {
            state.receipt = denied(tick, Result.DEFERRED, band);
            return false;
        }
        state.receipt = reservation;
        if (reservation.result() != Result.ADMITTED) return false;

        if (!firstGrantThisTick) state.receipt = inspect(level, grant, band);
        if (state.receipt.result() != Result.ADMITTED) return false;
        if (state.receipt.block() > reservation.block() || state.receipt.entity() > reservation.entity()
                || !server.budget.fits(tick, dimension, grant.requested(), state.receipt.block(), state.receipt.entity())) {
            state.receipt = state.receipt.withPayment(Result.GLOBAL_LIMIT, 0);
            return false;
        }
        if (!grant.payments().isEmpty()) {
            state.receipt = pay(level, grant, state.receipt);
            if (state.receipt.result() != Result.ADMITTED) return false;
        }
        server.budget.commit(tick, dimension, grant.requested(), state.receipt.block(), state.receipt.entity());
        state.prior = new Previous(tick, grant.blocks(), grant.entities(), grant.teams());
        return true;
    }

    private static void reserveWorkload(MinecraftServer minecraft, ServerPressure server, int tick, WakePressure.Band band) {
        server.reservedTick = tick;
        server.reserved.clear();
        var candidates = new TreeMap<String, ServerLevel>();
        STATES.forEach((level, state) -> {
            if (level.getServer() == minecraft && state.next != null && state.next.tick() == tick
                    && ((DormancyView) level).atmx$isDormant()) {
                candidates.put(level.dimension().location().toString(), level);
            }
        });
        if (candidates.isEmpty()) return;
        var priority = server.lastPriority == null ? null : candidates.higherKey(server.lastPriority);
        if (priority == null) priority = candidates.firstKey();
        server.lastPriority = priority;

        // Inspect a bounded rotating window before vanilla's dimension order can spend any capacity.
        var ordered = java.util.stream.Stream.concat(candidates.tailMap(priority, true).entrySet().stream(),
                candidates.headMap(priority, false).entrySet().stream());
        ordered.limit(WakeBudgetLedger.MAX_DIMENSIONS).forEachOrdered(candidate -> {
            var level = candidate.getValue();
            var state = STATES.get(level);
            var grant = state.next;
            var result = eligibleByPressure(state.prior, grant, band)
                    ? inspect(level, grant, band) : denied(tick, Result.PRESSURE, band);
            if (result.result() == Result.ADMITTED) {
                var dimension = candidate.getKey();
                if (server.reservations.fits(tick, dimension, grant.requested(), result.block(), result.entity())) {
                    server.reservations.commit(tick, dimension, grant.requested(), result.block(), result.entity());
                } else {
                    result = result.withPayment(Result.GLOBAL_LIMIT, 0);
                }
            }
            server.reserved.put(candidate.getKey(), result);
        });
    }

    private static boolean eligibleByPressure(Previous prior, Grant grant, WakePressure.Band band) {
        if (band == WakePressure.Band.OPEN) return true;
        return band != WakePressure.Band.SUSPENDED && prior != null && prior.tick() + 1 == grant.tick()
                && prior.blocks().containsAll(grant.blocks()) && prior.entities().containsAll(grant.entities())
                && prior.teams().containsAll(grant.teams());
    }

    private static Receipt denied(int tick, Result result, WakePressure.Band band) {
        return new Receipt(tick, result, band, 0, 0, 0, 0, 0, 0);
    }

    private static Receipt inspect(ServerLevel level, Grant grant, WakePressure.Band band) {
        if (!FTBChunksAPI.api().isManagerLoaded()) {
            return new Receipt(grant.tick(), Result.UNVERIFIED_CLAIMS, band, 0, 0, 0, 0, 0, 0);
        }
        var footprint = new HashMap<ChunkPos, Boolean>();
        grant.blocks().forEach(pos -> footprint.put(pos, grant.entities().contains(pos)));
        var map = (ChunkHoldersAccessor) level.getChunkSource().chunkMap;
        int scanned = 0;
        for (var holders : java.util.List.of(map.atmx$visibleHolders().values(), map.atmx$updatingHolders().values())) {
            for (var holder : holders) {
                if (scanned == grant.budget().scannedHolders()) {
                    return new Receipt(grant.tick(), Result.SCAN_LIMIT, band, scanned, 0, 0, 0, 0, 0);
                }
                scanned++;
                var access = access(holder);
                if (access != 0) footprint.merge(holder.getPos(), access == 2, Boolean::logicalOr);
            }
        }

        int entity = 0, incidentalBlock = 0, incidentalEntity = 0;
        boolean foreign = false;
        var claims = FTBChunksAPI.api().getManager();
        for (var entry : footprint.entrySet()) {
            var pos = entry.getKey();
            if (!grant.blocks().contains(pos)) incidentalBlock++;
            if (entry.getValue()) {
                entity++;
                if (!grant.entities().contains(pos)) incidentalEntity++;
            }
            var claim = claims.getChunk(new ChunkDimPos(level.dimension(), pos));
            if (claim != null && !grant.teams().contains(claim.getTeamData().getTeam().getTeamId())) foreign = true;
        }
        int scale = band == WakePressure.Band.REDUCED ? 2 : 1;
        var budget = grant.budget();
        boolean exceeded = footprint.size() > budget.block() / scale || entity > budget.entity() / scale
                || incidentalBlock > budget.incidentalBlock() / scale || incidentalEntity > budget.incidentalEntity() / scale;
        var outcome = foreign ? Result.FOREIGN_CLAIM : exceeded ? Result.WORKLOAD_LIMIT : Result.ADMITTED;
        return new Receipt(grant.tick(), outcome, band, scanned, footprint.size(), entity, incidentalBlock, incidentalEntity, 0);
    }

    private static Set<ChunkPos> paidBlocks(Payment payment) {
        int halo = payment.tier() == Tier.ENTITIES ? 1 : 0;
        var cells = new HashSet<ChunkPos>();
        for (int x = -halo; x <= halo; x++) {
            for (int z = -halo; z <= halo; z++) {
                cells.add(new ChunkPos(payment.center().x + x, payment.center().z + z));
            }
        }
        return cells;
    }

    private static Receipt pay(ServerLevel level, Grant grant, Receipt receipt) {
        var energy = new IdentityHashMap<TileEntityDimensionalStabilizer, IEnergyContainer>();
        var quotes = new IdentityHashMap<TileEntityDimensionalStabilizer, Long>();
        var debited = new IdentityHashMap<TileEntityDimensionalStabilizer, Long>();
        try {
            var source = level.getChunkSource();
            for (var payment : grant.payments()) {
                var tile = payment.stabilizer();
                var pos = tile.getBlockPos();
                var center = payment.center();
                if (tile.getLevel() != level || tile.isRemoved() || !tile.canFunction()
                        || !PoweredResidency.manages(tile) || !tile.getChunkSet().contains(center)
                        || source.getChunkNow(pos.getX() >> 4, pos.getZ() >> 4) == null
                        || level.getBlockEntity(pos) != tile || source.getChunkNow(center.x, center.z) == null) {
                    return receipt.withPayment(Result.NOT_READY, 0);
                }
                var ownerTeam = LiveResidencyPolicy.ownerTeam(tile);
                var footprint = paidBlocks(payment);
                footprint.add(new ChunkPos(pos));
                if (ownerTeam.isEmpty() || !grant.teams().contains(ownerTeam.get().getTeamId())
                        || !LiveResidencyPolicy.allowedSelection(level, ownerTeam.get(), footprint).containsAll(footprint)) {
                    return receipt.withPayment(Result.FOREIGN_CLAIM, 0);
                }
                var holder = source.chunkMap.getVisibleChunkIfPresent(center.toLong());
                if (holder == null || holder.getTickingChunk() == null) return receipt.withPayment(Result.NOT_READY, 0);
                if (payment.tier() == Tier.ENTITIES) {
                    var entityChunk = holder.getEntityTickingChunkFuture().getNow(null);
                    if (entityChunk == null || !entityChunk.isSuccess()) return receipt.withPayment(Result.NOT_READY, 0);
                }
                energy.put(tile, tile.getEnergyContainer());
                quotes.merge(tile, StabilizerPayments.joulesFor(payment.tier().fee), Math::addExact);
            }
            StabilizerPayments.debit(energy, quotes, debited);
            return receipt.withPayment(Result.ADMITTED, debited.values().stream().reduce(0L, Math::addExact));
        } catch (StabilizerPayments.InsufficientEnergy failure) {
            return receipt.withPayment(Result.POWER, 0);
        } catch (RuntimeException failure) {
            StabilizerPayments.refund(energy, debited, failure);
            com.mojang.logging.LogUtils.getLogger().error("Suspended paid dimension grant after debit failure", failure);
            return receipt.withPayment(Result.PAYMENT_ERROR, 0);
        }
    }

    private static int access(ChunkHolder holder) {
        int ticket = holder.getTicketLevel();
        if (ChunkLevel.isEntityTicking(ticket)) return 2;
        var entityChunk = holder.getEntityTickingChunkFuture().getNow(null);
        if (entityChunk != null && entityChunk.isSuccess()) return 2;
        return ChunkLevel.isBlockTicking(ticket) || holder.getTickingChunk() != null ? 1 : 0;
    }

    private static WakePressure.Band pressure(MinecraftServer server, ServerPressure sampling, int tick) {
        if (!sampling.sampled || tick - sampling.sampledAt >= 20) {
            sampling.machine.observe(server.getAverageTickTimeNanos());
            sampling.sampledAt = tick;
            sampling.sampled = true;
        }
        return sampling.machine.band();
    }

    static boolean canStartScopedWork(ServerLevel level) {
        var server = PRESSURE.computeIfAbsent(level.getServer(), ignored -> new ServerPressure());
        return pressure(level.getServer(), server, level.getServer().getTickCount()) == WakePressure.Band.OPEN;
    }

    static boolean scopedWorkFits(ServerLevel level, Set<Long> blocks, Set<Long> entities) {
        return PRESSURE.get(level.getServer()).budget.fitsScoped(level.getServer().getTickCount(),
                level.dimension().location().toString(), blocks, entities);
    }

    static void commitScopedWork(ServerLevel level, Set<Long> blocks, Set<Long> entities) {
        PRESSURE.get(level.getServer()).budget.commitScoped(level.getServer().getTickCount(),
                level.dimension().location().toString(), blocks, entities);
    }

    static void release(ServerLevel level) {
        ScopedMachineTicks.release(level);
        ScopedEntityTicks.release(level);
        STATES.remove(level);
    }

    static void stop(MinecraftServer server) {
        ScopedMachineTicks.stop(server);
        ScopedEntityTicks.stop(server);
        STATES.keySet().removeIf(level -> level.getServer() == server);
        PRESSURE.remove(server);
    }

    private static void requireThread(ServerLevel level) {
        if (!level.getServer().isSameThread()) {
            throw new IllegalStateException("Dimension admission requires the server thread");
        }
    }
}
