# CHUNK-04: chunk-provider lifecycle closure on Integrated.215

**Requirements:** CHUNK-01, CHUNK-03, CHUNK-04, CHUNK-05 (ATMX-REQ-001 section 9). Extends D-281 and the native chunk-provider closure (`development/experiments/claude-native-chunk-provider-closure/`, parts A to C).

**Evidence:** static and detached only. Minecraft, clients and servers were not launched. No shared plan, ledger, config, world or Git state was changed. Existing hold JARs are untouched.

## Inputs (exact pins, checked by `verify.py`)

| Input | SHA-256 |
| --- | --- |
| `0.1.0-dev.integrated.215` server / client | `0b5a7dc9…ccbc6` / `a62504cb…1a750` |
| `…215-mobility.1` server / client | `3ffbb314…7e35` / `4632884a…efd8` |
| `…215-skyfall.1` server / client | `02524ef6…a3a7` / `b318f667…f26f561` |
| `…215-stellar.1` server / client | `28422626…ef8f` / `189734a6…a94f` |
| Parent | `0.1.0-preview.20` (same pins as the recent examples) |
| `iceandfire-2.0-beta.17.jar`, `lightmanscurrency-1.21-2.3.0.6.jar`, `AdvancedPeripherals-1.21.1-0.8.2a.jar`, `goety-3.2.3.jar` | equal to every 215 `release-lock.json` |
| Goety replacement source `claude-native-chunk-provider-closure/goety-servant-config/config/goety/goety-mobs.toml` | `b9a9e0d61e59a1bed7ef856fa8365361e7c375864444b5a452e48ed28d3af252` |

Full package pins are in `verify.py` (`VARIANTS`) and match the `archive_sha256` of each `reference/audits/integrated-development-candidate-215*.json` receipt.

## Method

1. **Narrow inventory.** The closure's `provider_inventory.py` is imported unchanged. It covers the nine ticket method names on vanilla and NeoForge owners. `inventory/rescan.py` and `verify.py --inventory` run it against the four 215 packages, with in-memory bookkeeping amendments (`inventory/amendments-215.json`). The source `providers.json` is not edited.
2. **Wide scan** (`inventory/widescan.py`). The same hash-locked server JARs, including nested jar-in-jar, are scanned for paths the narrow scan cannot see:
   - any member reference into `ForcedChunksSavedData`, `ForcedChunkManager`, `TicketController`, `TicketHelper`, `RegisterTicketControllersEvent` and `DistanceManager`;
   - `TicketType.create`, `ServerLevel.getForcedChunks`, and player insertion (`addNewPlayer`, `addDuringTeleport`);
   - string literals naming `forceload`, `setChunkForced`, `forceChunk`, `addRegionTicket` or `ForcedChunks` (reflection or command dispatch);
   - subclasses of `DistanceManager`, `ServerChunkCache` or `TicketController`;
   - packaged and upstream server text (KubeJS, datapacks, mcfunctions, FTB quest SNBT, configs) for `forceload` commands and script calls of the ticket API.

   Every class found only by the wide scan has a reviewed row in `inventory/wide-reviewed.json`.

## Findings (Integrated.215, all four variants)

