"""Exact source edit for interrupted Oak Planks acknowledgment recovery (settlement 0.1.16).

Applied to ColonyPaidDelivery after the draft's unchanged `source_edits.settlement`. The draft holds an Oak receipt
at ACK_INTENT forever when the native request is open again after an interruption. This edit lets verify-delivery
retry only the native acknowledgment after positive saved evidence. It never inserts or extracts stock, never
advances the receipt and never touches the claim journal. check_recovery_bytecode.py enforces that.
"""


def replace(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Expected one source match for {old[:90]!r}")
    return source.replace(old, new)


RECOVERY = '''    /**
     * Interrupted acknowledgment. The receipt is at ACK_INTENT but the live native request is still the exact open,
     * assigned original (for example after a stop before MineColonies saved the RESOLVED state). This retries only
     * the native acknowledgment, after two positive saved proofs:
     * the saved colony file still holds that exact request open, owned only by the player resolver, with no witness,
     * and a fresh native Postbox chunk save still holds the paid stock and its publication marker.
     * The receipt stays at ACK_INTENT. A later verify-delivery confirms the saved closure and records DELIVERED.
     * Missing or contradictory evidence leaves the receipt held.
     */
    private static int recoverOakAcknowledgment(CommandSourceStack source, ServerLevel level, Payment pay)
            throws IOException {
        var chunk = knownChunk(level, pay.postbox());
        var publication = currentPublication(source, pay, chunk);
        if (publication == null || !OakNativeAck.awaitingRetry(level, publication.postbox(), pay)
                || !(level.getChunkSource().chunkMap.chunkScanner() instanceof SavedChunkReader disk)) {
            return fail(source, "The original Oak Planks acknowledgment is unavailable. The receipt is held.");
        }
        int expectedStock = publicationCount(publication.tile().getPersistentData(), pay);
        if (expectedStock < pay.count() || !holdsPaidStock(publication, pay, expectedStock)) {
            return fail(source, "The paid Oak Planks are not in the native Postbox. The receipt is held.");
        }
        if (!startCheckpoint(level)) {
            return fail(source, "This server is completing another delivery checkpoint. Try again shortly.");
        }
        boolean queued = false;
        try {
            var snapshot = ChunkSerializer.write(level, chunk);
            Predicate<CompoundTag> stockProof = saved -> hasPublication(saved, pay, publication, expectedStock,
                level.registryAccess());
            if (!stockProof.test(snapshot)) {
                throw new IOException("The native Postbox snapshot did not contain the paid stock and marker.");
            }
            var savedOpen = OakNativeAck.checkSavedOpen(level, pay);
            var savedStock = readSaved(level, chunk, disk, snapshot, stockProof);
            var evidence = savedStock.thenCombine(savedOpen,
                (stock, open) -> Boolean.TRUE.equals(stock) && Boolean.TRUE.equals(open));
            queued = observe(source, level, pay, Phase.ACK_INTENT, evidence, (file, entry) -> {
                var current = currentPublication(source, pay, knownChunk(level, pay.postbox()));
                if (current == null || current.tile() != publication.tile() || current.postbox() != publication.postbox()
                        || current.request() != publication.request()
                        || !OakNativeAck.awaitingRetry(level, current.postbox(), pay)
                        || publicationCount(current.tile().getPersistentData(), pay) != expectedStock
                        || !holdsPaidStock(current, pay, expectedStock)) {
                    fail(source, "The native Oak Planks request or stock changed during recovery. The receipt is held.");
                    return;
                }
                current.postbox().getColony().getRequestManager()
                    .updateRequestState(new StandardToken(pay.request()), RequestState.RESOLVED);
                if (!OakNativeAck.recordCompletion(level, current.postbox(), pay)) {
                    fail(source, "The retried native Oak Planks acknowledgment is held for review.");
                    return;
                }
                success(source, "Saved open request and paid stock confirmed. The native acknowledgment was retried. "
                    + "Use verify-delivery after MineColonies saves.");
            });
            return success(source, "Checking the saved open request and paid Postbox stock.");
        } finally {
            if (!queued) CHECKPOINT_ACTIVE.set(false);
        }
    }

    private static boolean holdsPaidStock(Publication publication, Payment pay, int expectedStock) {
        var inventory = publication.tile().getInventory();
        return inventory != null && inventory.getSlots() <= MAX_SAVED_SLOTS
            && countStock(inventory, new ItemStack(material(pay.route()).item)) >= expectedStock;
    }

    private static boolean currentOakCompletion('''


def recovery(source):
    source = replace(source, """        if (pay.route() != Route.OAK_PLANKS_CHEST || !currentOakCompletion(source, level, pay)) {
            return fail(source, "The original Oak Planks acknowledgment is unavailable. The receipt is held.");
        }""", """        if (pay.route() != Route.OAK_PLANKS_CHEST) {
            return fail(source, "The original Oak Planks acknowledgment is unavailable. The receipt is held.");
        }
        if (!currentOakCompletion(source, level, pay)) {
            return recoverOakAcknowledgment(source, level, pay);
        }""")
    return replace(source, "    private static boolean currentOakCompletion(", RECOVERY)
