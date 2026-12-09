package dev.atmx.colonyrequest;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;

/** Reads only the selected MineColonies 1.1.1420 Overworld SavedData layout. */
public final class OakNativeAckSaved {
    public static final String ACK_KEY = "atmx_colony_oak_planks_ack";

    private static final int DATA_VERSION = 3955;
    private static final String OVERWORLD = "minecraft:overworld";
    private static final String POSTBOX_TYPE = "minecolonies:postbox";
    private static final int STANDARD_TOKEN = 0;
    private static final int PLAYER_RESOLVER = 24;
    private static final int REQUEST_IDENTITIES = 32;
    private static final int RESOLVER_IDENTITIES = 33;
    private static final int RESOLVER_ASSIGNMENTS = 35;
    private static final int STORE_MANAGER = 40;
    /**
     * MineColonies 1.1.1420 saves a request's state as {@code RequestState.indexList.indexOf(state)}, and
     * {@code indexList} is {@code values()} in declaration order: CREATED, REPORTED, ASSIGNING, ASSIGNED, IN_PROGRESS...
     */
    private static final int IN_PROGRESS = 4;

    private record Stores(Map<UUID, CompoundTag> requests, Map<UUID, CompoundTag> assignments,
                          Map<UUID, CompoundTag> resolvers) {}

    private OakNativeAckSaved() {}

    /** The caller supplies a decoded Overworld Colony file and its independently established immutable witness. */
    public static boolean matches(CompoundTag root, int colonyId, BlockPos postbox, UUID request,
                                  UUID resolver, CompoundTag expectedWitness) {
        var selected = selectedColony(root, colonyId, postbox, request, resolver, expectedWitness, true);
        return selected != null && closed(compound(selected, "requestManager"), request, resolver);
    }

    /**
     * Interrupted-acknowledgment evidence: the saved file still holds the exact original request open
     * ({@code IN_PROGRESS}, no parent, result, children or deliveries), owned only by the canonical player
     * resolver, and no saved building anywhere carries this payment's acknowledgment witness.
     */
    public static boolean open(CompoundTag root, int colonyId, BlockPos postbox, UUID request,
                               UUID resolver, CompoundTag expectedWitness) {
        var selected = selectedColony(root, colonyId, postbox, request, resolver, expectedWitness, false);
        return selected != null && stillOpen(compound(selected, "requestManager"), request, resolver);
    }

    /**
     * Validates every saved colony and building row and returns the selected Overworld colony, which must hold
     * exactly one native PostBox at the payment site. An acknowledged image must carry the expected witness on
     * that PostBox and nowhere else. An unacknowledged image must not carry it anywhere. An older witness from a
     * previous payment at the same PostBox is allowed.
     */
    private static CompoundTag selectedColony(CompoundTag root, int colonyId, BlockPos postbox, UUID request,
                                              UUID resolver, CompoundTag expectedWitness, boolean acknowledged) {
        if (root == null || !root.contains("DataVersion", Tag.TAG_INT) || root.getInt("DataVersion") != DATA_VERSION
                || colonyId < 1 || postbox == null || request == null || resolver == null || request.equals(resolver)
                || expectedWitness == null || expectedWitness.isEmpty()) return null;

        var colonies = compounds(compound(compound(root, "data"), "minecolonies"), "colonies");
        if (colonies == null) return null;
        CompoundTag selected = null;
        int witnessMatches = 0;
        var colonyIds = new HashSet<Integer>();
        for (int index = 0; index < colonies.size(); index++) {
            var colony = colonies.getCompound(index);
            if (!colony.contains("id", Tag.TAG_INT) || colony.getInt("id") < 1
                    || !colonyIds.add(colony.getInt("id")) || !colony.contains("dimension", Tag.TAG_STRING)) return null;
            boolean isSelected = colony.getInt("id") == colonyId;
            if (isSelected && !OVERWORLD.equals(colony.getString("dimension"))) return null;
            var buildings = compounds(compound(colony, "buildingManager"), "buildings");
            if (buildings == null) return null;
            boolean foundPostbox = false;
            for (int row = 0; row < buildings.size(); row++) {
                var building = buildings.getCompound(row);
                var savedPosition = position(building);
                if (savedPosition == null || !building.contains("type", Tag.TAG_STRING)
                        || building.getString("type").isEmpty()) return null;
                var witness = compound(building, ACK_KEY);
                if (building.contains(ACK_KEY) && (witness == null || witness.isEmpty())) return null;
                if (expectedWitness.equals(witness)) witnessMatches++;
                if (!isSelected || !postbox.equals(savedPosition)) continue;
                if (foundPostbox || !POSTBOX_TYPE.equals(building.getString("type"))
                        || acknowledged && !expectedWitness.equals(witness)) return null;
                foundPostbox = true;
            }
            if (isSelected) {
                if (!foundPostbox) return null;
                selected = colony;
            }
        }
        return witnessMatches == (acknowledged ? 1 : 0) ? selected : null;
    }

    private static boolean closed(CompoundTag manager, UUID request, UUID resolver) {
        var stores = stores(manager, resolver);
        if (stores == null || stores.requests().containsKey(request)) return false;
        for (var assignment : stores.assignments().values()) {
            if (!excludes(compounds(assignment, "List"), request)) return false;
        }
        var player = body(compound(stores.resolvers().get(resolver), "Resolver"), PLAYER_RESOLVER);
        return player != null && excludes(compounds(player, "Requests"), request);
    }

