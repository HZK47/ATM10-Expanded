# NuclearCraft pu_239_bomb startup ticket retirement

**Requirements:** CHUNK-01, CHUNK-05 (no leaked tickets across restart) and CHUNK-06.

**Status:** The component compiles, passes static checks and passes a detached fixture. It has not been run in Minecraft.

## Why

NuclearCraft 1.3.14 creates `nuclearcraft:pu_239_bomb` (`Bomb.TICKET_CONTROLLER`) with `new TicketController(ResourceLocation)`. That controller has **no validation callback**, so NeoForge reattaches every saved ticket of it on every start, forever.

Part B found the leak. Each remote multitool TNT detonation leaves a permanent force-ticking block ticket. Part B's `nuclearcraft-multitool-preload-lease` stops *new* leaks. It cannot drain tickets that worlds already leaked.

## What it changes

Companion `atmxncbombretire` 0.1.0 is one dedicated-server mixin. It redirects the single `RegisterTicketControllersEvent.register` call in `NuclearCraft.registerTicketControllers`. The controller is registered with the **same id** and a callback that retires the whole saved `pu_239_bomb` partition (block and entity owners) before reattachment. No other controller is touched.

The live paths stay native. NeoForge resolves controllers by id, so the original `Bomb.TICKET_CONTROLLER` instance keeps adding and releasing tickets:

- `Pu239BombBE`: `arm`, `serverTick` and `onLoad` add; `setRemoved` releases.
- `PrimedFissionBombEntity`: `preForceEpicenter` and `startSimulation` add; `releaseForcedChunks` releases on `remove`.
- The part-B multitool lease.

Plan dependency: `nuclearcraft-multitool-preload-lease` (part B), declared in `../proposed-plan.json`. This component does not supersede it, and `part-b/` is unchanged. Install both: the lease stops new leaks, and this component drains old ones.

## Gameplay trade-off

| Case | Effect at startup |
| --- | --- |
| Armed Pu-239 bomb, not otherwise loaded | Its ticket is retired. The fuse pauses until the chunk loads naturally or under the paid Stabilizer. `armed` and `fuseTicks` are `@NBTField` (saved), and `chunkForced` is not, so `onLoad` re-forces the chunk and the countdown resumes. |
| Blast simulation that was running | It resumes only when its chunk loads. |
| Bomb or blast already in loaded chunks | Not affected. |

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/candidates/NuclearCraft-1.21.1-1.3.14.jar` (pinned in all four Integrated.210 locks) | `d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f` |
| Platform pins | as in `../../part-a/hold_build.py` (reused read-only) |

## Build

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/part-c/nuclearcraft-bomb-ticket-retirement/build.py

The script writes `testing/claude-native-chunk-provider-closure-c/nuclearcraft-bomb-ticket-retirement/atmx-nuclearcraft-bomb-ticket-retirement-0.1.0.jar` and `verification.json`. Both are frozen.

## Verified (implementation evidence)

- javap on the pinned JAR:
  - Exactly three ticket users (BE, blast entity, multitool), all on `Bomb.TICKET_CONTROLLER`.
  - The controller is built with one argument and has no `LoadingValidationCallback`.
  - Exactly one register call.
  - BE `onLoad` re-forces an armed bomb and `setRemoved` releases. `armed` is saved and `chunkForced` is not.
  - The blast entity releases on `remove`.
- The compiled redirect is strict (`require=1`, `allow=1`).
- Detached fixture: real NeoForge `RegisterTicketControllersEvent`. The hold registers exactly one same-id controller with a callback. Through real `ForcedChunkManager.reinstatePersistentChunks(null, …)` it retires block and entity owners. A second restart replays nothing. Foreign controllers, vanilla `/forceload` and other dimensions are unchanged.

## Not verified (runtime)

- Mixin application.
- A world with leaked TNT preload tickets starts with no `nuclearcraft:pu_239_bomb` tickets.
- An armed bomb resumes when its chunk loads.
- A detonation still loads and releases correctly.

## Rollback

Stop the server and remove the JAR. Retired tickets are not restored, and that is the intended drain. Armed bombs re-force on their next load.
