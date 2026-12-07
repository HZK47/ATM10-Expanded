package atm10expanded.activity;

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
import net.minecraft.server.level.FullChunkStatus;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.block.HopperBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.BlockEntityType;

/** Admits compatible machines to the existing block entity tick pass for one game tick. */
public final class ScopedMachineTicks {
    static final long MACHINERY_FE = 5_000;
    private static final int MAX_BLOCK_ENTITIES_PER_CELL = 256;
    private static final int MAX_MACHINES_PER_CELL = 16;
    private static final Set<BlockEntityType<?>> COMPATIBLE = Set.of(
            BlockEntityType.HOPPER, BlockEntityType.FURNACE, BlockEntityType.BLAST_FURNACE, BlockEntityType.SMOKER);
    private static final Map<ServerLevel, State> STATES = new IdentityHashMap<>();

    enum Coverage { UNAVAILABLE, NATIVE, SUPPORTED }

    public enum Result { ADMITTED, NATURAL, NOT_READY, FOREIGN_CLAIM, NO_COMPATIBLE_MACHINES, WORKLOAD_LIMIT,
        PRESSURE, GLOBAL_LIMIT, POWER, PAYMENT_ERROR, OWNER_INACTIVE }

    public record Payment(TileEntityDimensionalStabilizer stabilizer, ChunkPos cell, boolean residencyCovered,
                          boolean enforceOwnedMode) {
        public Payment {
            Objects.requireNonNull(stabilizer);
            Objects.requireNonNull(cell);
        }

        public Payment(TileEntityDimensionalStabilizer stabilizer, ChunkPos cell) {
            this(stabilizer, cell, false, false);
        }

        long fee() {
            return residencyCovered ? MACHINERY_FE - PoweredResidency.DATA_FE : MACHINERY_FE;
        }
    }

    public record Receipt(int tick, Result result, int machines, long chargedJoules) {}

    public interface NativeTicker {
        void atmx$tickDormantMachinery();
        boolean atmx$allowsPaidMachine(BlockPos pos);
    }

    public record Pass(Set<BlockPos> positions, boolean onlySelected) {
        public boolean allows(BlockPos pos) {
            return positions.contains(pos);
        }
    }

    private record IdentifiedPayment(Payment payment, UUID owner, UUID team) {}
    private record Pending(int tick, List<IdentifiedPayment> payments) {}
    private record ExaminedCell(Result result, Set<BlockPos> positions) {
        ExaminedCell(Result result) {
            this(result, Set.of());
        }
    }
    private static final class State {
        Pending next;
        Receipt receipt;
        Map<String, Long> charged = Map.of();
    }

    private ScopedMachineTicks() {}

