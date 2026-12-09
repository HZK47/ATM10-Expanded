# Compact Machines chunkloader-upgrade hold

**Requirements:** CHUNK-01, CHUNK-04, CHUNK-05 and CHUNK-06.

**Status:** The hold compiles, passes static checks and passes a detached fixture. It has not been run in Minecraft.

## Why

In Compact Machines 7.0.81, the room chunkloader upgrade force-loads every inner chunk of a room with ticking UUID tickets (controller `compactmachines:chunkloader_upgrade`, `forceTicks=true`). It does this for free, with no switch. It adds the tickets when the upgrade is inserted, and again on every `ServerStartedEvent` for each applied upgrade.

## What it changes

Companion `atmxcmchunkhold` 0.1.0 is one dedicated-server mixin. It cancels `ChunkLoaderUpgradeComponent$AppliedHandler.handle(RoomUpgradeInstance)` at HEAD. That method is the only add, and it covers both insertion and the server-start replay. The handler takes only `CallbackInfo`, so the JAR has no compile or load dependency on the jar-in-jar CM API.

`RemovedHandler` (release) is not touched. Retirement of saved tickets stays native. `RoomUpgradeHelper.verifyChunkloaderUpgrades` removes every saved entity owner of the partition once `CompactMachines.UPGRADE_MANAGER` is set. `CompactMachines.reloadServices` sets it on `ServerAboutToStartEvent`, before levels load and before NeoForge reattaches tickets. This hold depends on that ordering, so the builder pins it. The upgrade item stays craftable and insertable, but it does nothing.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/compactmachines-neoforge-7.0.81.jar` | `3518f73228c6eae5829ac087e8644a8b06c8a3b494b9f411958b8d33771eade5` |
| Nested `META-INF/jarjar/dev.compactmods.compactmachines.core-api-7.0.81.jar` (fixture only) | `8994854c6fc898e7fdf7a7da79efe131c7dd085f378784544646a5222388ea9f` |
| Platform and the four Integrated.210 locks | as in `../hold_build.py` |

## Build

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/part-a/compact-machines-chunkloader-hold/build.py

The script writes `testing/claude-native-chunk-provider-closure-a/compact-machines-chunkloader-hold/atmx-compact-machines-chunkloader-hold-0.1.0.jar` and `verification.json`.

## Verified (implementation evidence)

- The pins and all four locks match.
- javap: the only ticket classes are `AppliedHandler` (add, ticking) and `RemovedHandler` (release). The ServerStarted replay enters `AppliedHandler.handle`. The native validator removes all entity owners when the manager is present. `serverAboutToStart` calls `reloadServices`, and `reloadServices` stores `UPGRADE_MANAGER`.
- The compiled mixin has 1 strict cancellable HEAD injector.
- Detached fixture: the real CM controller and callback are used. With no manager, the native callback keeps tickets. This is a documented dependency. With a manager, real `reinstatePersistentChunks(null, …)` retires every owner. Repeat restarts, foreign controllers, vanilla `/forceload` and other dimensions all behave correctly.

## Not verified (runtime)

- Mixin application.
- Inserting an upgrade loads nothing.
- A pre-install room with the upgrade restarts with no CM tickets.
- Removing the upgrade.

## Rollback

Stop the server and remove the JAR. On the next start, the native ServerStarted replay re-adds tickets for every room that still has the upgrade installed.
