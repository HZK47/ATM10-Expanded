# AE2 Spatial Anchor ticket hold

**Requirements:** CHUNK-01 (inventory and close free native loaders), CHUNK-04 (no loader outside the global budget), CHUNK-05 (no stale tickets after restart), CHUNK-06 (alternate loaders cannot bypass the budget).

**Status:** The hold compiles, passes static checks and passes a detached fixture. It has not been run in Minecraft.

## Why

The AE2 19.2.19 Spatial Anchor keeps its grid's chunks loaded and ticking. It uses NeoForge controller `ae2:default` with `forceTicks=true` and has no native switch. Its only cost is AE power: an idle draw of 80 + n(n+1)/2 AE/t. The anchor sits outside the paid Stabilizer budget. Integrated.208 classified it as `UNMANAGED_OPEN`.

## What it changes

Companion `atmxae2anchorhold` 0.1.0 is one dedicated-server mixin on `appeng.server.services.ChunkLoadingService`:

| Hook | Effect |
| --- | --- |
| `forceChunk(ServerLevel,BlockPos,ChunkPos)Z` HEAD | Returns `false`. This is the only ticket add. `SpatialAnchorBlockEntity.force` records a chunk and raises its idle draw only when the add returns true, so the anchor records nothing and draws only its base 80 AE/t. |
| `validateTickets(ServerLevel,TicketHelper)V` HEAD | Retires every saved owner in the `ae2:default` partition, then cancels. The native validator keeps the tickets of every anchor that still exists, and it loads each anchor's block entity to check. NeoForge runs this before it reattaches saved tickets. |

The hook does not touch `releaseChunk`, anchor removal, the overlay, recipes, the AE2 configuration or the random-tick mixin. `ChunkLoadState.forceChunk` and `releaseChunk` (legacy vanilla `setChunkForced`) have no callers in this JAR. The builder checks this. `isForceLoaded` only feeds AE2's random-tick mixin, and that mixin acts only on chunks that are already loaded.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/appliedenergistics2-19.2.19.jar` | `7db959595ca8734acccac51c963567460e7db9f31b145b23dea72778b692777b` |
| NeoForge 21.1.266 universal, server, and MC 1.21.1 srg and extra (profile `testing/release-server-0.1.0-dev.integrated.21`) | pinned in `../hold_build.py` |
| Integrated.210 base, stellar, mobility and skyfall client/server/lock | checked against `reference/audits/integrated-development-candidate-210*.json` |

## Build

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/part-a/ae2-spatial-anchor-ticket-hold/build.py

The script writes `testing/claude-native-chunk-provider-closure-a/ae2-spatial-anchor-ticket-hold/atmx-ae2-spatial-anchor-ticket-hold-0.1.0.jar` and `verification.json`. Both are frozen: a rebuild must reproduce them byte for byte.

## Verified (implementation evidence)

- The provider, platform and all four Integrated.210 locks match their pins, and the hold is not already selected.
- javap: there is one ticking add and one release. The validator keeps present anchors. The anchor records a chunk only after a successful add. The legacy state has no callers.
- The compiled mixin has 2 strict (`require=1`, `allow=1`) cancellable HEAD injectors.
- Detached fixture: the real AE2 service owns `ae2:default` and is its own callback. With the hold's retire callback, real `ForcedChunkManager.reinstatePersistentChunks(null, …)` returns without touching a level. The block and entity owners are gone, and a second save and restore replays nothing. Foreign controllers, vanilla `/forceload` and other dimensions are unchanged.

## Not verified (runtime)

- Mixin application in a real dedicated server.
- An anchor placed after install loads nothing, shows zero chunks and draws 80 AE/t.
- A pre-install anchor world restarts with no `ae2:default` tickets.
- Releasing an anchor in a world that loaded before install.

Each needs a launch, and launches are currently held.

## Rollback

Stop the server and remove the companion JAR. Saved data is unchanged except that `ae2:default` tickets retired at startup are not restored. An anchor re-forces its grid chunks the next time its grid recalculates (`cleanUp`) while it is loaded.
