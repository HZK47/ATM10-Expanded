# Oritech collision portal claim boundary (`atmxoritechportalclaims` 0.1.0)

Requirements: ATMX-REQ-001 §17.2 MP-02 (machines, indirect actions and ownerless automation must not bypass claims). Acceptance test: T-MP-01. Server-only companion. Component key: `oritech-portal-claims`. Baseline Integrated.216, parent Preview.20. Static verification only. No Minecraft launch. It closes the open item "Accelerator particle-on-particle collisions spawn small Nether and End portals" in `development/experiments/claude-lead216-permissions-oritech-machines/README.md`.

`requires`: oritech 1.2.13, ftbchunks 2101.1.24, ftbteams 2101.1.12, ftblibrary 2101.1.39. No `depends_on`. It is independent of `oritech-machine-claims`, `oritech-laser-claims` and `oritech-frame-claims`: there is no dependency in either direction and no shared Mixin method.

## Gap (Oritech 1.2.13)
`AcceleratorControllerBlockEntity.onParticleCollided(long speed, Vec3 point, other)` runs when two particles collide:
- Two Ender Pearl particles above `endPortalRequiredSpeed`: `spawnEndPortal(BlockPos.containing(point))`. Over `BlockPos.withinManhattan(pos, 8, 4, 8)` it randomly turns blocks into End Stone and grows Chorus, then places `Blocks.END_PORTAL` with an End Stone ring. That is 7 `Level.setBlockAndUpdate` call sites.
- Two Fire Charge particles above `netherPortalRequiredSpeed`: `spawnNetherPortal`. Over `withinManhattan(pos, 12, 4, 12)` it places Netherrack, Fire and an Obsidian frame. That is 5 call sites.
- Otherwise `tryCraftResult` writes only the controller's own inventory, and `createCollisionParticles` sends particles and credits energy to Particle Collectors.
None of these checks permissions or posts an event. The writes reach 8 or 12 blocks from the collision point, which can be in or next to another team's claim.

## Change
`CollisionPortalClaimMixin` (target `AcceleratorControllerBlockEntity`, `remap=false`, `server` list) has two MixinExtras `@WrapOperation`s on `Level.setBlockAndUpdate(BlockPos,BlockState)`:
- `spawnEndPortal(BlockPos)` with `require=7, allow=7`
- `spawnNetherPortal(BlockPos)` with `require=5, allow=5`
The exact counts are stricter than `require=1`: every write must be wrapped, or the server refuses to start. For a position that `ClaimBoundary.denies(level, controller.getBlockPos(), target)` refuses, the write is skipped and reported as "not changed" (`false`). All other writes run as before. `ClaimBoundary` and `ClaimRule` are copies of the machine companion's classes in this mod's own namespace. The rule is the FTB Chunks piston rule: the target chunk is claimed, it is not the controller's claim, the teams differ (wilderness counts as no team) and block edit is not public. It applies only while `piston_protection` is true and `disable_protection` is false. The guard only reads loaded claim data.

## Not duplicated (static evidence)
Every world write in `AcceleratorControllerBlockEntity`, `AcceleratorParticleLogic`, `ParticleCollectorBlockEntity`, `AcceleratorMotorBlockEntity` and `AcceleratorSensorBlockEntity` is listed below:
- `spawnEndPortal` and `spawnNetherPortal`: this component.
- `handleParticleBlockCollision` (`destroyBlock`), `createBlackHole` (`explode`, `removeBlock`, `setBlockAndUpdate`; its only caller is `handleParticleBlockCollision`) and `handleParticleEntityCollision` (`hurt`): already refused at HEAD by `oritech-machine-claims` (`AcceleratorClaimMixin`). These are not touched here.
- The Black Hole block's pull (`BlackHoleBlockEntity`): `oritech-machine-claims`.
In Integrated.216, only `atmx-oritech-machine-claims-0.1.0.jar` names the controller class, and its mixin names only the two `handleParticle*` methods. No JAR names `spawnEndPortal` or `spawnNetherPortal`. Two mixins on one class with disjoint methods do not conflict.

## Inputs (SHA-256)
- Integrated.216 server ZIP `95918769aba3dea84458a404c3c7cd24fbebafbbcd949f1732e9a3a83029b31a`. Its lock pins every provider below and carries the laser, frame and machine companions.
- `oritech-neoforge-1.21.1-1.2.13.jar` `32600bf5...1b828`, `ftb-chunks-neoforge-2101.1.24.jar` `4fd56993...0a1f`, `ftb-teams` `b3f33436...aed2`, `ftb-library` `ca64bd1b...9a95`, `architectury-13.0.12` `aa558d88...c0`, `geckolib 4.9.3` `20a1995e...2c47` (compile classpath only). NeoForge, Minecraft, sponge-mixin and MixinExtras 0.5.5 use the same pins as the machine companion. Full hashes are in `build.py`.

## Build and verified (static, 2026-12-09)
`py -3.13 -B development/experiments/claude-lead216-oritech-portals/build.py` passed all checks. It ran twice, and the second run reproduced the JAR byte for byte.
- Output: `testing/claude-lead216-oritech-portals/atmx-oritech-portal-claims-0.1.0.jar`, SHA-256 `4be0364d74c964bc3f881162c4ccb2eb51ca1e0f8799dc58c7820027d29434c4`, and the receipt `oritech-portal-claims-0.1.0.json`.
- Selection: pins, companions present, the controller is named only by the machine companion's `handleParticle*` mixin, and no JAR names a portal method.
- javap: each portal method has a single caller (`onParticleCollided`), exactly 7 and 5 `setBlockAndUpdate` calls, no other world write and no permission check. The radii are 8/4/8 and 12/4/12, and the blocks are `END_PORTAL` and `OBSIDIAN`. The full list of world writes in the accelerator family matches the table above. `onParticleCollided`, `createCollisionParticles` and `tryCraftResult` have no world writes. The FTB Chunks piston rule and its switches are unchanged.
- Compiled scope: one mixin targets the controller, with both wraps and the exact require and allow counts. It has no `@Inject` and no `handleParticle*`, `createBlackHole` or `onParticleCollided` reference. No class destroys, removes, explodes, damages or loads chunks.
- Fixture `fixture/ClaimRuleFixture.java`: `PASS 7 ClaimRule cases`.
- Plan: `build_candidate.require_baseline` (against the 216 lock) and `checked_jar` accept `proposed-plan.json`.

## Unverified (runtime, launches paused)
- The Mixin applies at boot with both exact counts, alongside `atmx-oritech-machine-claims` on the same class.
- A Pearl or Fire Charge collision next to another team's private claim changes no block inside that claim, and the controller's own land and the wilderness still change. An ally or public-edit claim is changed.
- A partly refused End portal (for example a ring block in a claim) leaves the remaining blocks as placed. This is accepted behavior: the effect is cosmetic and random.
- Fire placed in permitted land can still spread into a claim through vanilla fire ticks. That is FTB Chunks or game-rule territory and is not handled here.

## Not covered
- The Oritech `PortalEntity` belongs to the player augment portal (`CustomAugmentsCollection$6`), not the accelerator, and is out of scope.
- `end-progression` notes that `spawnEndPortal` places `END_PORTAL` and bypasses eye-based first access. This component only gates claims. The End access decision for that route remains open in the end-progression lane.
- Collision energy credited to a Particle Collector in another claim is not a world write and is not changed.

## Rollback
Omit the component or delete `mods/atmx-oritech-portal-claims-0.1.0.jar` from the server. No saved data is written.
