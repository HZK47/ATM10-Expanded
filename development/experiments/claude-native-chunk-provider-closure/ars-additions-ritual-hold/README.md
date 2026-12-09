# Ars Additions Ritual of Arcane Permanence chunk hold

**Requirements:** CHUNK-03, CHUNK-04, CHUNK-05, CHUNK-06, and no charge for a capability that is not provided.

**Status:** Compiles, passes the javap static checks and the detached fixture. It has **not** been run in Minecraft.

## Why

In Ars Additions 1.21.1-21.3.0 the Ritual of Arcane Permanence (`ars_additions:ritual_chunk_loading`) force-loads
ticking chunks around its brazier through controller `ars_additions:chunk_loading`
(`ChunkLoadingData.TICKET_CONTROLLER`, `forceTicks=true`), outside the global chunk budget. It replays those tickets
at owner login, re-adds them on startup through its own validator, and charges Source for them while running.

## What it changes

Companion mod `atmxarsaddchunkhold` 0.1.0, one JAR `atmx-ars-additions-ritual-hold-0.1.0.jar`, Mixin package
`dev.atmx.arsaddchunkhold.mixin`, dedicated-server mixins only. Every annotation uses `remap=false`, an explicit
descriptor, `require=1` and `allow=1`. Logic lives in `dev.atmx.arsaddchunkhold.RitualChunkHold`.

**`ChunkLoadingDataMixin`** on `com.github.jarva.arsadditions.server.storage.ChunkLoadingData`:

| Hook | Effect |
| --- | --- |
| (a) `updateChunk(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;Lnet/minecraft/world/level/ChunkPos;Z)Z` HEAD, cancellable | `add=true` returns `false`: no ledger entry and no ticket. `add=false` runs the native release (ledger removal, then `forceChunk(..., false, true)`). |
| (b) `loadChunks(Lnet/minecraft/server/MinecraftServer;Ljava/util/UUID;Z)V` HEAD, cancellable | Login replay (`load=true`) is cancelled. Logout (`load=false`) still releases. |
| (c) `@Redirect` of the single `TicketController.forceChunk(ServerLevel,UUID,IIZZ)Z` in `validateTickets(ServerLevel,TicketHelper)V` | The version-0 migration add returns `false` without being called. The native vanilla `setChunkForced(x, z, false)` release before it, `version=1` and `setDirty()` still run. |
| (d) `validateTickets(...)V` RETURN (the method has one return) | `RitualChunkHold.retire` copies the partition keys and calls `removeAllTickets` for every remaining entity and block owner. That includes the owners the native validator keeps because the ledger still lists them. This runs before NeoForge reinstates saved tickets. |

**`RitualChunkLoadingMixin`** on `com.github.jarva.arsadditions.common.ritual.RitualChunkLoading`:

| Hook | Effect |
| --- | --- |
| (e) `canStart(Lnet/minecraft/world/entity/player/Player;)Z` HEAD, cancellable | On the server (`getWorld() != null && !isClientSide`) it returns `false`. `RitualBrazierTile.startRitual` then returns before `onStart`, so no Source request is made. |
| (f) `consumesSource()Z` HEAD, cancellable | Returns `false`. The brazier never takes Source for this ritual (`takeSourceMultipleWithParticles` is behind `consumesSource() && needsSourceNow()`). |
| (g) `tick()V` HEAD, cancellable | On the server it calls `setFinished()` and cancels. On its next tick `RitualBrazierTile` sees `isDone` first and runs the native `onEnd`, which releases the ritual's chunks and ledger entries. |

