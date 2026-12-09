# NuclearCraft multitool preload lease (part B, proposed)

Requirements: CHUNK-01 (no free persistent force-loading), CHUNK-05 (no leaked tickets across restart), CHUNK-06.

## Problem (read from the pinned JAR with javap)

`NuclearCraft-1.21.1-1.3.14.jar` (`d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f`), `igentuman.nc.item.MultitoolItem.tickTasks()`:

- Stage 0 of a remote detonation calls `Bomb.TICKET_CONTROLLER.forceChunk(level, linkedPos, cx, cz, add=true, ticking=true)`. This is the only `forceChunk` in the class, and it is never released there.
- `nuclearcraft:pu_239_bomb` is built with `new TicketController(ResourceLocation)`, which has **no validation callback**. Its saved tickets are therefore reinstated after every restart.
- With a Pu-239 bomb, `Pu239BombBE` uses the same key (controller, BlockPos owner, ticking) and releases it in `setRemoved()`, so that path is clean.
- With TNT, or when the linked block or BE is gone by stage 1, nothing releases the ticket. **Each remote TNT detonation leaves one permanent force-ticking chunk.** Repeating this is free, unbudgeted chunk loading.

## Change

A server-only Mixin `@Redirect`s exactly that call (`require=1, allow=1`). It replaces the call with a vanilla timed region ticket `atmx_nc_multitool_preload`:

- Distance 2, which is level 31: the same entity-ticking level as the forced ticket.
- Lifespan 200 ticks. That covers the two scheduler ticks plus the 80-tick TNT fuse.
- Never saved.

The Bomb BE's own add and release are untouched.

## Exact inputs

- Source: `MultitoolPreloadLeaseMixin.java`, `atmxncmultitoollease.mixins.json`, `neoforge.mods.toml`.
- Build: `py -3.13 -B development/experiments/claude-native-chunk-provider-closure/part-b/build.py`. Pins and platform JARs are listed in `../build.py` and `testing/claude-native-chunk-provider-closure-b/verification.json`.
- Output: `testing/claude-native-chunk-provider-closure-b/atmx-nc-multitool-preload-lease-0.1.0.jar`, `2d8328256ddd2999c6aa73cc4e70bdbcc6cc38d67eb3f871f61a638ef1eb4668`.

## Evidence

Implementation, verified statically:
- Provider pinned in all four Integrated.210 locks.
- The bytecode assertions hold: one force-ticking add in `tickTasks`, a 1-argument controller constructor, and the BE add/release pair.
- The JAR compiles offline. The compiled annotations were checked: Redirect, `allow=1`, `require=1`, the 200-tick TicketType.
- A rebuild is byte-identical.

Runtime, **NOT RUN** (live testing hold):
- Remote TNT and remote bomb detonation still work. The TNT chunk must stay loaded through the fuse.
- After a restart, no `nuclearcraft:pu_239_bomb` block ticket remains for TNT.
- A detonation in an unloaded chunk still happens.

## Open

- Tickets already leaked in an existing world are **not** retired, because the controller has no validator to hook cheaply. Before installation on a world where remote TNT was used, the lead must decide whether to drain them. One option is a narrow validator that retires saved block tickets whose owner chunk has no `Pu239BombBE`; that is not implemented here.
- The NC bomb entity (`PrimedFissionBombEntity`) tickets are also unvalidated if the server crashes mid-detonation. This was recorded but not changed.

## Rollback

Remove `atmx-nc-multitool-preload-lease-0.1.0.jar` from `mods/`. The behavior returns to native. No saved data is written.
