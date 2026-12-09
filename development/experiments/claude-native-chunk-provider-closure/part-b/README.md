# Native chunk-provider closure, part B (Claude, proposed, not packaged)

Requirements: CHUNK-01, CHUNK-04, CHUNK-05, CHUNK-06 (ATMX-REQ-001 section 9).

Scope: every open native provider in `reference/audits/chunk-provider-classification-0.1.0-dev.integrated.208.json` except the part-A set (AE2 Spatial Anchor, Compact Machines, Steve's Carts, Ars Additions). It also covers the Mobility-only Sable site.

Baseline: Integrated.210. Every provider was pinned against all four 210 release locks (`testing/claude-native-chunk-provider-closure-b/pins-210.json`). Each lifecycle was read with `javap -c -p -constants` from those exact JARs; the dumps are in `testing/claude-native-chunk-provider-closure-b/javap/`. Callers were found with a constant-pool scan of the whole JAR (`callers.py`).

## Classification

| Provider (JAR sha256 prefix) | Site | Lifecycle evidence | Class | Action |
| --- | --- | --- | --- | --- |
| Eidolon Repraised 0.5.0.9 (`32ccfcd3`) | `util/ChunkUtil.load/unload` (`setChunkForced`) | No class in the JAR references `ChunkUtil` except itself: dead helper | (c) unreachable | none |
| Ars Nouveau 5.13.5 (`f2cf7ea9`) | `PlanariumTile$DimManager.forceLoad` | `loadTemplate` forces 7x7 **non-ticking** chunks in the pocket level, copies a template, and releases in the same call. It runs only from `PlanariumTile.tick` when a player is within 64 blocks (checked every 200 t), at `planariumUpdateRate` (default 200), and is cached until the dimension is dirtied | (c) viewer-bound transient | none. Residual: an exception inside `fillFromWorld` would leak block tickets, because the Ars validator checks entity tickets only |
| Modular Machinery Reborn 3.0.27 (`1e397689`) | `util/Chunkloader` (`setChunkForced` and region ticket) | Activated only by the `modular_machinery_reborn:chunkload` recipe requirement or by KubeJS `MachineControllerJS`. No ATM10 KubeJS script, datapack or 210 overlay uses it, and the chunkloader hatch has no recipe (jar data: loot table and tags only) | (c) unreachable in pack | none. Guard: any future MMR recipe with `chunkload` must be reviewed |
| Ice and Fire 2.0-beta.17 (`ee523494`) | `SummoningCrystalItem.useOn` (`setChunkForced true`) | The add runs only when `level.isClientSide` (`ifeq` skips it on the server), followed by `checkcast ServerLevel`. It is unreachable on a dedicated server, and there is no release anywhere | (c) server-unreachable | none. `iaf-common.json chunkLoadSummonCrystal` was **not** changed, because it also gates `DragonPosWorldData` bookkeeping |
| NuclearCraft 1.3.14 (`d8ba2eb6`) | `MultitoolItem.tickTasks` (`forceChunk` add, ticking) | The `pu_239_bomb` controller has **no validator**. The multitool never releases its preload: a remote TNT detonation (or a missing target) leaves a permanent force-ticking chunk | (b) **leak** | `nuclearcraft-multitool-preload-lease` (Mixin) |
| Neo Vitae 1.1.53 (`a3ad9be2`) | `BoundTreasureLeases$Lease.hold` | At most 2 **non-ticking** chunks (chest plus connected half), owned by player UUID. The 1200-tick lease is renewed only while that player's open menu is the leased menu, and released on expiry. The validator removes all entity tickets at startup | (c) viewer-bound | none |
| Goety 3.2.3 (`aac7ab93`) servants | `IChunkLoader.chunkLoad` / `IServant` (`goety:servant`, 40 t, radius 5) | Requires the owner `Player` to be loaded. Tickets are not saved but renewed, about 7x7 entity-ticking per servant | (a) config | `goety-servant-chunk-load-config`: staying and guarding set to `false`; following, Black Beast hunt and Illager mark/raid kept |
| Goety 3.2.3 block entities | `IChunkLoader.chunkLoadBlock`, `ModEvents.worldLoad` (`goety:block`, 20 t, radius 5/9) | Positions are saved in `ChunkLoadData` and replayed at level load. Arca is always on, Resonance Crystal is on while powered, plus Night Beacon and Ominous Idol. No config exists | (b) persistent free loader | `goety-block-chunk-load-hold` (Mixin). Pithos kept: a structure trap, loads only while `TRIGGERED` |
| Sable 2.0.6, Mobility only (`9c199157`) | `PhysicsChunkTicketManager` (`DistanceManager.addTicket`) | Physics and inhabited tickets live in memory only and expire by `lastInhabitedTick`. Persistent sub-level force-load is only reachable through `SableCommand forceload` (permission 2), the only `addForceLoadTicket` caller in all scanned JARs. `sub_levels_with_players_cannot_unload` is player-present | (c) admin-only or player-bound | none |
| PneumaticCraft 8.2.24 (`03fa2688`) | `DynamicChunkLoader` (ticking 3x3) | Requires the owner online, plus `[drones] chunkload_offline_time` (300 s) | (a) partial | `pneumaticcraft-offline-chunkload-config`: 300 becomes 1 s. Online loading is still **open** (no switch) |
| MineColonies 1.1.1420 (`93e7b6e9`) | `Colony.checkChunkAndRegisterTicket` (`KEEP_LOADED_TYPE`, distance 2) | In memory, driven by `forceLoadTimer`, while members are online. Switch: `minecolonies-server.toml [gameplay] forceloadcolony` (default true) | (c) bounded, peer-owned | none. CITY-01 lane decision (unchanged contract) |

Not in the open list and unchanged: the SecurityCraft `frame_feed_forceloading_limit` (viewer-bound, a lead decision). Part A owns AE2, Compact Machines, Steve's Carts and Ars Additions.

## Build and static verification

`py -3.13 -B development/experiments/claude-native-chunk-provider-closure/part-b/build.py` (run from `development/tools`). It checks:

- every provider, platform JAR, the four 210 server ZIPs and their release locks;
- the native bytecode lifecycle assertions per provider;
- offline `javac` builds of two server-only Mixin JARs, with javap checks of the compiled annotations;
- the exact config-overlay shape;
- frozen outputs, so a rebuild must be byte-identical. It was run twice and the bytes matched.

`proposed-plan.json` passes `build_candidate.require_baseline` and `checked_jar` against the Integrated.210 lock.

| Output | sha256 |
| --- | --- |
| `testing/claude-native-chunk-provider-closure-b/atmx-nc-multitool-preload-lease-0.1.0.jar` | `2d8328256ddd2999c6aa73cc4e70bdbcc6cc38d67eb3f871f61a638ef1eb4668` |
| `testing/claude-native-chunk-provider-closure-b/atmx-goety-block-chunk-load-hold-0.1.0.jar` | `d89274b5ed746287188e8fb586ca094491be1647b7f5a3a737d1d3bd0ec381eb` |
| `testing/claude-native-chunk-provider-closure-b/verification.json` | `9783d8ac22ba0509551bbbf6dbdc567f6e475deff6f49e516119082f2cab7532` |

Runtime evidence: **none**. Minecraft was not launched because of the live testing hold. Each component README lists its runtime checks.

## Rollback

Do not include the four components in a plan. If installed, remove the two JARs and the two config files (restore the upstream `pneumaticcraft-common.toml`). Nothing project-owned is written to saved data. Goety and PNC native state resumes on the next tick. To discard the lane, delete `part-b/` and `testing/claude-native-chunk-provider-closure-b/`.
