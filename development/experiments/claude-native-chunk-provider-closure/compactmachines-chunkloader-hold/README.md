# Compact Machines chunkloader-upgrade hold

**Requirements:** CHUNK-03, CHUNK-04, CHUNK-05 and CHUNK-06.

**Status:** Implementation evidence only. The hold compiles, passes the static bytecode checks and passes a detached Java fixture. It has never been loaded in Minecraft.

## Why

In Compact Machines 7.0.81, the room chunkloader upgrade force-loads every inner chunk of a room. It uses ticking UUID tickets with `forceTicks=true` on controller `compactmachines:chunkloader_upgrade`, and it has no switch, budget or ongoing cost. The builder asserts that the component and its handlers reference no energy, fluid or item consumption, so the only cost is obtaining the upgrade item once.

## What it changes

Companion `atmxcmchunkhold` 0.1.0 is one dedicated-server mixin on `dev.compactmods.machines.room.upgrade.example.ChunkLoaderUpgradeComponent$AppliedHandler`. It has a single strict injector: `require=1`, `allow=1`, `remap=false`, with an explicit descriptor.

- `handle(Ldev/compactmods/machines/api/room/upgrade/RoomUpgradeInstance;)V`, HEAD, cancellable, which calls `cancel()`.

That method is the only ticket add. It is reached in two ways:
- **Upgrade insertion.** `RoomUpgradeInventory.onContentsChanged` calls `onUpgradeApplied`, which calls `UpgradeAppliedEventListener.handle`. This is in the nested core-api.
- **Server-start replay.** `ChunkLoaderUpgradeComponent$1` runs on `ServerStartedEvent` for every applied upgrade.

The hold blocks both paths.

`RemovedHandler` (the release) is not touched. **Saved-ticket retirement is native.** `RoomUpgradeHelper.verifyChunkloaderUpgrades`, the controller's `LoadingValidationCallback`, removes every saved entity owner of the partition once `CompactMachines.upgradeManager()` is non-null. `CompactMachines.reloadServices` sets the manager on `ServerAboutToStartEvent`. `DedicatedServer.initServer` fires that event before `loadLevel`, which then calls `prepareLevels` and `reinstatePersistentChunks`. The builder asserts this whole chain. Without the hold, Compact Machines would retire its saved tickets at startup and re-add them through the `ServerStarted` replay. With the hold, the replay is refused.

The upgrade item can still be inserted and removed. It does nothing.