**Do not ship with `atmxarspermhold`** (`../part-a/ars-additions-permanence-hold`). It targets the same methods,
and two `@Redirect`s on the same call collide. `build.py` refuses to build if that mod is in any of the four locks.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/ars_additions-1.21.1-21.3.0.jar` | `e634a3f0c39cd38007608cce1974a7c9bbad7d8202bfb6c75f17c2901f362c9b` |
| `downloads/ServerFiles-8.6/mods/ars_nouveau-1.21.1-5.13.5.jar` (`AbstractRitual`, brazier, compile classpath) | `f2cf7ea99cf4cb3db1aa4e02c9ef3cdc8aff6ee65eb992f7b560e99741c0b904` |
| `downloads/ServerFiles-8.6/mods/geckolib-neoforge-1.21.1-4.9.3.jar` (fixture classpath only) | `20a1995e4074f387ff549e2c57ea79dd7d41ee83c6afb9dd6a6e840e592d1c47` |
| NeoForge 21.1.266 platform, the four Integrated.209 package pairs and their locks (all three mods pinned in each) | as in `../common/closure_build.py` |

`ars_nouveau` declares `version="${file.jarVersion}"`. FML 4.0.45 `ModFile` substitutes it from the manifest
`Implementation-Version: 5.13.5`, so the `[5.13.5]` range resolves. `build.py` checks both facts. The same range is
already used by `finite-source-reservoir` and `paid-source-withdrawal`. No runtime boot has confirmed it in this lane.

## Build

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/ars-additions-ritual-hold/build.py

The script writes `testing/claude-native-chunk-provider-closure/ars-additions-ritual-hold/atmx-ars-additions-ritual-hold-0.1.0.jar`
and `verification.json`.

## Verified (implementation evidence, no Minecraft)

- The pins, the four paired packages and locks match. Neither this mod nor `atmxarspermhold` is packaged.
- javap: `TICKET_CONTROLLER` is `ArsAdditions.prefix("chunk_loading")` with the `validateTickets` callback.
  `ChunkLoadingData` is the only class that calls `forceChunk`, three times. Static `updateChunk` writes the ledger
  before `forceChunk(add, true)`. `loadChunks` forwards its flag. `validateTickets` has exactly one `forceChunk`
  (`true, true`) after `setChunkForced(false)`, then `version`/`setDirty`, then keeps ledger owners, with a single
  return. Only the ritual, `ChunkLoadingEvents` (login and logout) and the data class call the entry points.
  For the ritual: `onEnd` → `setChunkLoaded(false)` → static `updateChunk`. `onStart` requests Source.
  `consumesSource` reads `chunkloading_has_cost`. In the brazier, `isDone` → `onEnd` comes before
  `consumesSource`/`needsSourceNow`/`takeSource`/`tryTick`, and `startRitual` checks `canStart` before `onStart`.
  For NeoForge: validators run before reinstatement, and `TicketHelper.removeAllTickets` mutates only the saved trackers.
- The compiled annotations (`javap -v`) have 4 + 3 strict selectors, the exact descriptors, HEAD/RETURN/INVOKE points
  and no `forceChunk` call of their own.
- Detached fixture (`PASS compiled add refusals, release pass-through, migration drop, partition retirement, owner isolation and server ritual finish`):
  - It calls the compiled static handlers directly. Add is refused with `false`. Release and logout pass. Login replay is cancelled. The migration redirect returns `false` with a null controller and level.
  - Real `ForcedChunkManager.reinstatePersistentChunks(null, …)` uses a validator model (native keep plus the compiled RETURN handler). It retires entity and block tickets of `ars_additions:chunk_loading`, including a kept ledger owner, and the result stays empty after another save, load and restart.
  - Foreign-controller tickets, vanilla `/forceload` and another dimension are retained.
  - It uses the real `RitualChunkLoading`. With no world it is unchanged. On a server level it becomes `isDone` and not running, and native `tryTick` returns. A client level is not treated as a server.

## Not verified (runtime)

- Mixin application on the dedicated server, and whether the hooks coexist with other mods' mixins on these classes.
- The player gets no message when a start is refused. `startRitual` returns silently, and the client may still show the
  ritual's Source tooltip, because the mixins are server-only.
- That a ritual already running at install ends on its next brazier tick and releases its ledger entries. Its brazier chunk
  must tick, so a brazier in an unloaded area ends only when a player comes near it.
- Login and logout replay and the restart behaviour against a real saved world.
- The instance handlers (e)–(g) are checked by annotation and bytecode inspection. The fixture calls their helpers, not the handlers.

### Placed tablets (finding, not fixed)

A Ritual of Arcane Permanence tablet already placed in a brazier cannot be recovered with native behaviour.
`RitualTablet.useOn` shrinks the stack when it calls `setRitual`. Placing another tablet replaces the ritual and
drops nothing. `RitualBrazierBlock.playerWillDestroy` returns the tablet and its consumed items only when the ritual
`!isRunning() && !isDone()` *after* `onDestroy()`. `RitualChunkLoading.onDestroy` calls `onEnd`, which sets
`isDone`, so the tablet is never returned (this is also native behaviour without this hold). An optional follow-up
would be a HEAD hook on `RitualChunkLoading.onDestroy()V` that cancels when the ritual is not started. The native
drop path would then return the tablet. Also consider hiding or removing the tablet recipe so players do not craft a
tablet that cannot start.

## Install (stopped world only)

Stop the server, back up the world, add the JAR to `mods/`, then start. Do not hot-swap.

## Migration on the first start

1. For each dimension, the native validator runs first. On a version-0 ledger it releases matching vanilla force-loads,
   skips the migration add, sets version 1 and marks the data dirty. It then drops owners not in the ledger.
   Hook (d) retires every remaining saved ticket of the partition before NeoForge reattaches anything.
2. Rituals that were running end on their next tick. The brazier runs the native `onEnd`, which removes their ledger
   entries (the ticket release is then a no-op).
3. Ledger entries whose ritual no longer ticks remain in `chunk_loading` data, with no tickets. They are released by native
   `onEnd` when that brazier next ticks. Until then, anything that lists the ledger still shows them.

## Rollback

Stop the server and remove the JAR. Retired tickets, finished rituals and cleared ledger entries are not restored.
Players would need a new tablet to restart the ritual. Native behaviour, including Source charging and login replay,
returns on the next start.
