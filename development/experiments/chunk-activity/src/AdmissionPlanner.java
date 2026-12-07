package atm10expanded.activity;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class AdmissionPlanner {
    public enum Capability { RESIDENCY, REDSTONE, INDUSTRIAL, ENTITY, PLAYER_LIKE }
    public enum Outcome { ADMITTED, NATURAL, SHARED, DENIED, EXPIRED, UNSUPPORTED, OFFLINE, QUOTA, POWER }

    public record Chunk(String dimension, int x, int z) {}

    public record Limits(int requested, int entity, int playerLike, int halos, int dimensions, int perTeam) {
        public Limits {
            if (requested < 0 || entity < 0 || playerLike < 0 || halos < 0 || dimensions < 0 || perTeam < 0) {
                throw new IllegalArgumentException("Activity limits must be nonnegative");
            }
        }
    }

    // The adapter supplies an authorized, measured footprint and a tariff split for its center.
    // An empty footprint represents an unsupported native request.
    public record Request(String source, String team, Chunk center,
                          Map<Chunk, Set<Capability>> footprint, Map<Capability, Long> tariffs,
                          long expires, boolean authorized, boolean teamOnline) {
        public Request {
            footprint = snapshot(footprint);
            tariffs = Map.copyOf(tariffs);
            if (!footprint.isEmpty()
                    && (!footprint.containsKey(center) || footprint.get(center).isEmpty()
                    || !tariffs.keySet().equals(footprint.get(center))
                    || tariffs.values().stream().anyMatch(amount -> amount <= 0))) {
                throw new IllegalArgumentException("The center must have a positive tariff for each capability");
            }
            if (footprint.entrySet().stream().anyMatch(entry ->
                    !entry.getKey().dimension().equals(center.dimension()) || entry.getValue().isEmpty())) {
                throw new IllegalArgumentException("A native footprint must contain activity in one dimension");
            }
        }
    }

    public record Decision(Request request, Outcome outcome, long quotedFePerTick, Set<Capability> purchased) {
        public Decision {
            purchased = Set.copyOf(purchased);
        }

        public Decision(Request request, Outcome outcome, long quotedFePerTick) {
            this(request, outcome, quotedFePerTick, Set.of());
        }
    }
    public record Plan(List<Decision> decisions, Map<Chunk, Set<Capability>> artificial,
                       Set<Chunk> requested, String lastTeam) {}

    public static Plan plan(List<Request> requests, Map<Chunk, Set<Capability>> natural,
                            Map<String, Long> availableFe, long now, Limits limits,
                            String afterTeam, boolean offlineIndustry) {
        var queues = new TreeMap<String, List<Request>>();
        requests.stream().sorted(Comparator.comparing(Request::source)
                .thenComparing(request -> request.center().dimension())
                .thenComparingInt(request -> request.center().x())
                .thenComparingInt(request -> request.center().z()))
                .forEach(request -> queues.computeIfAbsent(request.team(), team -> new ArrayList<>()).add(request));
        var order = new ArrayList<>(queues.tailMap(afterTeam, false).keySet());
        order.addAll(queues.headMap(afterTeam, true).keySet());

        var artificial = new HashMap<Chunk, Set<Capability>>();
        var requested = new HashSet<Chunk>();
        var teams = new HashMap<String, Set<Chunk>>();
        var balances = new HashMap<>(availableFe);
        var decisions = new ArrayList<Decision>();
        String lastTeam = afterTeam;
        int rounds = queues.values().stream().mapToInt(List::size).max().orElse(0);
        for (int round = 0; round < rounds; round++) {
            for (String team : order) {
                var queue = queues.get(team);
                if (round >= queue.size()) {
                    continue;
                }
                Request request = queue.get(round);
                var teamCenters = teams.computeIfAbsent(team, key -> new HashSet<>());
                Decision decision = decide(request, natural, artificial, requested, teamCenters, balances,
                        now, limits, offlineIndustry);
                decisions.add(decision);
                if (decision.outcome == Outcome.ADMITTED) {
                    lastTeam = team;
                }
            }
        }
        return new Plan(List.copyOf(decisions), snapshot(artificial), Set.copyOf(requested), lastTeam);
    }

    private static Decision decide(Request request, Map<Chunk, Set<Capability>> natural,
                                   Map<Chunk, Set<Capability>> artificial, Set<Chunk> requested,
                                   Set<Chunk> teamCenters, Map<String, Long> balances, long now,
                                   Limits limits, boolean offlineIndustry) {
        if (!request.authorized) return new Decision(request, Outcome.DENIED, 0);
        if (request.expires <= now) return new Decision(request, Outcome.EXPIRED, 0);
        if (request.footprint.isEmpty()) return new Decision(request, Outcome.UNSUPPORTED, 0);

        var needed = EnumSet.copyOf(request.footprint.get(request.center));
        needed.removeAll(natural.getOrDefault(request.center, Set.of()));
        if (needed.isEmpty()) return new Decision(request, Outcome.NATURAL, 0);

        if (!request.teamOnline && (!offlineIndustry || request.footprint.values().stream().anyMatch(capabilities ->
                capabilities.contains(Capability.ENTITY) || capabilities.contains(Capability.PLAYER_LIKE)))) {
            return new Decision(request, Outcome.OFFLINE, 0);
        }
        needed.removeAll(artificial.getOrDefault(request.center, Set.of()));
        boolean shared = needed.isEmpty();
        var candidate = new HashMap<>(artificial);
        if (!shared) {
            request.footprint.forEach((chunk, capabilities) -> {
                var addition = EnumSet.copyOf(capabilities);
                addition.removeAll(natural.getOrDefault(chunk, Set.of()));
                if (!addition.isEmpty()) {
                    candidate.merge(chunk, addition, (existing, extra) -> {
                        var combined = EnumSet.copyOf(existing);
                        combined.addAll(extra);
                        return combined;
                    });
                }
            });
        }

        int requestedCount = requested.size() + (requested.contains(request.center) ? 0 : 1);
        int teamCount = teamCenters.size() + (teamCenters.contains(request.center) ? 0 : 1);
        if (requestedCount > limits.requested || teamCount > limits.perTeam
                || candidate.keySet().stream().filter(chunk -> !chunk.equals(request.center)
                        && !requested.contains(chunk)).count() > limits.halos
                || candidate.keySet().stream().map(Chunk::dimension).distinct().count() > limits.dimensions
                || count(candidate, Capability.ENTITY) > limits.entity
                || count(candidate, Capability.PLAYER_LIKE) > limits.playerLike) {
            return new Decision(request, Outcome.QUOTA, 0);
        }

        long balance = balances.getOrDefault(request.source, 0L);
        long quote = 0;
        for (Capability capability : needed) {
            long cost = request.tariffs.get(capability);
            if (balance < cost) return new Decision(request, Outcome.POWER, 0);
            balance -= cost;
            quote += cost;
        }
        if (!shared) {
            balances.put(request.source, balance);
            artificial.putAll(candidate);
        }
        requested.add(request.center);
        teamCenters.add(request.center);
        return new Decision(request, shared ? Outcome.SHARED : Outcome.ADMITTED, quote, needed);
    }

    private static long count(Map<Chunk, Set<Capability>> footprint, Capability capability) {
        return footprint.values().stream().filter(activity -> activity.contains(capability)).count();
    }

    private static Map<Chunk, Set<Capability>> snapshot(Map<Chunk, Set<Capability>> entries) {
        var result = new HashMap<Chunk, Set<Capability>>();
        entries.forEach((chunk, capabilities) -> result.put(chunk, Set.copyOf(capabilities)));
        return Map.copyOf(result);
    }
}
