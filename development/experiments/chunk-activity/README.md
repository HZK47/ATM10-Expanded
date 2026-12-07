# Chunk activity admission

The planner allocates a single additional capability footprint per dimension and chunk. It takes measured native footprints, authorization, natural coverage, rotating team turns, a per-source energy budget, and server-wide caps. Its output proposes tickets and per-tick debits. The powered residency adapter reconciles proposals with loaded chunks and actual stabilizer payments.

A round starts after the team that most recently contributed new activity. Each team gets one request per pass, in stable source and coordinate order. An authorized overlapping request can reuse capacity already supplied. An unauthorized request cannot participate. The first request that adds a capability reserves its fee. A stable mode profile supplies the component rates so partial natural coverage leaves only the unpaid capability fees. The adjacent footprint counts toward both the independent halo cap and applicable entity and player-like caps.

The data profile uses a radius-zero native lease. Pending loads reserve planning capacity for a bounded interval and billing begins when the selected data becomes resident. The lifecycle build adds owner-scoped data and disabled controls. Higher activity profiles and authenticated verification remain open.

Compile and run the focused fixture with the existing JDK 21 `javac` and `java`, with compilation output under a disposable `testing/` directory.

## Native region lease experiment

The experimental NeoForge mod uses an ordinary native region ticket with a 40-tick timeout and a separate ticket identity per lease. On the server thread, renew it only while the controlling authorization remains active. Use close for early release. The standalone fixture retained shared coverage after one lease closed and observed complete unload 42 game ticks after the other lease stopped renewing.

Compile the two Java sources under native against the installed NeoForge 21.1.266 patched server and Minecraft 1.21.1 libraries. The test JAR includes the compiled classes and the metadata at META-INF/neoforge.mods.toml. The disposable fixture at development/tools/fixtures/native_region_lease.js loads that JAR with the exact KubeJS and Rhino versions. Use an empty isolated world bound to loopback. The witness and tested binary hashes are recorded in reference/audits/native-chunk-lease.json.

## Powered data residency witness

Build with `development/tools/build_native_chunk_activity.py` and run `development/tools/test_native_chunk_activity.py` with a fresh `expanded-powered-residency-*` instance name. The witness uses the locked Minecraft, NeoForge, Mekanism, KubeJS, Rhino and FTB dependencies and starts a disposable authenticated server on loopback port 25584. The three stabilizers and two synthetic FTB server teams exist only in this test world.

The stabilizer supplies its selected cells and native buffer. The scoped hook leaves other stabilizers on their native path. The server-side owned entry point rechecks the original owner, current FTB team and per-cell claims. It recognizes player chunk tracking through connected real server players and observes a short hold after they leave.

The latest witness measured 250 Mekanism Joules per paid game tick for one shared data-resident chunk. Pending loads and synthetic natural coverage incurred zero debits. Actual client arrival and departure and full-pack deployment of the experiment remain open. [Runtime evidence](../../../reference/audits/powered-chunk-residency.json).

## Stabilizer controls in the isolated lifecycle build

While looking at an owned stabilizer within normal block interaction range, use `/atmxchunk status`, `/atmxchunk data` or `/atmxchunk disabled`. Continue using the Mekanism grid for the selected area. Data mode requires the current FTB owner team and permission at the anchor. Each cell is checked again during admission. An ownership transfer requires the new owner to authorize the mode.

The mode lives in the block entity's persistent data. A native loaded anchor supplies bootstrap, and the server reconciles on its tick thread. A cold restart leaves distant anchors dormant. Dimension unload and server shutdown close leases through the native lifecycle. [NeoForge block entity documentation](https://docs.neoforged.net/docs/1.21.1/blockentities/) and [NeoForge event documentation](https://docs.neoforged.net/docs/1.21.1/concepts/events/).

`development/tools/test_stabilizer_lifecycle.py` uses a fresh `expanded-stabilizer-lifecycle-*` instance with the existing experimental JAR. It exercises two real boots with local synthetic FTB records and zero client sessions. [Lifecycle evidence](../../../reference/audits/stabilizer-control-lifecycle.json).

## Native processing profiles

The isolated lifecycle build uses conservative limits of 25 unique requested data cells, 10 per team and 3 dimensions. Radius-zero data uses ordinary leases. The force flag in the experimental lease API is used in the profile witness.

Use `development/tools/test_chunk_activity_physics.py` with a fresh `expanded-chunk-physics-*` name. Run the ordinary and Mekanism comparison first. The mutually exclusive `--forced` and `--keep-awake` options isolate the NeoForge force flag and the supported dimension idle reset. Samples use a real scheduled lamp transition, a hopper and an item's native age.

Ordinary radii one and two processed the lamp after the dimension had been idle for 330 ticks while the hopper and item stopped. The force flag alone showed the same sustained result. Explicit close cleared its auxiliary force index after the native timeout unloaded the chunk.

Waking an idle dimension enabled hopper processing at radius one and also advanced an unrelated ordinary-ticket hopper outside the selected area. The unrelated hopper returned to idle when the wake stimulus ended. A higher activity mode therefore needs dimension-wide workload accounting as well as its selected footprint. [Native processing evidence](../../../reference/audits/native-chunk-processing.json).

## Dormant-world admission

