package atm10expanded.activity;

import static atm10expanded.activity.AdmissionPlanner.Capability.ENTITY;
import static atm10expanded.activity.AdmissionPlanner.Capability.INDUSTRIAL;
import static atm10expanded.activity.AdmissionPlanner.Capability.RESIDENCY;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.HashSet;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.UUID;
import java.util.WeakHashMap;

import mekanism.api.Action;
import mekanism.api.AutomationType;
import mekanism.api.energy.IEnergyContainer;
import mekanism.common.tile.machine.TileEntityDimensionalStabilizer;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;

public final class PoweredResidency implements AutoCloseable {
    static final long DATA_FE = 100;
    private static final Map<AdmissionPlanner.Capability, Long> DATA_TARIFF = Map.of(RESIDENCY, DATA_FE);
    private static final Map<AdmissionPlanner.Capability, Long> MACHINE_TARIFF =
            Map.of(RESIDENCY, DATA_FE, INDUSTRIAL, ScopedMachineTicks.MACHINERY_FE - DATA_FE);
    private static final Map<AdmissionPlanner.Capability, Long> ENTITY_TARIFF =
            Map.of(RESIDENCY, DATA_FE, ENTITY, ScopedEntityTicks.ENTITY_FE - DATA_FE);
    private static final long LOAD_WINDOW = 160;
    private static final int PLAYER_DEPARTURE_GRACE = 20;
    private static final Set<TileEntityDimensionalStabilizer> MANAGED =
            Collections.synchronizedSet(Collections.newSetFromMap(new WeakHashMap<>()));

    public record Permission(TileEntityDimensionalStabilizer controller, boolean authorized, boolean teamOnline,
                             Set<ChunkPos> allowedSelection, boolean machinery, boolean entities) {
        public Permission {
            allowedSelection = Set.copyOf(allowedSelection);
        }

        public Permission(TileEntityDimensionalStabilizer controller, boolean authorized, boolean teamOnline,
                          Set<ChunkPos> allowedSelection, boolean machinery) {
            this(controller, authorized, teamOnline, allowedSelection, machinery, false);
        }

        public Permission(TileEntityDimensionalStabilizer controller, boolean authorized, boolean teamOnline,
                          Set<ChunkPos> allowedSelection) {
            this(controller, authorized, teamOnline, allowedSelection, false, false);
        }

        public Permission(TileEntityDimensionalStabilizer controller, boolean authorized, boolean teamOnline) {
            this(controller, authorized, teamOnline, controller.getChunkSet(), false, false);
        }
    }
    public record Tick(AdmissionPlanner.Plan plan, Map<String, Long> chargedJoules,
                       Set<AdmissionPlanner.Chunk> loading, Set<AdmissionPlanner.Chunk> unavailable) {}

    private record Controller(TileEntityDimensionalStabilizer tile, ServerLevel level, String source, String team, UUID owner, boolean persisted) {
        boolean loaded() {
            var pos = tile.getBlockPos();
            return level.getServer().getLevel(level.dimension()) == level && !tile.isRemoved()
                    && level.getChunkSource().getChunkNow(pos.getX() >> 4, pos.getZ() >> 4) != null
                    && level.getBlockEntity(pos) == tile;
        }
    }

    private final MinecraftServer server;
    private final AdmissionPlanner.Limits limits;
    private final Map<TileEntityDimensionalStabilizer, Controller> controllers = new IdentityHashMap<>();
    private final Map<ServerLevel, NativeRegionLease> leases = new HashMap<>();
    private final Map<AdmissionPlanner.Chunk, Long> waitingSince = new HashMap<>();
    private final Map<AdmissionPlanner.Chunk, Integer> lastNatural = new HashMap<>();
    private String afterTeam = "";
    private Integer lastTick;
    private boolean closed;

    public PoweredResidency(MinecraftServer server, AdmissionPlanner.Limits limits) {
        this.server = Objects.requireNonNull(server);
        this.limits = Objects.requireNonNull(limits);
        if (limits.requested() > 25) {
            throw new IllegalArgumentException("The server-wide requested cap must be at most 25");
        }
        requireOpen();
    }

    public static boolean manages(TileEntityDimensionalStabilizer tile) {
        return MANAGED.contains(tile);
    }

    public static AdmissionPlanner.Chunk key(ServerLevel level, ChunkPos chunk) {
        return new AdmissionPlanner.Chunk(level.dimension().location().toString(), chunk.x, chunk.z);
    }

    // Called by a trusted server integration after authorizing management of this exact block entity.
    public void register(TileEntityDimensionalStabilizer tile, String team) {
        bind(tile, team, false);
    }

