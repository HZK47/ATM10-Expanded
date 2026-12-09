# Spawn authority 0.4.2 (`atmxspawnadmission`): public HNN Spider permit

Requirements: BIO-02, BIO-03 (REQ §10.1 to §10.3). Component key: `physical-spawn-authority` (replacement).

## What changes from 0.4.1
- New public API, used by a paid producer instead of private members (the `@Invoker` shortcut was not approved):
  - `SpawnAdmission.reserveSpider(ServerPlayer, BlockEntity, UUID attempt, UUID team, Spider)`: exact vanilla `Spider` class only (Cave Spider and modded subclasses refused), alive, no rider and not riding, connected Survival owner, then the same private `reserveHnn` path as Zombie and Skeleton (Overworld, HNN chamber, attempt UUID, team, personal discovery, claimed volume, edit checks, local and owner/team/server counters).
  - `SpawnAdmission.isManagedHnnSpider(Entity)` and `matchesMaterializedSpider(Entity, attempt, owner, team, position)`: the Skeleton contract for the exact tracked Spider and its version-one HNN origin.
- `NaturalSpiderDiscovery`: personal witness `atm10expanded:creatures/naturally_discovered_spider` (witness `minecraft:spider`) for a committed direct melee kill by an authenticated connected Survival player of a natural, unmanaged exact Spider in the Overworld. Hooked after the Zombie and Skeleton observers in the existing spawn and death Mixins, plus `forget` and `clear`. The connected-Survival rule delegates to `NaturalSkeletonDiscovery`.
- Version 0.4.1 -> 0.4.2. Mixin config, all other classes and the saved origin format are unchanged. `SpawnAdmission$*` inner classes are recompiled but their `javap -c -p` output is identical to 0.4.1 (only line tables moved).

## Exact inputs
- 0.4.1 JAR `90a19952…fc68` (`testing/hnn-skeleton-authority-build/`), checked equal to the bundled copy in all four Integrated.215 server archives (archive SHA-256 checked against `reference/audits/integrated-development-candidate-215*.json`).
- Sources and classpath: the 0.4.1 builder (`hnn-skeleton-materialization/authority/build.py`, `edited_sources()` and `exact_inputs()`), then the Spider edits in `build.py` here.

## Build and evidence (static and detached only)
`py -3.13 -B development/experiments/claude-lead216-spider-chain/authority/build.py` writes `testing/claude-lead216-spider-chain/authority/atmx-physical-spawn-admission-0.4.2.jar` and `verification.json`. A second run is byte-identical (the build refuses changed output).
- Every 0.4.1 public static method still links; 0.4.1 order checks pass; Spider order checks pass (`reserveSpider`, `matchesMaterializedSpider`, `NaturalSpiderDiscovery`, Mixin call order Zombie -> Skeleton -> Spider).
- Detached fixtures: unchanged `SkeletonAuthorityReadback` and new `SpiderAuthorityReadback` both PASS.

## Unverified
Loader execution, natural Spider discovery in a live world, permit publication with a real chamber, and performance. Minecraft was not launched.

## Rollback
Restore the 215 `physical-spawn-authority` definition together with all eight dependent successors in `../consumers` (they pin `[0.4.2]`). Saved origins are unchanged; a live managed Spider keeps its HNN origin and stays restricted only while the Spider bridge is present.
