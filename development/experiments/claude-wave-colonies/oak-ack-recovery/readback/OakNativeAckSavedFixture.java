package dev.atmx.colonyrequest;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.UUID;
import java.util.function.Consumer;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.StringTag;
import net.minecraft.nbt.Tag;

public final class OakNativeAckSavedFixture {
    private static final int COLONY = 17;
    private static final BlockPos POSTBOX = new BlockPos(-79, 67, 128);
    private static final BlockPos OTHER_POSTBOX = new BlockPos(-15, 67, 128);
    private static final UUID REQUEST = new UUID(1, 2);
    private static final UUID RESOLVER = new UUID(3, 4);
    private static final UUID REQUEST_STORE = new UUID(5, 6);
    private static final UUID ASSIGNMENT_STORE = new UUID(7, 8);
    private static final UUID RESOLVER_STORE = new UUID(9, 10);
    private static final UUID OTHER_REQUEST = new UUID(11, 12);
    private static final UUID OTHER_RESOLVER = new UUID(13, 14);
    private static final CompoundTag EXPECTED = witness();

    public static void main(String[] args) throws IOException {
        var nativeImage = snapshot();
        var copy = nativeImage.copy();
        check(matches(nativeImage), "exact publication witness and closed request");
        check(nativeImage.equals(copy), "readback must not mutate the caller's image");
        var bytes = new ByteArrayOutputStream();
        NbtIo.writeCompressed(nativeImage, bytes);
        var reload = NbtIo.readCompressed(new ByteArrayInputStream(bytes.toByteArray()), NbtAccounter.create(1024 * 1024));
        check(matches(reload), "same proof after the actual compressed NBT round trip");

        reject("wrong DataVersion", root -> root.putInt("DataVersion", 3956));
        reject("wrong native colony file dimension", root -> colony(root).putString("dimension", "minecraft:the_nether"));
        reject("duplicate native colony ID", root -> colonies(root).add(colony(root).copy()));
        reject("missing selected colony", root -> colonies(root).remove(0));
        reject("duplicate building at the target", root -> buildings(colony(root)).add(building(POSTBOX)));
        reject("copied acknowledgment at a second site", root -> {
            var duplicate = building(OTHER_POSTBOX);
            duplicate.put(OakNativeAckSaved.ACK_KEY, EXPECTED.copy());
            buildings(colony(root)).add(duplicate);
        });
        reject("copied acknowledgment in a different colony", root ->
            buildings(colonies(root).getCompound(1)).getCompound(0).put(OakNativeAckSaved.ACK_KEY, EXPECTED.copy()));
        reject("incorrect witness", root -> savedPostbox(root).getCompound(OakNativeAckSaved.ACK_KEY).putInt("count", 4));
        reject("additional witness field", root -> savedPostbox(root).getCompound(OakNativeAckSaved.ACK_KEY).putInt("extra", 1));
        reject("missing marker", root -> savedPostbox(root).remove(OakNativeAckSaved.ACK_KEY));
        reject("malformed marker", root -> savedPostbox(root).putString(OakNativeAckSaved.ACK_KEY, "wrong"));
        reject("wrong native building type", root -> savedPostbox(root).putString("type", "minecolonies:builder"));
        reject("wrong native location field type", root -> savedPostbox(root).getCompound("location").putLong("x", -79));

        reject("live request identity", root -> identities(root).add(requestRow(REQUEST, REQUEST)));
        reject("request identity hidden under a different row token", root ->
            identities(root).add(requestRow(new UUID(15, 16), REQUEST)));
        reject("unexpected resolver still assigned", root -> assignments(root).add(assignment(OTHER_RESOLVER, REQUEST)));
        reject("matching player resolver mirror still retains the request", root -> mirror(root).add(token(REQUEST)));
        reject("unknown player resolver", root -> manager(root).put("PlayerRequestResolverId", token(OTHER_RESOLVER)));
        reject("missing resolver identity", root -> resolvers(root).remove(0));
        reject("duplicate matching resolver identity", root -> resolvers(root).add(resolvers(root).getCompound(0).copy()));
        reject("resolver mirror is not the native player type", root -> resolvers(root).getCompound(0).getCompound("Resolver").putShort("NType", (short) 23));
        reject("different resolver mirror inner token", root ->
            resolvers(root).getCompound(0).getCompound("Resolver").getCompound("Data").put("Token", token(OTHER_RESOLVER)));
        reject("missing Requests mirror", root -> resolvers(root).getCompound(0).getCompound("Resolver").getCompound("Data").remove("Requests"));
        reject("malformed Requests list", root -> resolvers(root).getCompound(0).getCompound("Resolver").getCompound("Data")
            .put("Requests", list(StringTag.valueOf("broken"))));
        reject("missing native assignment store", root -> stores(root).remove(1));
        reject("missing native request store", root -> stores(root).remove(0));
        reject("duplicate native store", root -> stores(root).add(stores(root).getCompound(0).copy()));
        reject("wrong native store envelope type", root -> stores(root).getCompound(0).getCompound("Value").putInt("NType", 32));
        reject("native store ID does not match its inner token", root ->
            stores(root).getCompound(0).getCompound("Value").getCompound("Data").put("Token", token(RESOLVER_STORE)));

        check(!OakNativeAckSaved.matches(nativeImage, COLONY, POSTBOX, REQUEST, RESOLVER, new CompoundTag()),
            "empty caller witness");
        check(!OakNativeAckSaved.matches(nativeImage, COLONY, POSTBOX, REQUEST, OTHER_RESOLVER, EXPECTED),
            "caller resolver identity must match the canonical player resolver");
        check(!OakNativeAckSaved.matches(null, COLONY, POSTBOX, REQUEST, RESOLVER, EXPECTED), "absent image");
        System.out.println("PASS compressed native-shaped Oak acknowledgment, exact witness, and closed request stores");
        openState();
        System.out.println("PASS interrupted acknowledgment: exact saved open request, single player-resolver owner, no witness");
    }

