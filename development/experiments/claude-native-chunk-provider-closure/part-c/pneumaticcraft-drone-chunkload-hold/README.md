# PneumaticCraft drone and Programmable Controller chunkloader hold

**Requirements:** CHUNK-01, CHUNK-04 (no loader outside the global budget), CHUNK-05 and CHUNK-06.

**Status:** The hold compiles, passes static checks and passes a detached fixture. It has not been run in Minecraft.

## Trace (javap, exact Integrated.210 JAR)

`pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar` is `03fa2688…`.

`DynamicChunkLoader` is the only ticket class. It serves Drones (`forDrone`, entity owner, controller `pneumaticcraft:drone_controller`) and Programmable Controllers (`forProgrammableController`, block owner, `pneumaticcraft:programmable_controller`) that have the Chunkloader upgrade.

`updateLoadedChunks(level, centre)` works as follows:
1. It adds each chunk of the 3x3 around the subject that `shouldLoadChunk` accepts.
2. For every tracked chunk, it calls `setChunkLoaded(shouldLoadChunk(...))`. The add is `forceChunk(..., add, ticking=true)`, and rejected chunks are released and dropped.
3. `unloadAll` releases everything.

`shouldLoadChunk` passes only while the owner has not been logged out longer than `[drones] chunkload_offline_time` and the subject's predicate (upgrade present) holds.

Both controllers are registered **without** a validation callback, so saved tickets are reattached on every start.

**Config:** the upstream `config/pneumaticcraft-common.toml` (`a619019a…`) has only two chunk keys, `drones.allow_navigate_to_unloaded_chunks` and `drones.chunkload_offline_time`. Neither disables loading while the owner is online, so no supported config switch exists. The builder asserts this. A Mixin is therefore the narrowest supported hold.

## What it changes

Companion `atmxpncdronehold` 0.1.0 has two dedicated-server mixins:

| Mixin | Hook | Effect |
| --- | --- | --- |
| `DynamicChunkLoaderHold` | `DynamicChunkLoader.shouldLoadChunk(MinecraftServer,ChunkPos)Z` HEAD, returns `false` | The single admission test now rejects every chunk. No new ticket is added, and any chunk a drone or controller still tracks is released on its next update. `unloadAll` stays native. |
| `ForcedChunksRetirementHold` | Redirects both `RegisterTicketControllersEvent.register` calls in `ForcedChunks.registerTicketController` (`require=2`, `allow=2`) | Same ids, with callbacks that retire each saved partition before reattachment. The original controller instances keep working for releases. |

This makes part B's `pneumaticcraft-offline-chunkload-config` redundant, but it is harmless if both are installed.

## Gameplay trade-off

- The **Chunkloader upgrade becomes inert** on Drones and Programmable Controllers. It can still be crafted and installed, but it loads nothing. Remove the recipe or show a field-manual note if that is wanted. That is a lead or content decision.
- **Drones** work only in chunks that are already loaded: near a player, inside a paid Stabilizer area, or another budgeted load. A drone whose own chunk unloads stops with it, as in vanilla. With `allow_navigate_to_unloaded_chunks = false` (the ATM10 default), drones already refuse to path into unloaded chunks.
- **Programmable Controllers** run only while their chunk is loaded. Remote automation that relied on the upgrade must move under a paid Stabilizer, where it is charged and budgeted.
- Nothing else changes: drone programming, pressure use, inventories, and the remaining upgrades.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar` (pinned in all four Integrated.210 locks) | `03fa26883002b4252ec669a277b6fecf3367284e333a2165178fd236056f0b15` |
| Upstream `config/pneumaticcraft-common.toml` in `downloads/ServerFiles-8.6.zip` | `a619019a9583d3167483ce166a0ecaf879a1db47e343cb611c2d0ecab87de899` |
| Platform pins | as in `../../part-a/hold_build.py` (reused read-only) |

## Build

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/part-c/pneumaticcraft-drone-chunkload-hold/build.py

The script writes `testing/claude-native-chunk-provider-closure-c/pneumaticcraft-drone-chunkload-hold/atmx-pneumaticcraft-drone-chunkload-hold-0.1.0.jar` and `verification.json`.

## Verified (implementation evidence)

- javap checks:
  - Single ticket class.
  - `shouldLoadChunk` is called exactly twice, both in `updateLoadedChunks`: once before the add, and once feeding `setChunkLoaded` and the removal.
  - Two ticking add lambdas driven by the flag, and the `unloadAll` release.
  - Drone and controller drive loading only through `updateLoadedChunks`.
  - Two one-argument controller registrations.
- Config-key scan: no online switch.
- Compiled selectors: the HEAD inject is strict (1/1), and the redirect is 2/2.
- Detached fixture: the real `ForcedChunks.INSTANCE.registerTicketController` was run unpatched. It yields the two ids with no callback. The hold's registration yields the same ids with callbacks. Each callback, through real `reinstatePersistentChunks(null, …)`, retires block and entity owners. Repeat restarts, foreign controllers, vanilla `/forceload` and other dimensions all behave correctly.

## Not verified (runtime)

- Mixin application.
- A drone or controller with the upgrade adds no `pneumaticcraft:*` tickets.
- A pre-install world restarts with none.
- Removing a drone or the upgrade still releases.
- Drone behaviour at loaded-chunk edges.

## Rollback

Stop the server and remove the JAR. On their next update, upgraded drones and controllers re-add 3x3 tickets while their owners are online.