| Path | Result | Proof |
| --- | --- | --- |
| Goety `BlackBeast` (hunting) and `RaiderServant` (mark, raid, celebrate) through `IChunkLoader` | **OPEN.** These are the only open sites in all four variants. Each is a 40-tick region ticket, refreshed by the entity while it hunts or raids, with no owner-online check. Native keys default to `true`. | The packaged 215 `goety-mobs.toml` carries only part B's two keys (P4). The bytecode reads `MobsConfig.BlackBeastChunkLoad`, `IllagerServantChunkLoadMark` and `IllagerServantChunkLoadRaid` (P4). |
| Ice and Fire `SummoningCrystalItem.useOn` → `ServerLevel.setChunkForced(…, true)` (persistent vanilla flag, never released) | **Bounded: dead code.** It was `TRANSIENT_ESSENTIAL` with "inspect release". | P1: the only force call sits inside `if (!level.isClientSide)` (ifne at pc 167) and additionally requires `level.isClientSide` (ifeq at pc 299). `Level.isClientSide` is final. No branch enters either guarded block, and the one exception handler inside the outer block is protected only by code inside that block. |
| NuclearCraft `MultitoolItem` remote detonation | **Held** by packaged part-b `nuclearcraft-multitool-preload-lease`, a 200-tick lease. | The new mixin site `MultitoolPreloadLeaseMixin` is classified `PROJECT_OWNED`. |
| Lightman's Currency `/lcclaims buy forceload`, which raises FTB `extra_force_load_chunks` and would bypass `max_force_loaded_chunks 0` | **Bounded: natively disabled.** | P2: `allowForceloadPurchase` is `BooleanOption.createFalse()`, and no variant packages a Lightman's Currency server config or sets the key true. |
| Advanced Peripherals `/advancedperipherals forceload` | **Read only.** | P3: only `help` and `dump`; the command class calls only `ChunkManager.get` and `getForcedChunksCount`. |
| FTB Chunks `extra_forceload_chunks` commands | Operator only (`NON_GAMEPLAY`). | The packaged `ftbchunks-world.snbt` has `force_load_mode "never"` and `max_force_loaded_chunks 0`. |
| 21 controller registrations or removal-only classes (Flux, IE, Mekanism, NC, SecurityCraft, Ars, Compact Machines, JDT, Neo Vitae, PNC, Railcraft, RFTools Builder, Steve's Carts, Tempad, AllTheLeaks) | Registration only. | Every one of these artifacts has its acquisition site as a reviewed narrow-inventory row. |
| MineColonies colony keep-loaded (`TicketType` without timeout, not saved) | **Unchanged.** Needs a CITY-01 decision. | The optional closure fragment `minecolonies-forceload-config` is ready. |
| KubeJS, datapacks, mcfunctions, quest rewards | No `forceload` command or ticket-API script call. | Wide text scan. |
| Sable `PhysicsChunkTicketManager` (mobility) | `TRANSIENT_ESSENTIAL`, unchanged. | Only the variant label moved from 209 to 215. |

## Component: the Goety servant closure (a replacement; no new JAR)

The closure lane already built and pinned a native-config fix, `goety-servant-config`. Integrated.212 to 215 did not compose it, so the gap is still in every 215 package. Native config is preferred over a Mixin, so this component composes that file. It does not fork or rebuild it.

- `proposed-plan.json`, `proposed-plan-mobility-1.json`, `proposed-plan-skyfall-1.json`, `proposed-plan-stellar-1.json`: each has `plans: [integrated-development-candidate-215<variant>]` and a `component_replacements` entry for `goety-servant-chunk-load-config`.
  - `previous_sha256` is `d1ebd839aa3dc25d55c4175bb65debe5b1339eaae368e04f212f3fb01d6796e9`, the composed 215 definition in every variant.
  - The definition keeps `requires {}`, `depends_on [goety-servant-utility]`, side `server` and destination `config/goety/goety-mobs.toml`.
  - The overlay source changes to the closure's `goety-servant-config` file.
- The file sets `blackBeastChunkLoad`, `illagerServantChunkLoadMark` and `illagerServantChunkLoadRaid` to `false`. It keeps part B's `stayingServantChunkLoad = false` and `guardingServantChunkLoad = false`, and writes `followingServantChunkLoad = true` (the servant travels with its online owner).
- After composition, the inventory is expected to show 0 open sites.

## Verify

    py -3.13 -B development/experiments/claude-lead216-chunk04/verify.py              # pins + P1-P5, seconds
    py -3.13 -B development/experiments/claude-lead216-chunk04/verify.py --inventory  # + inventory and wide scan, ~12 min

The default run writes `testing/claude-lead216-chunk04/verification.json`. The `--inventory` run writes `verification-full.json`, plus per-variant reports under `testing/claude-lead216-chunk04/inventory/`. With `--inventory`, the run fails unless, in every variant:
- there are no unreviewed or stale sites, no missing JARs and no failed checks;
- the open sites are exactly the two Goety sub-sites;
- every wide-only class is reviewed;
- no script or datapack text hit is found.

## Unverified

- No runtime at all:
  - config load of the replacement file;
  - Black Beast and Raider servants no longer holding remote chunks with the owner offline;
  - restart behavior.
- The replacement has not been composed into a scratch build by this lane. `build_candidate.py` with these plans is the tracker's step.
- `Level.isClientSide` being final is a known fact of Minecraft 1.21.1, not checked from the server JAR by `verify.py`.
- Reflection by computed names, and client-only JARs, are outside a static scan.
- Legacy vanilla force flags already saved in an upgraded world (Nature's Aura, AE Infinity Booster) still depend on the manual drain in `claude-wave-chunks/README.md`.

## Rollback

Do not compose the plans. If they are composed, compose the previous definition again; `previous_sha256` pins it. On a stopped server, set the three Goety keys back to `true` in `config/goety/goety-mobs.toml`. Servant tickets are not saved, so nothing needs migrating. To discard the lane, delete `development/experiments/claude-lead216-chunk04/` and `testing/claude-lead216-chunk04/`.
