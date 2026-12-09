# Steve's Carts chunk loader module hold

**Requirements:** CHUNK-01, CHUNK-04, CHUNK-05 and CHUNK-06.

**Status:** The hold compiles, passes static checks and passes a detached fixture. It has not been run in Minecraft.

## Why

In Steve's Carts 1.2.18, a cart with the Chunk Loader module force-loads a ticking 3x3 area around itself (controller `stevescarts:ticket_controller`, `forceTicks=true`). The module costs only 5 cart fuel per tick. The controller is registered **without** a validation callback. As a result, NeoForge reattaches every saved cart ticket on every start, forever, even after the cart is gone, because the cart keeps its `forcedChunks` list only in memory.

## What it changes

Companion `atmxsccarthold` 0.1.0 has three dedicated-server mixins:

| Mixin | Hook | Effect |
| --- | --- | --- |
| `CartTicketHold` | `EntityMinecartModular.updateTicket(Z)V` HEAD, argument set to `false` | This method is the only gate for the three ticket lambdas, and the add is only in `lambda$updateTicket$2`. Every call now takes the native release branch, so a cart can drop tickets it holds but never gain new ones. |
| `ChunkLoaderModuleHold` | `ModuleChunkLoader.setChunkLoading(Z)V` HEAD, argument set to `false` | This is the only writer of the module's synced and saved `ChunkLoading` flag. The GUI button, activator rail and NBT load all go through it. The module never charges its loading surcharge or shows loading, and a saved `true` settles to `false` on load. |
| `TicketControllerHold` | Redirect of the single `RegisterTicketControllersEvent.register` in `ForceChunkHelper.registerTicketController` | Registers the same id with a callback that retires every saved owner in the partition before reattachment. NeoForge resolves controllers by id, so the cart's original `CONTROLLER` instance still works for releases. |

The notebook design also had an `update()` HEAD to settle the saved flag. It is dropped because `setChunkLoading` is the module's only flag writer (`EntityData.set` count = 1, private field), so `load()` already settles it. The builder checks this.

## Exact inputs

| Input | SHA-256 |
| --- | --- |
| `downloads/ServerFiles-8.6/mods/stevescarts-1.21-1.2.18-neoforge.jar` | `43f3a051fcb6d3a51aa84ec506bdd2599c7760f7b3e3333e3c9e07a474ad250d` |
| Platform and the four Integrated.210 locks | as in `../hold_build.py` |

## Build

    py -3.13 -B development/experiments/claude-native-chunk-provider-closure/part-a/steves-carts-chunk-loader-hold/build.py

The script writes `testing/claude-native-chunk-provider-closure-a/steves-carts-chunk-loader-hold/atmx-steves-carts-chunk-loader-hold-0.1.0.jar` and `verification.json`.

## Verified (implementation evidence)

- The pins and all four locks match.
- javap: the only ticket class is the cart. It has one add lambda and two release lambdas behind the `iload_1 ifne` gate, and three `updateTicket` entry points. Only the cart and the module mention `updateTicket` or `setChunkLoading`. The flag has a single writer and a 5-fuel surcharge. The native controller is built with `TicketController(ResourceLocation)`, so it has no callback.
- The compiled mixins have 3 strict selectors. Both ModifyVariable handlers return constant `false`.
- Detached fixture: the native controller has no callback. The compiled redirect handler was invoked with a real NeoForge `RegisterTicketControllersEvent`, and it registered exactly one same-id controller with a callback. That callback, run through real `reinstatePersistentChunks(null, …)`, retires all owners. Repeat restarts, foreign controllers, vanilla `/forceload` and other dimensions all behave correctly.

## Not verified (runtime)

- Mixin application on the entity and module classes.
- Activator rail and GUI toggles stay off.
- A pre-install loading cart restarts with no `stevescarts` tickets.
- Fuel use with the module installed.

## Rollback

Stop the server and remove the JAR. Saved module flags that settled to `false` stay `false`. Players re-enable the module in the cart GUI or with an activator rail.
