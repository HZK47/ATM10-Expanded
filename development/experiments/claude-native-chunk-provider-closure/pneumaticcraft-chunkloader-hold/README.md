# PneumaticCraft chunk-loading hold

Requirements CHUNK-03, CHUNK-04, CHUNK-05 and CHUNK-06. Dedicated servers use one central, metered artificial-activity budget. PneumaticCraft: Repressurized issues unmetered NeoForge tickets in two ways:
- drones with Chunkloader upgrades (`pneumaticcraft:drone_controller`, entity owners);
- Programmable Controllers with chunk-loading flags (`pneumaticcraft:programmable_controller`, block owners).

Each controller is registered without a validation callback, so its saved tickets come back at every restart. `DynamicChunkLoader.loadedChunks` exists only in memory, so after a restart nothing releases those tickets natively. The only config is `chunkload_offline_time`, and there is no disable switch. This dedicated-server-only companion stops new acquisition, removes the air charged for chunk loading, and retires the tickets already saved.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar` (modId `pneumaticcraft`, version 8.2.24) | `03fa26883002b4252ec669a277b6fecf3367284e333a2165178fd236056f0b15` |
| NeoForge 21.1.266 universal, patched server, Minecraft 1.21.1 SRG and extra JARs | pinned in `../common/closure_build.py` |
| Integrated.209 client/server pairs (base, mobility.1, skyfall.1, stellar.1) and their release locks | pinned in `../common/closure_build.py` |

Mod `atmxpncchunkhold` 0.1.0, artifact `atmx-pneumaticcraft-chunkloader-hold-0.1.0.jar`. Dependencies: minecraft `[1.21.1]`, neoforge `[21.1.266]`, pneumaticcraft `[8.2.24]` ordered AFTER, side SERVER. Mixins are listed only under `server`. Every selector uses `remap=false` and an explicit full descriptor. javac runs with `-proc:none`, so there is no refmap.

## Hooks

1. `DynamicChunkLoader.shouldLoadChunk(MinecraftServer, ChunkPos)Z` (private), `@Inject` HEAD cancellable: returns `false`. In `updateLoadedChunks`, the 3x3 scan then adds nothing, and every chunk loaded earlier in the session goes through `setChunkLoaded(level, pos, false)`, which releases it, and is then removed. Native `unloadAll` is unchanged.
2. `ForcedChunks.registerTicketController(RegisterTicketControllersEvent)V`, `@Redirect` on both `RegisterTicketControllersEvent.register` calls (`require=2`, `allow=2`). It registers `new TicketController(controller.id(), RetireAll.callback())`. The callback-less instances stored in `pcController` and `droneController` keep working, because `TicketController.forceChunk` uses only the id.
3. `DroneEntity.tick()V`, `@ModifyArg` on `BasicAirHandler.addAir(I)V`, ordinal 0 in a slice from the single `GETSTATIC ModUpgrades.CHUNKLOADER`: the argument becomes 0. This removes the per-tick `-5 * chunkloader upgrades` air drain.
4. `ProgrammableControllerBlockEntity.tickServer()V`, `@ModifyArg` on `addAir(I)V` in a slice from the single `GETFIELD chunkloadWorkingChunk3x3` to the first `getActiveAIManager()` (`require=3`, `allow=3`): the argument becomes 0. This removes the chunk-loading air charges: -30 for working chunk 3x3 or -10 for working chunk (both only while not idle), and -10 for self. The separate -10 working charge before the slice is unchanged.

**Deviation from the brief:** the brief expected no chunk-loading charge on the Programmable Controller. The bytecode shows the three flag-gated charges above, so hook 4 was added. It follows the same rule as the drone: no charge for chunk loading that the hold prevents.

`RetireAll.callback()` copies the owner keys and calls `removeAllTickets` for every block owner and every entity owner of its controller partition. NeoForge runs it before reinstating saved tickets.

## Verification

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/pneumaticcraft-chunkloader-hold/build.py

Verified statically, with javap against the pinned JARs:
- `DynamicChunkLoader` is the only `forceChunk` user, and the main class creates no controller;
- both callback-less constructions and both registrations;
- the `updateLoadedChunks` add/release loop and the `shouldLoadChunk` descriptor;
- `loadedChunks` is never saved;
- the drone `CHUNKLOADER` read occurs once in `tick`, with `bipush -5 ... imul ... BasicAirHandler.addAir`;
- the controller `tickServer` charge layout (`[-10]` before the slice, `[-30, -10, -10]` inside it);
- the config chunk keys;
- NeoForge's validate-then-reinstate order, and that `forceChunk` uses only the id;
- the compiled annotations (`remap=false`, require and allow counts, slice opcodes) and the delegation targets.

Verified detached, with the real NeoForge and PneumaticCraft classes and no Minecraft:
- native `ForcedChunks.INSTANCE.registerTicketController` captured through a real `RegisterTicketControllersEvent`;
- the adapter registration keeps both ids and adds callbacks;
- real `ForcedChunksSavedData` seeded with block and entity owners under both controllers. `ForcedChunkManager.reinstatePersistentChunks(null, data)` leaves nothing to reinstate (any survivor would touch the null level);
- a second save/load does not resurrect the tickets;
- foreign controller tickets and the vanilla force-load are retained.

Not verified at runtime (needs a Minecraft run):
- actual Mixin application, including the slice resolution in `DroneEntity.tick` and `tickServer`;
- drone and controller behavior in a real world;
- the first-start retirement in a real world.

## Install, migration, rollback

Install on a stopped dedicated server. At the first start, the new validators retire every saved `programmable_controller` and `drone_controller` ticket before reinstatement. The adapter adds no persistent data and changes no config.

Rollback: stop the server and remove the JAR. Removing the adapter restores the native callback-less controllers. Tickets acquired after that would again persist across restarts, and chunk-loading air charges would resume.