    static String sourceKey(TileEntityDimensionalStabilizer tile, ServerLevel level) {
        var pos = tile.getBlockPos();
        return level.dimension().location() + "/" + pos.getX() + "/" + pos.getY() + "/" + pos.getZ();
    }

    private void bind(TileEntityDimensionalStabilizer tile, String team, boolean persisted) {
        requireOpen();
        if (team.isBlank() || !(tile.getLevel() instanceof ServerLevel level) || level.getServer() != server) {
            throw new IllegalArgumentException("Expected a local stabilizer and an identified team");
        }
        var controller = new Controller(tile, level, sourceKey(tile, level), team, LiveResidencyPolicy.ownerId(tile), persisted);
        if (!controller.loaded() || !MANAGED.add(tile)) {
            throw new IllegalStateException("Stabilizer is unloaded or already managed");
        }
        try {
            tile.setActive(false);
            tile.getChunkLoader().refreshChunkTickets();
            controllers.put(tile, controller);
        } catch (RuntimeException error) {
            MANAGED.remove(tile);
            throw error;
        }
    }

    public void registerOwned(TileEntityDimensionalStabilizer tile) {
        requireOpen();
        var team = LiveResidencyPolicy.ownerTeam(tile).orElseThrow(
                () -> new IllegalStateException("A known FTB owner team is required to manage this stabilizer"));
        var owner = LiveResidencyPolicy.ownerId(tile);
        var identifier = team.getTeamId().toString();
        if (!StabilizerMode.permits(tile, owner, identifier)) {
            throw new IllegalStateException("The stabilizer needs an owner-authorized activity mode");
        }
        bind(tile, identifier, true);
    }

    public boolean contains(TileEntityDimensionalStabilizer tile) {
        return controllers.containsKey(tile);
    }

    public boolean isEmpty() {
        return controllers.isEmpty();
    }

    public void unregister(TileEntityDimensionalStabilizer tile) {
        requireOpen();
        if (controllers.remove(tile) != null) MANAGED.remove(tile);
    }

    public void releaseLevel(ServerLevel level) {
        requireOpen();
        controllers.values().removeIf(controller -> {
            if (controller.level() != level) return false;
            MANAGED.remove(controller.tile());
            return true;
        });
        var dimension = level.dimension().location().toString();
        waitingSince.keySet().removeIf(key -> key.dimension().equals(dimension));
        lastNatural.keySet().removeIf(key -> key.dimension().equals(dimension));
        var lease = leases.get(level);
        if (lease != null) {
            lease.close();
            leases.remove(level);
        }
    }

    public Tick tickOwned() {
        requireOpen();
        controllers.values().removeIf(controller -> {
            if (controller.loaded() && (!controller.persisted()
                    || StabilizerMode.permits(controller.tile(), controller.owner(), controller.team()))) return false;
            MANAGED.remove(controller.tile());
            return true;
        });
        var permissions = new ArrayList<Permission>();
        var requested = new HashSet<AdmissionPlanner.Chunk>();
        var natural = new HashSet<AdmissionPlanner.Chunk>();
        int now = server.getTickCount();
        for (Controller controller : controllers.values()) {
            if (!controller.loaded()) continue;
            var tile = controller.tile();
            var team = LiveResidencyPolicy.ownerTeam(tile)
                    .filter(candidate -> candidate.getTeamId().toString().equals(controller.team()));
            if (team.isEmpty() || !Objects.equals(controller.owner(), LiveResidencyPolicy.ownerId(tile))) {
                permissions.add(new Permission(tile, false, false, Set.of()));
                continue;
            }
            var level = controller.level();
            var allowed = LiveResidencyPolicy.allowedSelection(level, team.get(), tile.getChunkSet());
            boolean anchorAllowed = allowed.contains(new ChunkPos(tile.getBlockPos()));
            var mode = StabilizerMode.mode(tile);
            permissions.add(new Permission(tile, anchorAllowed, LiveResidencyPolicy.hasConnectedMember(team.get()),
                    allowed, StabilizerMode.MACHINERY.equals(mode), StabilizerMode.ENTITIES.equals(mode)));
            if (!anchorAllowed) continue;
            for (ChunkPos position : allowed) {
                var chunk = key(level, position);
                requested.add(chunk);
                if (LiveResidencyPolicy.isNaturallyTracked(level, position)) {
                    lastNatural.put(chunk, now);
                }
                if (lastNatural.containsKey(chunk) && now - lastNatural.get(chunk) <= PLAYER_DEPARTURE_GRACE) {
                    natural.add(chunk);
                }
            }
        }
        lastNatural.keySet().retainAll(requested);
        return tick(permissions, natural);
    }