    /** Saved evidence for retrying only the native acknowledgment after an interruption at ACK_INTENT. */
    private static void openState() throws IOException {
        var openImage = openSnapshot();
        var copy = openImage.copy();
        check(open(openImage), "exact saved open request without the witness");
        check(openImage.equals(copy), "open readback must not mutate the caller's image");
        var bytes = new ByteArrayOutputStream();
        NbtIo.writeCompressed(openImage, bytes);
        check(open(NbtIo.readCompressed(new ByteArrayInputStream(bytes.toByteArray()), NbtAccounter.create(1024 * 1024))),
            "same open proof after the actual compressed NBT round trip");
        var olderWitness = openSnapshot();
        var previous = EXPECTED.copy();
        previous.putUUID("request", OTHER_REQUEST);
        savedPostbox(olderWitness).put(OakNativeAckSaved.ACK_KEY, previous);
        check(open(olderWitness), "an older payment's witness on the same PostBox is not this acknowledgment");

        check(!matches(openImage), "an open request is never accepted as a saved closure");
        check(!open(snapshot()), "a saved closure is never accepted as an open request");

        rejectOpen("this payment's witness already saved", root -> savedPostbox(root).put(OakNativeAckSaved.ACK_KEY, EXPECTED.copy()));
        rejectOpen("this payment's witness saved at another site", root -> {
            var duplicate = building(OTHER_POSTBOX);
            duplicate.put(OakNativeAckSaved.ACK_KEY, EXPECTED.copy());
            buildings(colony(root)).add(duplicate);
        });
        rejectOpen("this payment's witness saved in another colony", root ->
            buildings(colonies(root).getCompound(1)).getCompound(0).put(OakNativeAckSaved.ACK_KEY, EXPECTED.copy()));
        rejectOpen("malformed witness marker", root -> savedPostbox(root).putString(OakNativeAckSaved.ACK_KEY, "wrong"));
        rejectOpen("wrong DataVersion", root -> root.putInt("DataVersion", 3956));
        rejectOpen("selected colony outside the Overworld", root -> colony(root).putString("dimension", "minecraft:the_nether"));
        rejectOpen("missing PostBox", root -> buildings(colony(root)).remove(0));
        rejectOpen("wrong native building type", root -> savedPostbox(root).putString("type", "minecolonies:builder"));
        rejectOpen("duplicate building at the target", root -> buildings(colony(root)).add(building(POSTBOX)));

        rejectOpen("request already removed", root -> identities(root).remove(1));
        rejectOpen("request row hidden under a different inner token", root ->
            openRequest(root).put("Token", token(new UUID(15, 16))));
        for (int state : new int[] {0, 1, 2, 3, 5, 6, 7, 8, 9, 10, 11, 12}) {
            rejectOpen("saved request state " + state, root -> openRequest(root).putInt("State", state));
        }
        rejectOpen("missing request state", root -> openRequest(root).remove("State"));
        rejectOpen("request state of the wrong NBT type", root -> openRequest(root).putLong("State", 4));
        rejectOpen("request has a parent", root -> openRequest(root).put("Parent", token(OTHER_REQUEST)));
        rejectOpen("request has a result", root -> openRequest(root).put("Result", new CompoundTag()));
        rejectOpen("request has children", root -> openRequest(root).put("Children", list(token(OTHER_REQUEST))));
        rejectOpen("request has deliveries", root -> openRequest(root).put("Deliveries", list(new CompoundTag())));
        rejectOpen("missing children list", root -> openRequest(root).remove("Children"));
        rejectOpen("missing deliveries list", root -> openRequest(root).remove("Deliveries"));

        rejectOpen("assigned to a different resolver", root -> {
            assignments(root).remove(0);
            assignments(root).add(assignment(OTHER_RESOLVER, OTHER_REQUEST, REQUEST));
        });
        rejectOpen("not assigned to any resolver", root -> {
            assignments(root).remove(0);
            assignments(root).add(assignment(RESOLVER, OTHER_REQUEST));
        });
        rejectOpen("second owner also holds the request", root -> assignments(root).add(assignment(OTHER_RESOLVER, REQUEST)));
        rejectOpen("duplicate assignment entry", root ->
            assignments(root).getCompound(0).getList("List", Tag.TAG_COMPOUND).add(token(REQUEST)));
        rejectOpen("player resolver mirror lost the request", root -> {
            var data = resolvers(root).getCompound(0).getCompound("Resolver").getCompound("Data");
            data.put("Requests", list(token(OTHER_REQUEST)));
        });
        rejectOpen("player resolver mirror holds it twice", root -> mirror(root).add(token(REQUEST)));
        rejectOpen("unknown player resolver", root -> manager(root).put("PlayerRequestResolverId", token(OTHER_RESOLVER)));
        rejectOpen("missing native assignment store", root -> stores(root).remove(1));

        check(!OakNativeAckSaved.open(openImage, COLONY, POSTBOX, REQUEST, OTHER_RESOLVER, EXPECTED),
            "caller resolver identity must match the canonical player resolver");
        check(!OakNativeAckSaved.open(openImage, COLONY, POSTBOX, OTHER_REQUEST, RESOLVER, EXPECTED),
            "a different open request is not the paid request");
        check(!OakNativeAckSaved.open(openImage, COLONY, POSTBOX, REQUEST, RESOLVER, new CompoundTag()), "empty caller witness");
        check(!OakNativeAckSaved.open(null, COLONY, POSTBOX, REQUEST, RESOLVER, EXPECTED), "absent image");
    }