    private static boolean stillOpen(CompoundTag manager, UUID request, UUID resolver) {
        var stores = stores(manager, resolver);
        if (stores == null) return false;
        var saved = compound(compound(stores.requests().get(request), "Request"), "Data");
        if (saved == null || !saved.contains("State", Tag.TAG_INT) || saved.getInt("State") != IN_PROGRESS
                || saved.contains("Parent") || saved.contains("Result")
                || !emptyList(saved, "Children") || !emptyList(saved, "Deliveries")) return false;
        int owners = 0;
        for (var entry : stores.assignments().entrySet()) {
            var assigned = compounds(entry.getValue(), "List");
            if (holdsOnce(assigned, request)) {
                if (!resolver.equals(entry.getKey())) return false;
                owners++;
            } else if (!excludes(assigned, request)) {
                return false;
            }
        }
        var player = body(compound(stores.resolvers().get(resolver), "Resolver"), PLAYER_RESOLVER);
        return owners == 1 && player != null && holdsOnce(compounds(player, "Requests"), request);
    }

    /** The three native request stores, each indexed by token, with every row's own token checked. */
    private static Stores stores(CompoundTag manager, UUID resolver) {
        if (manager == null || !resolver.equals(token(compound(manager, "PlayerRequestResolverId")))) return null;
        var indexed = index(compounds(body(compound(manager, "DataStores"), STORE_MANAGER), "List"));
        if (indexed == null) return null;
        var requests = index(storeRows(manager, indexed, "RequestIdentitiesStoreId", REQUEST_IDENTITIES));
        var assignments = index(storeRows(manager, indexed, "RequestResolverAssignmentsStoreId", RESOLVER_ASSIGNMENTS));
        var resolvers = index(storeRows(manager, indexed, "RequestResolverIdentitiesStoreId", RESOLVER_IDENTITIES));
        if (requests == null || assignments == null || resolvers == null) return null;

        for (var entry : requests.entrySet()) {
            var wrapped = compound(entry.getValue(), "Request");
            if (wrapped == null || !wrapped.contains("NType", Tag.TAG_SHORT)
                    || !entry.getKey().equals(token(compound(compound(wrapped, "Data"), "Token")))) return null;
        }
        for (var entry : resolvers.entrySet()) {
            var wrapped = compound(entry.getValue(), "Resolver");
            if (wrapped == null || !wrapped.contains("NType", Tag.TAG_SHORT)
                    || !entry.getKey().equals(token(compound(compound(wrapped, "Data"), "Token")))) return null;
        }
        return new Stores(requests, assignments, resolvers);
    }

    private static ListTag storeRows(CompoundTag manager, Map<UUID, CompoundTag> stores, String key, int type) {
        var id = token(compound(manager, key));
        if (id == null) return null;
        var store = body(compound(stores.get(id), "Value"), type);
        return store != null && id.equals(token(compound(store, "Token"))) ? compounds(store, "List") : null;
    }

    private static Map<UUID, CompoundTag> index(ListTag list) {
        if (list == null) return null;
        var rows = new HashMap<UUID, CompoundTag>();
        for (int index = 0; index < list.size(); index++) {
            var row = list.getCompound(index);
            var id = token(compound(row, "Token"));
            if (id == null || rows.putIfAbsent(id, row) != null) return null;
        }
        return rows;
    }

    private static boolean excludes(ListTag list, UUID request) {
        if (list == null) return false;
        var seen = new HashSet<UUID>();
        for (int index = 0; index < list.size(); index++) {
            var id = token(list.getCompound(index));
            if (id == null || request.equals(id) || !seen.add(id)) return false;
        }
        return true;
    }

    /** A well-formed token list without duplicates that holds the request exactly once. */
    private static boolean holdsOnce(ListTag list, UUID request) {
        if (list == null) return false;
        var seen = new HashSet<UUID>();
        for (int index = 0; index < list.size(); index++) {
            var id = token(list.getCompound(index));
            if (id == null || !seen.add(id)) return false;
        }
        return seen.contains(request);
    }

    private static boolean emptyList(CompoundTag parent, String key) {
        return parent.get(key) instanceof ListTag list && list.isEmpty();
    }

    private static BlockPos position(CompoundTag building) {
        var pos = compound(building, "location");
        return pos != null && pos.contains("x", Tag.TAG_INT) && pos.contains("y", Tag.TAG_INT)
                && pos.contains("z", Tag.TAG_INT)
            ? new BlockPos(pos.getInt("x"), pos.getInt("y"), pos.getInt("z")) : null;
    }

    private static UUID token(CompoundTag wrapped) {
        var value = body(wrapped, STANDARD_TOKEN);
        return value != null && value.contains("Id_MSB", Tag.TAG_LONG) && value.contains("Id_LSB", Tag.TAG_LONG)
            ? new UUID(value.getLong("Id_MSB"), value.getLong("Id_LSB")) : null;
    }

    private static CompoundTag body(CompoundTag wrapped, int type) {
        return wrapped != null && wrapped.contains("NType", Tag.TAG_SHORT) && wrapped.getShort("NType") == type
            ? compound(wrapped, "Data") : null;
    }

    private static CompoundTag compound(CompoundTag parent, String key) {
        return parent != null && parent.get(key) instanceof CompoundTag tag ? tag : null;
    }

    private static ListTag compounds(CompoundTag parent, String key) {
        return parent != null && parent.get(key) instanceof ListTag list
            && (list.isEmpty() || list.getElementType() == Tag.TAG_COMPOUND) ? list : null;
    }
}