The experimental gate compares projected paid cells with the visible and pending native holder maps. It includes unrelated block and entity work, rejects foreign FTB claims, and stops at a bounded scan limit. The per-server ledger reserves the verified workload once per game tick. It caps 25 requested cells, 256 block-qualified cells, nine entity-qualified cells and three awakened dimensions across the server.

A one-tick grant uses the existing native dormant-condition branch. It leaves the vanilla idle counter intact, so processing stops when the grant expires. The isolated tests observed five hopper items during a 40-tick unbilled fixture and zero after grants ceased. Actual paid requests reserve an existing managed stabilizer's native buffer only after ownership, loaded readiness, pressure, local and global budgets pass. [Mixin constant injection reference](https://javadoc.io/static/net.fabricmc/sponge-mixin/0.15.0%2Bmixin.0.8.7/org/spongepowered/asm/mixin/injection/ModifyConstant.html).

Use `development/tools/test_dimension_wake_gate.py` with a fresh `expanded-dimension-wake-*` instance. Add `--paid` for the real buffer witness. `--prepare-full-pack` stages the currently verified release dependencies offline from the verified original archive without starting Java. `--prepared-full-pack` runs that exact stage after checking the lock, fixture and loopback settings. `development/tools/test_global_wake_budget.py` exercises the shared cap in two dimensions. Its `--paid-entity` option uses a larger buffer only in the disposable instance to measure the verified entity tariff.

The first dormant callback reserves workload in rotating dimension order before any payer can debit energy. The selected dimensions retain their capacity regardless of Minecraft's native iteration order. Up to three candidate dimensions are inspected per tick. Dimensions that the engine will already process leave that capacity available. Later callbacks recheck claims and the native footprint against their reservations.

At open pressure, both dimensions received 20 of 40 contested ticks and processed three hopper items each. They ran together when the total reached exactly nine entity-qualified cells. The paid Nether fixture debited 50,000 FE for each admitted entity tick and zero for denied turns or a separate native force-load. Authenticated player transitions and owner-facing entity activity remain open. [Workload and payment evidence](../../../reference/audits/dormant-world-admission.json).

## Compatible Machinery

In the experimental build, look at the owned stabilizer and use `/atmxchunk machinery`. The existing Mekanism grid selects the requested cells. A connected member of the current FTB team is required for owner-controlled activity. Data residency can operate at 100 FE per eligible cell per tick while a compatible machine is unavailable or its additional tariff is underfunded. Scoped machinery adds 4,900 FE, bringing the combined tariff to 5,000 FE per approved cell per tick.

This profile keeps the radius-zero data ticket. A paid position can enter the existing native block entity scheduler for the current tick. In a dormant dimension, the scheduler handles only selected compatible machines and keeps unrelated on-load callbacks queued. Native block and entity eligibility and the idle timer follow the normal engine rules. The global workload ledger also counts the machinery cells.

The verified machines are a vanilla hopper with vanilla direct neighbors and a furnace. Hoppers stay at least two blocks from the chunk edge to keep possible double-chest halves inside the authorized cell. The profile keeps an experimental allowlist for the related vanilla furnace types. Other machine implementations and modded inventory proxies require compatibility evidence.

Run `development/tools/test_scoped_machine_ticks.py` with a fresh `expanded-scoped-machinery-*` case. Add `--coordinator` for the combined billing, native smelting, and offline owner witness. `development/tools/test_stabilizer_lifecycle.py --machinery` exercises persisted machinery preferences. [Scoped machinery evidence](../../../reference/audits/scoped-machinery.json).

## Compatible Entities

In the experimental build, `/atmxchunk entities` selects compatible entity activity through the existing owner control and Mekanism selection grid. A connected member of the current FTB owner team is required. Each approved cell uses a data-residency ticket and the original Minecraft entity tick callback. The dimension, chunk tickets, spawning rules, and unrelated entities keep their normal behavior.

A scoped vanilla item or compatible cow receives the original callback once per admitted tick. Cows require an authorized neighboring footprint. Riders, vehicles, portal processing, unverified item types, unsupported species, positions near the chunk edge, and unverified collision blocks fall outside this profile.

Data residency costs 100 FE and the incremental entity service costs 49,900 FE per approved cell per tick. When another owner-authorized controller supplies scoped machinery in the same cell, its 4,900 FE increment brings the combined bill to 54,900 FE. The planner and native ledger each count the shared chunk once. Native entity eligibility supplies the coverage without a scoped charge.

The owner command checks capacity before saving the entity preference. The locked Mekanism buffer of 40,000 J cannot fund one 50,000 FE entity tick. The test runner sets the native `dimensionalStabilizer` value to 1,250,000 J in the disposable fixture. The dedicated Preview.9 package uses its locked capacity.

Use `development/tools/test_scoped_entity_ticks.py` with a fresh `expanded-scoped-entity-*` instance. Add `--coordinator` for shared tariffs, native breeding, and the actual offline owner policy. To exercise the full installed mod set, add `--prepare-full-pack` followed by `--prepared-full-pack` on the same disposable instance. Run `development/tools/test_stabilizer_lifecycle.py` with a fresh `expanded-stabilizer-lifecycle-*` instance and `--entities` for the two-boot mode witness. [Scoped entity evidence](../../../reference/audits/scoped-entity-activity.json).
