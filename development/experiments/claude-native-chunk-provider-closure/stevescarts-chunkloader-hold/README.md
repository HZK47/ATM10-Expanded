# Steve's Carts chunk-loader hold

Requirements CHUNK-03, CHUNK-04, CHUNK-05 and CHUNK-06. Dedicated servers use one central, metered artificial-activity budget. The Steve's Carts Chunk Loader addon issues unmetered NeoForge tickets: each active cart forces its 3x3 chunk area (ticking, with forced random ticks). The native controller is also registered without a validation callback, so its saved tickets come back at every restart, and nothing in the cart releases them after a restart. This dedicated-server-only companion stops the cart from taking tickets, stops the fuel charge for a loader that does nothing, and retires the tickets already saved.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/stevescarts-1.21-1.2.18-neoforge.jar` (modId `stevescarts`, version 1.2.18) | `43f3a051fcb6d3a51aa84ec506bdd2599c7760f7b3e3333e3c9e07a474ad250d` |
| NeoForge 21.1.266 universal, patched server, Minecraft 1.21.1 SRG and extra JARs | pinned in `../common/closure_build.py` |
| Integrated.209 client/server pairs (base, mobility.1, skyfall.1, stellar.1) and their release locks | pinned in `../common/closure_build.py` |

Mod `atmxsccartchunkhold` 0.1.0, artifact `atmx-stevescarts-chunkloader-hold-0.1.0.jar`. Dependencies: minecraft `[1.21.1]`, neoforge `[21.1.266]`, stevescarts `[1.2.18]` ordered AFTER, side SERVER. Mixins are listed only under `server`. Every selector uses `remap=false` and an explicit full descriptor. javac runs with `-proc:none`, so there is no refmap.

## Hooks

1. `EntityMinecartModular.updateTicket(Z)V`, `@ModifyVariable` HEAD `argsOnly`: the argument is forced to `false`. This method is the only native add/release gate. `loadChunks()` and `initChunkLoading()` pass `true`, `dropChunkLoading()` passes `false`. With `false` the native code releases every chunk in `forcedChunks` and never calls `ChunkPos.rangeClosed(pos, 1)` to add.
2. `ModuleChunkLoader.setChunkLoading(Z)V`, `@ModifyVariable` HEAD `argsOnly`: the argument is forced to `false`. The synced `loadingChunk` EntityData flag stays off, so the GUI toggle, activator rails and NBT load all leave the loader off. `getConsumption` returns 5 only while `isLoadingChunk()` is true (verified in bytecode), so the loader draws no fuel.
3. `ModuleChunkLoader.update()V`, `@Inject` HEAD (not cancelling): on the server, if `isLoadingChunk()` is still true, it calls `setChunkLoading(false)`. This settles a flag from old world data. Hook 2 already makes this redundant, but the hook costs nothing.
4. `ForceChunkHelper.registerTicketController(RegisterTicketControllersEvent)V`, `@Redirect` on the single `RegisterTicketControllersEvent.register` call: registers `new TicketController(CONTROLLER.id(), RetireAll.callback())`. `TicketController.forceChunk` uses only the id, so the publisher's static `CONTROLLER` keeps working for releases.

`RetireAll.callback()` copies the owner keys and calls `removeAllTickets` for every block owner and every entity owner of the `stevescarts:ticket_controller` partition. NeoForge runs it before reinstating saved tickets.

## Verification

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/stevescarts-chunkloader-hold/build.py

Verified statically, with javap against the pinned JARs:
- the callback-less static controller and its single registration;
- `updateTicket` is the only `forceChunk` user, and its callers and their flags;
- the only add lambda is ticking with forceTicks, and the release lambdas;
- the `setChunkLoading`, `update` and `getConsumption` fuel gate;
- NeoForge's validate-then-reinstate order, and that `forceChunk` uses only the id;
- the compiled annotations (`remap=false`, `require=1`, `allow=1` where set) and the delegation targets.

Verified detached, with the real NeoForge and Steve's Carts classes and no Minecraft:
- native registration captured through a real `RegisterTicketControllersEvent`;
- the adapter registration keeps the id and adds a callback;
- real `ForcedChunksSavedData` seeded with two carts' 3x3 entity tickets and a block owner. `ForcedChunkManager.reinstatePersistentChunks(null, data)` leaves nothing to reinstate (any survivor would touch the null level);
- a second save/load does not resurrect the tickets;
- foreign controller tickets and the vanilla force-load are retained.

Not verified at runtime (needs a Minecraft run): actual Mixin application, carts in a real world, the GUI showing the loader off, and the first-start retirement in a real world.

## Install, migration, rollback

Install on a stopped dedicated server. At the first start, the new validator retires every saved `stevescarts:ticket_controller` ticket before reinstatement. Saved `ChunkLoading` module flags load as off. The adapter adds no persistent data.

Rollback: stop the server and remove the JAR. Removing the adapter restores the native callback-less controller. Tickets acquired after that would again persist across restarts, and loaders could be switched on again (and charged fuel) as before.
