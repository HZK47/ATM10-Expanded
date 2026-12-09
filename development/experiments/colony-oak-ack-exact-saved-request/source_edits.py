"""Exact source edits to bind Oak recovery to the native saved request envelope."""


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one exact source anchor: {old[:100]!r}")
    return text.replace(old, new)


def delivery(text):
    text = replace(text, """            var snapshot = ChunkSerializer.write(level, chunk);
            Predicate<CompoundTag> stockProof = saved -> hasPublication(saved, pay, publication, expectedStock,
                level.registryAccess());
            if (!stockProof.test(snapshot)) {
                throw new IOException("The native Postbox snapshot did not contain the paid stock and marker.");
            }
            var savedOpen = OakNativeAck.checkSavedOpen(level, pay);
            var savedStock = readSaved(level, chunk, disk, snapshot, stockProof);""",
        """            Predicate<CompoundTag> stockProof = saved -> hasPublication(saved, pay, publication, expectedStock,
                level.registryAccess());
            var savedOpen = OakNativeAck.checkSavedOpen(level, pay, publication.request());
            // ACK_INTENT follows a verified publication. Confirm its existing region record
            // without serializing or submitting another chunk snapshot.
            var savedStock = readSaved(level, chunk, disk, null, stockProof);""")
    return replace(text,
        "     * and a fresh native Postbox chunk save still holds the paid stock and its publication marker.",
        "     * and the already saved Postbox chunk still holds the paid stock and its publication marker.")


def native_ack(text):
    text = replace(text, "import com.minecolonies.api.colony.savedata.IServerColonySaveData;",
        """import com.minecolonies.api.colony.requestsystem.StandardFactoryController;
import com.minecolonies.api.colony.requestsystem.request.IRequest;
import com.minecolonies.api.colony.savedata.IServerColonySaveData;""")
    return replace(text, """    /** The saved colony file still shows the exact request open, owned only by the player resolver, with no witness. */
    static CompletableFuture<Boolean> checkSavedOpen(ServerLevel level, Payment payment) throws IOException {
        var expected = witness(payment);
        return readColonyFile(level, saved -> OakNativeAckSaved.open(saved, payment.stone().colony(),
            payment.postbox(), payment.request(), payment.stone().resolver(), expected));
    }""",
        """    /** Compare the native serialized live leaf to its saved request envelope before a retry. */
    static CompletableFuture<Boolean> checkSavedOpen(ServerLevel level, Payment payment, IRequest<?> request)
            throws IOException {
        if (!level.getServer().isSameThread() || !level.dimension().equals(Level.OVERWORLD)) {
            return CompletableFuture.completedFuture(false);
        }
        // The identity store writes this same factory envelope under its Request key.
        // Capture it on the server thread after currentPublication verified the live leaf.
        var expectedRequest = StandardFactoryController.getInstance().serializeTag(level.registryAccess(), request);
        var expectedWitness = witness(payment);
        return readColonyFile(level, saved -> OakNativeAckSaved.open(saved, payment.stone().colony(),
            payment.postbox(), payment.request(), payment.stone().resolver(), expectedWitness, expectedRequest));
    }""")


def saved_ack(text):
    text = replace(text, """    public static boolean open(CompoundTag root, int colonyId, BlockPos postbox, UUID request,
                               UUID resolver, CompoundTag expectedWitness) {
        var selected = selectedColony(root, colonyId, postbox, request, resolver, expectedWitness, false);
        return selected != null && stillOpen(compound(selected, "requestManager"), request, resolver);
    }""",
        """    public static boolean open(CompoundTag root, int colonyId, BlockPos postbox, UUID request,
                               UUID resolver, CompoundTag expectedWitness, CompoundTag expectedRequest) {
        if (expectedRequest == null) return false;
        var selected = selectedColony(root, colonyId, postbox, request, resolver, expectedWitness, false);
        return selected != null && stillOpen(compound(selected, "requestManager"), request, resolver, expectedRequest);
    }""")
    return replace(text, """    private static boolean stillOpen(CompoundTag manager, UUID request, UUID resolver) {
        var stores = stores(manager, resolver);
        if (stores == null) return false;
        var saved = compound(compound(stores.requests().get(request), "Request"), "Data");
        if (saved == null || !saved.contains("State", Tag.TAG_INT) || saved.getInt("State") != IN_PROGRESS""",
        """    private static boolean stillOpen(CompoundTag manager, UUID request, UUID resolver, CompoundTag expectedRequest) {
        var stores = stores(manager, resolver);
        if (stores == null) return false;
        var envelope = compound(stores.requests().get(request), "Request");
        if (!expectedRequest.equals(envelope)) return false;
        var saved = compound(envelope, "Data");
        var requester = compound(saved, "Requester");
        var requested = compound(saved, "Requested");
        if (requester == null || requester.isEmpty() || requested == null || requested.isEmpty()
                || !saved.contains("State", Tag.TAG_INT) || saved.getInt("State") != IN_PROGRESS""")


