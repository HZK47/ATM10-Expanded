# AE2 Spatial Anchor ticket hold

**Requirements:** CHUNK-03, CHUNK-04, CHUNK-05 and CHUNK-06.

**Status:** Implementation evidence only. The hold compiles, passes the static bytecode checks and passes a detached Java fixture. It has never been loaded in Minecraft.

## Why

Dedicated servers in this pack use a central artificial activity budget. In AE2 19.2.19, the Spatial Anchor force-loads chunks through its own NeoForge ticket controller, `ae2:default`. The tickets are ticking block tickets with `forceTicks=true`. The anchor's only cost is grid idle power (`80 + n(n+1)/2` AE/t for `n` chunks), and nothing in the budget meters it.

## What it changes

Companion `atmxae2anchorhold` 0.1.0 is one dedicated-server mixin on `appeng.server.services.ChunkLoadingService` with two strict injectors (`require=1`, `allow=1`, `remap=false`, explicit descriptors):

1. `forceChunk(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;Lnet/minecraft/world/level/ChunkPos;)Z`, HEAD, cancellable. It calls `setReturnValue(false)`. This is the service's only ticket add, and its only caller is `SpatialAnchorBlockEntity.force(ChunkPos)`. The anchor adds the chunk to its set and calls `updatePowerConsumption` only when the add returns `true`. A refused add therefore records no chunk and charges no chunk-loading power.
2. `validateTickets(Lnet/minecraft/server/level/ServerLevel;Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V`, HEAD, cancellable. It calls `SpatialAnchorTicketRetirement.retire(tickets)`, which removes every block owner and every entity owner in the `ae2:default` partition, and then cancels. The native validator would instead keep the tickets of every anchor that still exists, calling `getBlockEntity` and then `registerChunk`.

Left native:
- `releaseChunk`.
- The anchor GUI, overlay and setting changes.
- AE2's `ChunkMapMixin`, which reads the legacy `ChunkLoadState` for spawning and random ticks.
- The legacy `ChunkLoadState.forceChunk`, `releaseChunk` and `releaseAll` (vanilla `setChunkForced`). The builder asserts they have no callers.
- `GameTestPlotAdapter` (`setChunkForced`), which is used only by the GameTest framework.

The anchor block remains craftable and placeable. It simply loads nothing.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/appliedenergistics2-19.2.19.jar` (modId `ae2`, 19.2.19) | `7db959595ca8734acccac51c963567460e7db9f31b145b23dea72778b692777b` |
| Four Integrated.209 client and server pairs, their locks, the budget coordinator and the NeoForge 21.1.266 platform | pinned in `../common/closure_build.py` |

## Build

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/ae2-spatial-anchor-hold/build.py

The builder writes `testing/claude-native-chunk-provider-closure/ae2-spatial-anchor-hold/atmx-ae2-spatial-anchor-hold-0.1.0.jar` and `verification.json`. The JAR contains only the mods.toml, the mixin config, the mixin and the retirement helper. The fixture class is excluded.

## Verified statically (javap)

- The AE2 metadata and `AppEng.MOD_ID = "ae2"`. The service constructor builds `TicketController(makeId("default"), this)`.
- The only provider class that calls `TicketController.forceChunk` is `ChunkLoadingService`. It makes two calls: the add (`true,true`) and the release (`false,true`).
- `ChunkLoadingService.forceChunk` has one caller: `SpatialAnchorBlockEntity.force`.
- In `force`, the add's result guards `Set.add`, which in turn guards `updatePowerConsumption`. That method holds the only `setIdlePowerUsage` call, with base `80`. It is called only from `force`, `release` and `registerChunk`. `registerChunk` is called only from the native validator lambda.
- The native validator uses `getBlockTickets`, `forEach`, `getBlockEntity`, `registerChunk` and `removeAllTickets(BlockPos)`. The service never reads entity tickets.
- The legacy `ChunkLoadState` mutators have no callers.
- NeoForge `reinstatePersistentChunks` runs the `gatherTicketsById`, validator and reattach steps in that order. `TicketHelper.removeAllTickets` edits only the saved trackers and marks them dirty.
- The compiled mixin has 2 strict cancellable HEAD injectors with full descriptors, `remap=false`, `setReturnValue`, `cancel`, and a delegation to the helper.

## Verified detached (real AE2 and NeoForge classes, no Minecraft)

- The real `ChunkLoadingService` singleton owns `ae2:default` with itself as the callback.
- The compiled `forceChunk` handler cancels with the return value `false`.
- Without the hold, the native validator dereferences the level for a saved anchor.
- With the compiled validator handler registered, the real `ForcedChunkManager.reinstatePersistentChunks(null, …)` retires ticking and non-ticking block owners and an entity owner before reattachment. With a null level, any surviving ticket would throw.
- A second save, load and restart replays nothing.
- A foreign controller's block and entity tickets, vanilla `/forceload` and another dimension are all retained.

PASS line: `PASS compiled AE2 anchor add refusal, ae2:default retirement before reattach, repeat restart and owner isolation`

## Not verified (needs a Minecraft run)

- Mixin application on the dedicated server, including that the target and descriptors still resolve with AE2's own mixins present.
- In-world anchor behavior: it shows zero loaded chunks, its idle draw stays at the default, and its overlay is empty.
- First start of a world with pre-existing anchor tickets: they are retired and the chunks unload.
- How the anchor GUI or players react to a permanently refused add.

## Install, migration and rollback

Install the JAR on a **stopped** dedicated server. It is a server-only mod, so clients need nothing. The adapter adds no persistent data.

**Migration.** At the first start with the hold, the held validator retires every saved `ae2:default` ticket before NeoForge reattaches it, so existing anchors stop loading. Anchors keep no chunk records, because the native `registerChunk` replay is skipped.

**Ticking while held.** The anchor grid-ticks with `TickingRequest(20, 20)`. Its `cleanUp` calls `force` for each grid chunk it does not hold, and those calls are refused. Because the online anchor returns `SLEEP`, this repeats only when the anchor is woken: on its first tick, on node state changes and on chunk removal. It is not a per-tick loop.

**Rollback.** Stop the server and remove the JAR. Retired tickets are not restored from saved data. The native `cleanUp` on an anchor's first grid tick calls `force` for every chunk of its grid, so an anchor re-acquires its tickets once its own chunk is loaded and its grid has booted. An anchor sitting in an unloaded chunk stays inactive until that chunk is loaded, for example by a player visit, or until the anchor is broken and replaced.