**Feature gate.** The `chunk_loader` upgrade component requires the feature flag `compactmachines:room_upgrades`, which comes from an optional `PackSource.FEATURE` pack. The builder asserts this. A read-only look at the deployed `server/runtime/baseline-world/level.dat`, which is not a pinned input, shows that pack under `DataPacks.Disabled`. So in the current world the upgrade is probably unreachable, and this hold is defense in depth. The hold also covers any world that enables the pack.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/compactmachines-neoforge-7.0.81.jar` (modId `compactmachines`, 7.0.81) | `3518f73228c6eae5829ac087e8644a8b06c8a3b494b9f411958b8d33771eade5` |
| Nested `META-INF/jarjar/dev.compactmods.compactmachines.core-api-7.0.81.jar` | `8994854c6fc898e7fdf7a7da79efe131c7dd085f378784544646a5222388ea9f` |
| Nested `core-0.2.32.jar` | `b0c40a638872e69f164a91f1d3a98f6e8cb1312ccf8aeaf78e8e1248c4263463` |
| Nested `levels-0.2.32.jar` | `240e3bb75b8e02b0d7e3465b1ca900adcf70c21d59e4609bc11dae420b746822` |
| Nested `spatial-0.2.1.jar` | `816334705a791a8a4225557b98131b42f06ac7454f770f42e7f738eca3ffaf8c` |
| Nested `feather-0.1.8.jar` | `4b469b3639f2f36c50bb21d64b19e7eeabd9b4116b38e3ab86e5dc5fb1ae223a` |
| Nested `jnanoid-2.0.0.jar` | `ec5b1c07b70d3f1e9f31443a138f1dfa6c4df8480563744b09e6f3dcf664024d` |
| Four Integrated.209 client and server pairs, their locks, the budget coordinator and the NeoForge 21.1.266 platform | pinned in `../common/closure_build.py` |

The nested jars are used only for compiling and for the fixture. They are not shipped in the JAR. At runtime the provider supplies them through jar-in-jar.

## Build

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/compactmachines-chunkloader-hold/build.py

The builder writes `testing/claude-native-chunk-provider-closure/compactmachines-chunkloader-hold/atmx-compactmachines-chunkloader-hold-0.1.0.jar` and `verification.json`. The JAR contains only the mods.toml, the mixin config and the mixin.

## Verified statically (javap)

- The metadata and the full nested-library list are as expected.
- Only `AppliedHandler` (the add, `true,true`) and `RemovedHandler` (the release, `false,true`) use `TicketController.forceChunk`. No provider or nested class uses `setChunkForced` or `addRegionTicket`. No nested jar touches `TicketController`.
- `AppliedHandler` is a public static nested class with one `handle` method. That method iterates `innerChunkPositions` and uses `upgradeID`.
- The `ServerStarted` replay calls `appliedHandler.handle`. Upgrade insertion dispatches `UpgradeAppliedEventListener.handle`.
- The native validator depends on the manager and removes entity tickets only, through `removeAllTickets(UUID)`. The controller id is built from `modRL("chunkloader_upgrade")` with that validator. `serverAboutToStart` is registered and calls `reloadServices`, which stores `UPGRADE_MANAGER`.
- Platform order: `handleServerAboutToStart` comes before `loadLevel`. `loadLevel` calls `prepareLevels`, which calls `reinstatePersistentChunks`. `runServer` then calls `handleServerStarted`. NeoForge runs the validator before it reattaches tickets.
- The upgrade has no ongoing cost, and it is gated by the feature flag.
- The compiled mixin has one strict cancellable HEAD injector with the full descriptor and `remap=false`.

## Verified detached (real Compact Machines and NeoForge classes, no Minecraft)

- The compiled handler cancels. The unheld native body runs and dereferences the upgrade instance.
- The real `CHUNK_TICKET_CONTROLLER` is `compactmachines:chunkloader_upgrade`, with the native callback.
- While the manager is null, the native validator keeps every ticket. This is the documented ordering dependency.
- With the manager set, the real `ForcedChunkManager.reinstatePersistentChunks(null, …)` retires ticking and non-ticking room owners before reattachment. With a null level, any surviving ticket would throw. A second save and restart replays nothing.
- A foreign controller's tickets, vanilla `/forceload` and another dimension are all retained. The native validator leaves block tickets in its own partition alone, but Compact Machines never issues block tickets, which the static checks assert.

PASS line: `PASS compiled Compact Machines applied-handler hold, native room-ticket retirement before reattach, repeat restart and owner isolation`

## Not verified (needs a Minecraft run)

- Mixin application on the dedicated server.
- Inserting the upgrade loads nothing.
- A room that had the upgrade before installation restarts with no Compact Machines tickets.
- Removing the upgrade still works.
- Whether any client UI suggests the room is loaded.

## Install, migration and rollback

Install the JAR on a **stopped** dedicated server. It is a server-only mod, so clients need nothing. The adapter adds no persistent data.

**Migration.** At the first start with the hold, the native validator retires the existing saved tickets before reattachment, as it does on every start. The `ServerStarted` replay that would re-add them is then refused. Installed upgrade items stay in the room inventories.

**Rollback.** Stop the server and remove the JAR. On the next start, the native `ServerStarted` replay re-adds tickets for every room that still has the upgrade installed. Players do not need to re-insert anything. Upgrades inserted while the hold was active are also replayed at that start.
