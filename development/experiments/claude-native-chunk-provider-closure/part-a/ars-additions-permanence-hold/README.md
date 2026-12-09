# Ars Additions Ritual of Arcane Permanence hold

**Requirements:** CHUNK-01, CHUNK-02 (do not charge for capability not provided), CHUNK-04, CHUNK-05 and CHUNK-06.

**Status:** The hold compiles, passes static checks and passes a detached fixture. It has not been run in Minecraft.

## Why

In Ars Additions 1.21.1-21.3.0, the Ritual of Arcane Permanence force-loads ticking chunks around a brazier (controller `ars_additions:chunk_loading`, `forceTicks=true`) while its owner is online, and charges Source for it. This happens outside the global budget. Integrated.208 classified it as `OWNER_ONLINE_BOUNDED_OPEN`.

## What it changes

Companion `atmxarspermhold` 0.1.0 has two dedicated-server mixins.

**`ChunkLoadingDataHold`** on `ChunkLoadingData`:

| Hook | Effect |
| --- | --- |
| `updateChunk(ServerLevel,UUID,ChunkPos,Z)Z` HEAD, add set to `false` | Ritual ticks and status changes take the native false branch: the ledger entry and its ticket are both removed. The ledger stays consistent with the tickets that actually exist. |
| `loadChunks(MinecraftServer,UUID,Z)V` HEAD, add set to `false` | Owner-login replay only releases. |
| Redirect of the single `forceChunk` in `validateTickets` | The version-0 migration add returns `false` without being called. The native migration's vanilla `setChunkForced(false)` release still runs. |
| `validateTickets` RETURN (one return) | Retires every saved owner that the native validator kept because the ledger still lists it. This runs before NeoForge reattaches saved tickets. |

**`PermanenceRitualHold`** on `RitualChunkLoading`:

| Hook | Effect |
| --- | --- |
| `canStart(Player)Z` HEAD | Returns `false`, so no new ritual starts and no Source is taken. |
| `tick()V` HEAD | Calls `setFinished()` and cancels. On its next tick, `RitualBrazierTile` sees `isDone` before it takes Source and runs the native `onEnd`. That releases the ritual's chunks and clears its ledger entries. A ritual that is waiting on Source pays once more before it ends. |

**Deviation from the notebook design.** The notebook proposed redirecting all three `forceChunk` calls. This hold forces the add flag of `updateChunk` and `loadChunks` instead, so the saved ledger never claims chunks that have no ticket. The `/ars-chunks` command lists the ledger, so a stale entry would misreport.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/ars_additions-1.21.1-21.3.0.jar` | `e634a3f0c39cd38007608cce1974a7c9bbad7d8202bfb6c75f17c2901f362c9b` |
| `downloads/ServerFiles-8.6/mods/ars_nouveau-1.21.1-5.13.5.jar` (the `AbstractRitual` and brazier order) | `f2cf7ea99cf4cb3db1aa4e02c9ef3cdc8aff6ee65eb992f7b560e99741c0b904` |
| Platform and the four Integrated.210 locks (both mods pinned in each) | as in `../hold_build.py` |

## Build

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/part-a/ars-additions-permanence-hold/build.py

The script writes `testing/claude-native-chunk-provider-closure-a/ars-additions-permanence-hold/atmx-ars-additions-permanence-hold-0.1.0.jar` and `verification.json`.

## Verified (implementation evidence)

- The pins and all four locks match.
- javap: `ChunkLoadingData` is the only ticket class, with three adds. The two flag adds take their argument, and the migration add is a constant `true`. There is one vanilla release, and the validator has a single return and keeps ledger owners. The ledger's add and remove branches are in place. Only the ritual, the events class and the data class mention the entry points. The ritual's `onEnd` releases. The brazier checks `isDone` and calls `onEnd` before it takes Source and before `tryTick`.
- The compiled mixins have 4 + 2 strict selectors.
- Detached fixture: the compiled static handlers were called directly. Both flag handlers return `false`. The migration redirect returns `false` with a null controller and null level, so it never reaches NeoForge. The RETURN handler, used as the controller callback through real `reinstatePersistentChunks(null, …)`, retires all owners. Repeat restarts, foreign controllers, vanilla `/forceload` and other dimensions all behave correctly.

## Not verified (runtime)

- Mixin application.
- A ritual cannot start, and the player sees how that is reported.
- A ritual running at install ends, releases and stops taking Source.
- Login and logout replay.
- Restart with an existing ledger.
- The instance handlers (`canStart` and `tick`) are checked only by annotation and bytecode inspection.

## Rollback

Stop the server and remove the JAR. Ledger entries that were cleared and rituals that ended are not restored. Players restart the ritual at a brazier.