    // Explicit server-side input also permits isolated tests of real billing with controlled permissions.
    public Tick tick(Collection<Permission> permissions, Set<AdmissionPlanner.Chunk> naturalResidency) {
        requireOpen();
        int tick = server.getTickCount();
        if (Objects.equals(lastTick, tick)) {
            throw new IllegalStateException("The server has already reconciled this tick");
        }
        lastTick = tick;

        var debited = new HashMap<String, Long>();
        var energy = new HashMap<String, IEnergyContainer>();
        var scheduledMachines = new HashSet<ServerLevel>();
        var scheduledEntities = new HashSet<ServerLevel>();
        try {
            long fee = StabilizerPayments.joulesFor(DATA_FE);
            var natural = new HashMap<AdmissionPlanner.Chunk, Set<AdmissionPlanner.Capability>>();
            naturalResidency.forEach(chunk -> natural.put(chunk, Set.of(RESIDENCY)));
            var machineCoverage = new HashMap<AdmissionPlanner.Chunk, ScopedMachineTicks.Coverage>();
            var entityCoverage = new HashMap<AdmissionPlanner.Chunk, ScopedEntityTicks.Coverage>();
            var payers = new HashMap<String, Controller>();
            var requests = new ArrayList<AdmissionPlanner.Request>();
            var balances = new HashMap<String, Long>();
            var levels = new HashMap<String, ServerLevel>();
            var seen = Collections.newSetFromMap(new IdentityHashMap<TileEntityDimensionalStabilizer, Boolean>());
            for (Permission permission : permissions) {
                Controller controller = controllers.get(permission.controller());
                if (controller == null || !seen.add(permission.controller())) {
                    throw new IllegalArgumentException("Each available managed stabilizer needs one permission result");
                }
                if (!controller.loaded()) {
                    continue;
                }
                var tile = controller.tile();
                var buffer = tile.getEnergyContainer();
                long funds = buffer.extract(Long.MAX_VALUE, Action.SIMULATE, AutomationType.INTERNAL);
                boolean machinery = permission.machinery();
                long blockUnits = machinery ? 25 * ScopedMachineTicks.MACHINERY_FE / DATA_FE : 25;
                long entityUnits = permission.entities() ? 9 * ScopedEntityTicks.ENTITY_FE / DATA_FE : 0;
                long units = blockUnits + entityUnits;
                balances.put(controller.source(), Math.min(funds / fee, units) * DATA_FE);
                energy.put(controller.source(), buffer);
                payers.put(controller.source(), controller);
                for (ChunkPos position : tile.getChunkSet()) {
                    var level = controller.level();
                    var center = key(level, position);
                    levels.put(center.dimension(), level);
                    boolean allowed = permission.authorized() && tile.canFunction()
                            && permission.allowedSelection().contains(position);
                    requests.add(new AdmissionPlanner.Request(controller.source(), controller.team(), center,
                            Map.of(center, Set.of(RESIDENCY)), DATA_TARIFF, (long) tick + 1,
                            allowed, permission.teamOnline()));
                    if (machinery && allowed) {
                        var available = machineCoverage.computeIfAbsent(center, ignored -> ScopedMachineTicks.coverage(level, position));
                        if (available == ScopedMachineTicks.Coverage.NATIVE) {
                            addNatural(natural, center, MACHINE_TARIFF.keySet());
                        } else if (available == ScopedMachineTicks.Coverage.SUPPORTED) {
                            requests.add(new AdmissionPlanner.Request(controller.source(), controller.team(), center,
                                    Map.of(center, MACHINE_TARIFF.keySet()), MACHINE_TARIFF, (long) tick + 1,
                                    true, permission.teamOnline()));
                        }
                    }
                    if (permission.entities() && allowed) {
                        var available = entityCoverage.computeIfAbsent(center, ignored -> ScopedEntityTicks.coverage(level, position));
                        if (available == ScopedEntityTicks.Coverage.NATIVE) {
                            addNatural(natural, center, Set.of(RESIDENCY, INDUSTRIAL, ENTITY));
                        } else if (available == ScopedEntityTicks.Coverage.SUPPORTED) {
                            requests.add(new AdmissionPlanner.Request(controller.source(), controller.team(), center,
                                    Map.of(center, ENTITY_TARIFF.keySet()), ENTITY_TARIFF, (long) tick + 1,
                                    true, permission.teamOnline()));
                        }
                    }
                }
            }
            controllers.keySet().removeIf(tile -> {
                if (!tile.isRemoved()) return false;
                MANAGED.remove(tile);
                return true;
            });

            var plan = AdmissionPlanner.plan(requests, natural, balances, tick, limits, afterTeam, false);

            var desired = new HashMap<ServerLevel, Set<ChunkPos>>();
            var loading = new HashSet<AdmissionPlanner.Chunk>();
            var unavailable = new HashSet<AdmissionPlanner.Chunk>();
            var quotes = new HashMap<String, Long>();
            var machines = new HashMap<ServerLevel, List<ScopedMachineTicks.Payment>>();
            var entities = new HashMap<ServerLevel, List<ScopedEntityTicks.Payment>>();
            waitingSince.keySet().retainAll(plan.artificial().keySet());
            for (var decision : plan.decisions()) {
                if (decision.outcome() != AdmissionPlanner.Outcome.ADMITTED) continue;

                var chunk = decision.request().center();
                var level = levels.get(chunk.dimension());
                var position = new ChunkPos(chunk.x(), chunk.z());
                if (decision.purchased().contains(INDUSTRIAL)) {
                    var payer = payers.get(decision.request().source());
                    machines.computeIfAbsent(level, ignored -> new ArrayList<>())
                            .add(new ScopedMachineTicks.Payment(payer.tile(), position, true, payer.persisted()));
                }
                if (decision.purchased().contains(ENTITY)) {
                    var payer = payers.get(decision.request().source());
                    entities.computeIfAbsent(level, ignored -> new ArrayList<>())
                            .add(new ScopedEntityTicks.Payment(payer.tile(), position, true, payer.persisted()));
                }
                if (!decision.purchased().contains(RESIDENCY)) continue;
                if (level.getChunkSource().getChunkNow(chunk.x(), chunk.z()) == null) {
                    long since = waitingSince.computeIfAbsent(chunk, ignored -> (long) tick);
                    if ((long) tick - since >= LOAD_WINDOW) {
                        unavailable.add(chunk);
                        continue;
                    }
                    loading.add(chunk);
                } else {
                    waitingSince.remove(chunk);
                    quotes.merge(decision.request().source(), fee, Math::addExact);
                }
                desired.computeIfAbsent(level, ignored -> new HashSet<>()).add(position);
            }

            // Reconcile actual payment before renewing the native leases.
            StabilizerPayments.debit(energy, quotes, debited);

            leases.entrySet().removeIf(entry -> {
                if (desired.containsKey(entry.getKey())) return false;
                entry.getValue().close();
                return true;
            });
            desired.forEach((level, chunks) ->
                    leases.computeIfAbsent(level, world -> new NativeRegionLease(world, 0)).renew(chunks));
            machines.forEach((level, payments) -> {
                ScopedMachineTicks.requestNextTick(level, payments);
                scheduledMachines.add(level);
            });
            entities.forEach((level, payments) -> {
                ScopedEntityTicks.requestNextTick(level, payments);
                scheduledEntities.add(level);
            });
            afterTeam = plan.lastTeam();
            return new Tick(plan, Map.copyOf(debited), Set.copyOf(loading), Set.copyOf(unavailable));
        } catch (RuntimeException error) {
            scheduledMachines.forEach(ScopedMachineTicks::cancelNextTick);
            scheduledEntities.forEach(ScopedEntityTicks::cancelNextTick);
            StabilizerPayments.refund(energy, debited, error);
            for (var lease : leases.values()) {
                try {
                    lease.close();
                } catch (RuntimeException closeFailure) {
                    error.addSuppressed(closeFailure);
                }
            }
            leases.clear();
            throw error;
        }
    }

    private static void addNatural(Map<AdmissionPlanner.Chunk, Set<AdmissionPlanner.Capability>> natural,
                                   AdmissionPlanner.Chunk cell, Set<AdmissionPlanner.Capability> nativeCapabilities) {
        natural.merge(cell, nativeCapabilities, (current, added) -> {
            var union = EnumSet.copyOf(current);
            union.addAll(added);
            return union;
        });
    }

    @Override
    public void close() {
        requireOpen();
        leases.values().forEach(NativeRegionLease::close);
        leases.clear();
        controllers.keySet().forEach(MANAGED::remove);
        controllers.clear();
        waitingSince.clear();
        lastNatural.clear();
        closed = true;
    }

    private void requireOpen() {
        if (closed || !server.isSameThread()) {
            throw new IllegalStateException("This coordinator requires its server thread and an open session");
        }
    }
}
