package atm10expanded.activity;

import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

/** Counts paid world work once per game tick across all dimensions. */
final class WakeBudgetLedger {
    private static final int MAX_REQUESTED_CELLS = 25;
    static final int MAX_DIMENSIONS = 3;
    private static final int MAX_BLOCK_CELLS = 256;
    private static final int MAX_ENTITY_CELLS = 9;

    private record Scope(Set<Long> blocks, Set<Long> entities) {
        Set<Long> requested() {
            var cells = new HashSet<>(blocks);
            cells.addAll(entities);
            return cells;
        }
    }

    private final Set<String> usedDimensions = new HashSet<>();
    private final Map<String, Scope> scopedDimensions = new HashMap<>();
    private int currentTick;
    private int usedRequests;
    private int usedBlocks;
    private int usedEntities;

    boolean fits(int tick, String dimension, int requests, int blocks, int entities) {
        resetIfNeeded(tick);
        return !usedDimensions.contains(dimension) && usedDimensions.size() < MAX_DIMENSIONS
                && hasCapacity(requests, blocks, entities);
    }

    void commit(int tick, String dimension, int requests, int blocks, int entities) {
        if (!fits(tick, dimension, requests, blocks, entities)) {
            throw new IllegalStateException("The server-wide dormant workload budget has already been reserved");
        }
        spend(dimension, requests, blocks, entities);
    }

    boolean fitsScoped(int tick, String dimension, Set<Long> blocks, Set<Long> entities) {
        resetIfNeeded(tick);
        if (!scopedDimensions.containsKey(dimension)
                && (usedDimensions.contains(dimension) || usedDimensions.size() == MAX_DIMENSIONS)) return false;
        var previous = scopedDimensions.getOrDefault(dimension, new Scope(Set.of(), Set.of()));
        if (!Collections.disjoint(previous.blocks(), blocks)
                || !Collections.disjoint(previous.entities(), entities)) return false;
        var proposed = combined(previous, blocks, entities);
        return hasCapacity(proposed.requested().size() - previous.requested().size(),
                proposed.blocks().size() - previous.blocks().size(),
                proposed.entities().size() - previous.entities().size());
    }

    void commitScoped(int tick, String dimension, Set<Long> blocks, Set<Long> entities) {
        if (!fitsScoped(tick, dimension, blocks, entities)) {
            throw new IllegalStateException("The server-wide scoped workload budget has already been reserved");
        }
        var previous = scopedDimensions.getOrDefault(dimension, new Scope(Set.of(), Set.of()));
        var proposed = combined(previous, blocks, entities);
        scopedDimensions.put(dimension, proposed);
        spend(dimension, proposed.requested().size() - previous.requested().size(),
                proposed.blocks().size() - previous.blocks().size(),
                proposed.entities().size() - previous.entities().size());
    }

    private static Scope combined(Scope previous, Set<Long> blocks, Set<Long> entities) {
        var combinedBlocks = new HashSet<>(previous.blocks());
        var combinedEntities = new HashSet<>(previous.entities());
        combinedBlocks.addAll(blocks);
        combinedEntities.addAll(entities);
        return new Scope(combinedBlocks, combinedEntities);
    }

    private boolean hasCapacity(int requests, int blocks, int entities) {
        return requests <= MAX_REQUESTED_CELLS - usedRequests
                && blocks <= MAX_BLOCK_CELLS - usedBlocks && entities <= MAX_ENTITY_CELLS - usedEntities;
    }

    private void spend(String dimension, int requests, int blocks, int entities) {
        usedDimensions.add(dimension);
        usedRequests += requests;
        usedBlocks += blocks;
        usedEntities += entities;
    }

    private void resetIfNeeded(int tick) {
        if (currentTick != tick) {
            currentTick = tick;
            usedDimensions.clear();
            scopedDimensions.clear();
            usedRequests = 0;
            usedBlocks = 0;
            usedEntities = 0;
        }
    }
}