    // Trusted server integration. The debit still rechecks the original owner and current claims.
    public static void requestNextTick(ServerLevel level, List<Payment> payments) {
        requireThread(level);
        if (payments.isEmpty() || payments.size() > 25
                || payments.stream().map(Payment::cell).distinct().count() != payments.size()) {
            throw new IllegalArgumentException("Select up to twenty-five distinct machinery cells");
        }
        int tick = level.getServer().getTickCount() + 1;
        var state = STATES.computeIfAbsent(level, ignored -> new State());
        if (state.next != null && state.next.tick() == tick) {
            throw new IllegalStateException("Combine the dimension's machinery requests before admission");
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

    public static Pass begin(ServerLevel level, boolean onlySelected, boolean safeScan) {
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
        if (!safeScan) return deny(state, tick, Result.WORKLOAD_LIMIT);
        if (!level.tickRateManager().runsNormally() || !DimensionWakeGate.canStartScopedWork(level)) {
            return deny(state, tick, Result.PRESSURE);
        }

        var positions = new HashSet<BlockPos>();
        var energy = new IdentityHashMap<TileEntityDimensionalStabilizer, IEnergyContainer>();
        var quotes = new IdentityHashMap<TileEntityDimensionalStabilizer, Long>();
        var debited = new IdentityHashMap<TileEntityDimensionalStabilizer, Long>();
        Result refusal = Result.NATURAL;
        var cells = new HashSet<Long>();
        long billed = 0;
        for (var identified : pending.payments()) {
            var inspected = examine(level, identified, onlySelected);
            if (inspected.result() != Result.ADMITTED) {
                if (refusal == Result.NATURAL) refusal = inspected.result();
                continue;
            }
            var payment = identified.payment();
            long cell = payment.cell().toLong();
            cells.add(cell);
            if (!DimensionWakeGate.scopedWorkFits(level, cells, Set.of())) {
                cells.remove(cell);
                if (refusal == Result.NATURAL) refusal = Result.GLOBAL_LIMIT;
                break;
            }
            var tile = payment.stabilizer();
            var buffer = tile.getEnergyContainer();
            long fee = StabilizerPayments.joulesFor(payment.fee());
            long cumulative = Math.addExact(quotes.getOrDefault(tile, 0L), fee);
            if (buffer.extract(cumulative, Action.SIMULATE, AutomationType.INTERNAL) != cumulative) {
                cells.remove(cell);
                if (refusal == Result.NATURAL) refusal = Result.POWER;
                continue;
            }
            energy.put(tile, buffer);
            quotes.put(tile, cumulative);
            positions.addAll(inspected.positions());
            billed = Math.addExact(billed, fee);
        }
        if (cells.isEmpty()) return deny(state, tick, refusal);

        try {
            StabilizerPayments.debit(energy, quotes, debited);
            DimensionWakeGate.commitScopedWork(level, cells, Set.of());
            var charged = new HashMap<String, Long>();
            debited.forEach((tile, amount) -> charged.put(payerKey(level, tile), amount));
            state.charged = Map.copyOf(charged);
            state.receipt = new Receipt(tick, Result.ADMITTED, positions.size(), billed);
            return new Pass(Set.copyOf(positions), onlySelected);
        } catch (StabilizerPayments.InsufficientEnergy ignored) {
            return deny(state, tick, Result.POWER);
        } catch (RuntimeException error) {
            StabilizerPayments.refund(energy, debited, error);
            com.mojang.logging.LogUtils.getLogger().error("Scoped machinery payment failed", error);
            return deny(state, tick, Result.PAYMENT_ERROR);
        }
    }

    private static ExaminedCell examine(ServerLevel level, IdentifiedPayment identified, boolean onlySelected) {
        var cache = level.getChunkSource();
        var payment = identified.payment();
        var tile = payment.stabilizer();
        var anchor = tile.getBlockPos();
        var anchorChunk = new ChunkPos(anchor);
        var cell = payment.cell();
        var target = cache.getChunkNow(cell.x, cell.z);
        if (tile.getLevel() != level || tile.isRemoved() || !tile.canFunction() || !PoweredResidency.manages(tile)
                || !tile.getChunkSet().contains(cell) || cache.getChunkNow(anchorChunk.x, anchorChunk.z) == null
                || level.getBlockEntity(anchor) != tile || target == null || !level.areEntitiesLoaded(cell.toLong())) {
            return new ExaminedCell(Result.NOT_READY);
        }
        var team = LiveResidencyPolicy.ownerTeam(tile);
        var checked = anchorChunk.equals(cell) ? Set.of(cell) : Set.of(anchorChunk, cell);
        if (team.isEmpty() || !Objects.equals(identified.owner(), LiveResidencyPolicy.ownerId(tile))
                || !team.get().getTeamId().equals(identified.team())
                || !LiveResidencyPolicy.allowedSelection(level, team.get(), checked).containsAll(checked)) {
            return new ExaminedCell(Result.FOREIGN_CLAIM);
        }
        if (payment.enforceOwnedMode() && (!StabilizerMode.MACHINERY.equals(StabilizerMode.mode(tile))
                || !StabilizerMode.permits(tile, identified.owner(), identified.team().toString())
                || !LiveResidencyPolicy.hasConnectedMember(team.get()))) {
            return new ExaminedCell(Result.OWNER_INACTIVE);
        }
        if (!onlySelected && target.getFullStatus().isOrAfter(FullChunkStatus.BLOCK_TICKING)
                && level.shouldTickBlocksAt(cell.toLong())) return new ExaminedCell(Result.NATURAL);

        if (target.getBlockEntities().size() > MAX_BLOCK_ENTITIES_PER_CELL) {
            return new ExaminedCell(Result.WORKLOAD_LIMIT);
        }
        var positions = new HashSet<BlockPos>();
        for (var machine : target.getBlockEntities().values()) {
            if (!compatible(machine) || !level.getWorldBorder().isWithinBounds(machine.getBlockPos())) continue;
            if (positions.size() == MAX_MACHINES_PER_CELL) return new ExaminedCell(Result.WORKLOAD_LIMIT);
            positions.add(machine.getBlockPos().immutable());
        }
        return positions.isEmpty() ? new ExaminedCell(Result.NO_COMPATIBLE_MACHINES)
                : new ExaminedCell(Result.ADMITTED, positions);
    }

    static Coverage coverage(ServerLevel level, ChunkPos cell) {
        var target = level.getChunkSource().getChunkNow(cell.x, cell.z);
        if (target == null || !level.areEntitiesLoaded(cell.toLong())) return Coverage.UNAVAILABLE;
        if (!((DimensionWakeGate.DormancyView) level).atmx$isDormant()
                && target.getFullStatus().isOrAfter(FullChunkStatus.BLOCK_TICKING)
                && level.shouldTickBlocksAt(cell.toLong())) return Coverage.NATIVE;
        if (target.getBlockEntities().size() > MAX_BLOCK_ENTITIES_PER_CELL) return Coverage.UNAVAILABLE;
        var machines = target.getBlockEntities().values().stream()
                .filter(ScopedMachineTicks::compatible).limit(MAX_MACHINES_PER_CELL + 1L).count();
        return machines > 0 && machines <= MAX_MACHINES_PER_CELL ? Coverage.SUPPORTED : Coverage.UNAVAILABLE;
    }

    static long chargedTo(ServerLevel level, TileEntityDimensionalStabilizer tile) {
        var state = STATES.get(level);
        if (state == null || state.receipt == null
                || state.receipt.tick() != level.getServer().getTickCount()) return 0;
        return state.charged.getOrDefault(payerKey(level, tile), 0L);
    }

    static void cancelNextTick(ServerLevel level) {
        var state = STATES.get(level);
        if (state != null) state.next = null;
    }

    private static String payerKey(ServerLevel level, TileEntityDimensionalStabilizer tile) {
        return PoweredResidency.sourceKey(tile, level) + "/" + LiveResidencyPolicy.ownerId(tile);
    }

    public static boolean compatible(BlockEntity machine) {
        if (machine == null || machine.isRemoved() || !COMPATIBLE.contains(machine.getType())) return false;
        if (machine.getType() != BlockEntityType.HOPPER) return true;

        var pos = machine.getBlockPos();
        int x = pos.getX() & 15;
        int z = pos.getZ() & 15;
        // A neighbor can be the first half of a double chest. Keep both halves in bounds.
        if (x < 2 || x > 13 || z < 2 || z > 13) return false;
        if (!(machine.getLevel() instanceof ServerLevel level)
                || !(machine.getBlockState().getBlock() instanceof HopperBlock)) return false;
        var output = pos.relative(machine.getBlockState().getValue(HopperBlock.FACING));
        return vanillaNeighbor(level, pos.above()) && vanillaNeighbor(level, output);
    }

    private static boolean vanillaNeighbor(ServerLevel level, BlockPos pos) {
        // Cross-mod inventory proxies need an explicit compatibility review.
        var block = level.getBlockState(pos).getBlock();
        return "minecraft".equals(BuiltInRegistries.BLOCK.getKey(block).getNamespace());
    }

    private static Pass deny(State state, int tick, Result result) {
        state.charged = Map.of();
        state.receipt = new Receipt(tick, result, 0, 0);
        return null;
    }

    static void release(ServerLevel level) {
        STATES.remove(level);
    }

    static void stop(MinecraftServer server) {
        STATES.keySet().removeIf(level -> level.getServer() == server);
    }

    private static void requireThread(ServerLevel level) {
        if (!level.getServer().isSameThread()) throw new IllegalStateException("Machinery requires the server thread");
    }
}