def fixture(text):
    text = replace(text, "    private static final CompoundTag EXPECTED = witness();",
        """    private static final CompoundTag EXPECTED = witness();
    private static final CompoundTag EXPECTED_REQUEST = requestEnvelope();""")
    text = replace(text,
        '        rejectOpen("missing request state", root -> openRequest(root).remove("State"));',
        """        rejectOpen("missing saved requester", root -> openRequest(root).remove("Requester"));
        rejectOpen("non-compound saved requester", root -> openRequest(root).putString("Requester", "invalid"));
        rejectOpen("different saved requester under the same token", root ->
            openRequest(root).getCompound("Requester").getCompound("Data").put("Id", token(OTHER_RESOLVER)));
        rejectOpen("missing saved requested stock", root -> openRequest(root).remove("Requested"));
        rejectOpen("non-compound saved requested stock", root -> openRequest(root).putString("Requested", "invalid"));
        rejectOpen("different item under the same token", root ->
            openRequest(root).getCompound("Requested").getCompound("Stack").putString("id", "minecraft:spruce_planks"));
        rejectOpen("different stock count under the same token", root ->
            openRequest(root).getCompound("Requested").putInt("Count", 4));
        rejectOpen("different request factory under the same token", root ->
            identities(root).getCompound(1).getCompound("Request").putShort("NType", (short) 6));
        var malformed = openSnapshot();
        openRequest(malformed).remove("Requested");
        var malformedEnvelope = identities(malformed).getCompound(1).getCompound("Request").copy();
        check(!OakNativeAckSaved.open(malformed, COLONY, POSTBOX, REQUEST, RESOLVER, EXPECTED, malformedEnvelope),
            "even identical malformed inputs cannot establish a saved leaf proof");
        rejectOpen("missing request state", root -> openRequest(root).remove("State"));""")
    text = replace(text, """        var request = requestRow(REQUEST, REQUEST);
        var data = request.getCompound("Request").getCompound("Data");
        data.putInt("State", 4);
        data.put("Children", new ListTag());
        data.put("Deliveries", new ListTag());
        identities(image).add(request);""",
        """        identities(image).add(row(REQUEST, "Request", EXPECTED_REQUEST.copy()));""")
    text = replace(text, "    private static CompoundTag openRequest(CompoundTag root) {",
        """    /** A native-shaped StandardRequests.ItemStackRequest with the original PostBox leaf. */
    private static CompoundTag requestEnvelope() {
        var location = new CompoundTag();
        location.putLong("Pos", POSTBOX.asLong());
        location.putString("Dim", "minecraft:overworld");
        var requester = new CompoundTag();
        requester.put("Location", wrap(3, location));
        requester.put("Id", token(EXPECTED.getUUID("requester")));

        var stack = new CompoundTag();
        stack.putString("id", "minecraft:oak_planks");
        stack.putInt("count", 3);
        var requested = new CompoundTag();
        requested.put("Stack", stack);
        requested.putBoolean("MatchMeta", true);
        requested.putBoolean("MatchNBT", true);
        requested.putBoolean("BuildingRes", true);
        requested.putInt("Count", 3);
        requested.putInt("MinCount", 3);

        var request = new CompoundTag();
        request.put("Requester", wrap(14, requester));
        request.put("Token", token(REQUEST));
        request.putInt("State", 4);
        request.put("Requested", requested);
        request.put("Children", new ListTag());
        request.put("Deliveries", new ListTag());
        return wrap(5, request);
    }

    private static CompoundTag openRequest(CompoundTag root) {""")
    for old, new in (
        ("open(openImage, COLONY, POSTBOX, REQUEST, OTHER_RESOLVER, EXPECTED)", "open(openImage, COLONY, POSTBOX, REQUEST, OTHER_RESOLVER, EXPECTED, EXPECTED_REQUEST)"),
        ("open(openImage, COLONY, POSTBOX, OTHER_REQUEST, RESOLVER, EXPECTED)", "open(openImage, COLONY, POSTBOX, OTHER_REQUEST, RESOLVER, EXPECTED, EXPECTED_REQUEST)"),
        ("open(openImage, COLONY, POSTBOX, REQUEST, RESOLVER, new CompoundTag())", "open(openImage, COLONY, POSTBOX, REQUEST, RESOLVER, new CompoundTag(), EXPECTED_REQUEST)"),
        ("open(null, COLONY, POSTBOX, REQUEST, RESOLVER, EXPECTED)", "open(null, COLONY, POSTBOX, REQUEST, RESOLVER, EXPECTED, EXPECTED_REQUEST)"),
        ("open(root, COLONY, POSTBOX, REQUEST, RESOLVER, EXPECTED)", "open(root, COLONY, POSTBOX, REQUEST, RESOLVER, EXPECTED, EXPECTED_REQUEST)"),
    ):
        text = replace(text, old, new)
    return replace(text,
        "PASS interrupted acknowledgment: exact saved open request, single player-resolver owner, no witness",
        "PASS exact saved request envelope: same-token conflicts in requester, requested stock and factory are refused")