    private static void rejectOpen(String scenario, Consumer<CompoundTag> change) {
        var altered = openSnapshot();
        change.accept(altered);
        check(!open(altered), scenario);
    }

    private static boolean open(CompoundTag root) {
        return OakNativeAckSaved.open(root, COLONY, POSTBOX, REQUEST, RESOLVER, EXPECTED);
    }

    /** The same native image saved before the acknowledgment: no witness, the request open and assigned. */
    private static CompoundTag openSnapshot() {
        var image = snapshot();
        savedPostbox(image).remove(OakNativeAckSaved.ACK_KEY);
        var request = requestRow(REQUEST, REQUEST);
        var data = request.getCompound("Request").getCompound("Data");
        data.putInt("State", 4);
        data.put("Children", new ListTag());
        data.put("Deliveries", new ListTag());
        identities(image).add(request);
        assignments(image).getCompound(0).getList("List", Tag.TAG_COMPOUND).add(token(REQUEST));
        mirror(image).add(token(REQUEST));
        return image;
    }

    private static CompoundTag openRequest(CompoundTag root) {
        return identities(root).getCompound(1).getCompound("Request").getCompound("Data");
    }

    private static void reject(String scenario, Consumer<CompoundTag> change) {
        var altered = snapshot();
        change.accept(altered);
        check(!matches(altered), scenario);
    }

    private static boolean matches(CompoundTag root) {
        return OakNativeAckSaved.matches(root, COLONY, POSTBOX, REQUEST, RESOLVER, EXPECTED);
    }

    private static CompoundTag snapshot() {
        var image = new CompoundTag();
        image.putInt("DataVersion", 3955);
        var minecolonies = new CompoundTag();
        var record = colony(COLONY, POSTBOX);
        buildings(record).getCompound(0).put(OakNativeAckSaved.ACK_KEY, EXPECTED.copy());

        var manager = new CompoundTag();
        manager.put("PlayerRequestResolverId", token(RESOLVER));
        manager.put("RequestIdentitiesStoreId", token(REQUEST_STORE));
        manager.put("RequestResolverAssignmentsStoreId", token(ASSIGNMENT_STORE));
        manager.put("RequestResolverIdentitiesStoreId", token(RESOLVER_STORE));
        var playerData = new CompoundTag();
        playerData.put("Token", token(RESOLVER));
        playerData.put("Requests", list(token(OTHER_REQUEST)));
        var otherResolverData = new CompoundTag();
        otherResolverData.put("Token", token(OTHER_RESOLVER));
        var storeManager = new CompoundTag();
        storeManager.put("List", list(store(REQUEST_STORE, 32, list(requestRow(OTHER_REQUEST, OTHER_REQUEST))),
            store(ASSIGNMENT_STORE, 35, list(assignment(RESOLVER, OTHER_REQUEST))),
            store(RESOLVER_STORE, 33, list(row(RESOLVER, "Resolver", wrap(24, playerData)),
                row(OTHER_RESOLVER, "Resolver", wrap(17, otherResolverData))))));
        manager.put("DataStores", wrap(40, storeManager));
        record.put("requestManager", manager);
        minecolonies.put("colonies", list(record, colony(19, OTHER_POSTBOX)));
        var data = new CompoundTag();
        data.put("minecolonies", minecolonies);
        image.put("data", data);
        return image;
    }

    private static CompoundTag witness() {
        var tag = new CompoundTag();
        tag.putInt("schema", 1);
        tag.putUUID("witness", new UUID(31, 32));
        tag.putUUID("request", REQUEST);
        tag.putUUID("owner", new UUID(33, 34));
        tag.putUUID("team", new UUID(35, 36));
        tag.putUUID("requester", new UUID(37, 38));
        tag.putUUID("resolver", RESOLVER);
        tag.putInt("colony", COLONY);
        tag.putString("dimension", "minecraft:overworld");
        tag.putLong("postbox", POSTBOX.asLong());
        tag.putLong("payer", POSTBOX.offset(1, 0, 0).asLong());
        tag.putString("item", "minecraft:oak_planks");
        tag.putInt("count", 3);
        return tag;
    }

    private static CompoundTag colony(int id, BlockPos pos) {
        var colony = new CompoundTag();
        colony.putInt("id", id);
        colony.putString("dimension", "minecraft:overworld");
        var buildings = new CompoundTag();
        buildings.put("buildings", list(building(pos)));
        colony.put("buildingManager", buildings);
        return colony;
    }

    private static CompoundTag building(BlockPos block) {
        var tag = new CompoundTag();
        tag.putString("type", "minecolonies:postbox");
        var pos = new CompoundTag();
        pos.putInt("x", block.getX());
        pos.putInt("y", block.getY());
        pos.putInt("z", block.getZ());
        tag.put("location", pos);
        return tag;
    }

    private static CompoundTag requestRow(UUID key, UUID internal) {
        var request = new CompoundTag();
        request.put("Token", token(internal));
        return row(key, "Request", wrap(5, request));
    }

    private static CompoundTag assignment(UUID owner, UUID... requests) {
        var tokens = new ListTag();
        for (var request : requests) tokens.add(token(request));
        return row(owner, "List", tokens);
    }

    private static CompoundTag store(UUID id, int type, ListTag rows) {
        return row(id, "Value", wrap(type, row(id, "List", rows)));
    }

    private static CompoundTag row(UUID id, String field, Tag value) {
        var row = new CompoundTag();
        row.put("Token", token(id));
        row.put(field, value);
        return row;
    }

    private static CompoundTag token(UUID id) {
        var nativeUuid = new CompoundTag();
        nativeUuid.putLong("Id_MSB", id.getMostSignificantBits());
        nativeUuid.putLong("Id_LSB", id.getLeastSignificantBits());
        return wrap(0, nativeUuid);
    }

    private static CompoundTag wrap(int type, CompoundTag body) {
        var tag = new CompoundTag();
        tag.putShort("NType", (short) type);
        tag.put("Data", body);
        return tag;
    }

    private static ListTag list(Tag... elements) {
        var list = new ListTag();
        for (var element : elements) list.add(element);
        return list;
    }

    private static ListTag colonies(CompoundTag root) {
        return root.getCompound("data").getCompound("minecolonies").getList("colonies", Tag.TAG_COMPOUND);
    }

    private static CompoundTag colony(CompoundTag root) { return colonies(root).getCompound(0); }

    private static ListTag buildings(CompoundTag colony) {
        return colony.getCompound("buildingManager").getList("buildings", Tag.TAG_COMPOUND);
    }

    private static CompoundTag savedPostbox(CompoundTag root) { return buildings(colony(root)).getCompound(0); }

    private static CompoundTag manager(CompoundTag root) { return colony(root).getCompound("requestManager"); }

    private static ListTag stores(CompoundTag root) {
        return manager(root).getCompound("DataStores").getCompound("Data").getList("List", Tag.TAG_COMPOUND);
    }

    private static ListTag store(CompoundTag root, int index) {
        return stores(root).getCompound(index).getCompound("Value").getCompound("Data").getList("List", Tag.TAG_COMPOUND);
    }

    private static ListTag identities(CompoundTag root) { return store(root, 0); }
    private static ListTag assignments(CompoundTag root) { return store(root, 1); }
    private static ListTag resolvers(CompoundTag root) { return store(root, 2); }

    private static ListTag mirror(CompoundTag root) {
        return resolvers(root).getCompound(0).getCompound("Resolver").getCompound("Data").getList("Requests", Tag.TAG_COMPOUND);
    }

    private static void check(boolean pass, String scenario) {
        if (!pass) throw new AssertionError(scenario);
    }
}
