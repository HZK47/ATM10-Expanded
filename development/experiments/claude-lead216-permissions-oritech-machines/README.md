# Oritech machine claim boundary (`atmxoritechmachineclaims` 0.1.0)

Requirements: ATMX-REQ-001 §17.2 MP-02 (mining machines, indirect actions and ownerless automation must not bypass claims). Acceptance test: T-MP-01. Server-only companion. Component key: `oritech-machine-claims`. It is independent of `oritech-laser-claims` and `oritech-frame-claims`, which Integrated.215 carries: there is no dependency in either direction and no shared Mixin target class. Entities are judged by the claim they stand in, as decision D-289 records. Lane notebook: `reference/coordination/claude-wave-205/lead211-permissions.md` (lead216 section).

## Rule

The rule is the same as FTB Chunks 2101.1.24 `PistonHelper.prevent` and the two earlier Oritech companions, and it lives in `ClaimRule`. An action is refused when all of these hold:

- the changed block's chunk (or an attacked entity's block position) is claimed,
- it is not the machine's own claimed chunk,
- the owning teams differ (a machine in the wilderness counts as no team),
- the target team's block-edit mode is not public.

Allies are not exempt. The check is active only while `piston_protection` is true and `disable_protection` is false. It reads loaded claim data only, and never loads chunks, writes blocks or deals damage.

## Machines changed

All targets are `remap=false`, `require=1` and in the `server` list.

| Machine | Gap (Oritech 1.2.13) | Target | Effect when refused |
| --- | --- | --- | --- |
| Treefeller | Flood-fills a whole tree and clears every log and leaf with `setBlockAndUpdate`. A tree that crosses a border is cut on both sides. | `TreefellerBlockEntity.breakTreeBlock(BlockState,BlockPos)` HEAD, returns `PASS` | This is the native "not a tree block" answer. The position is dropped without spending energy. |
| Pump | Flood-fills a fluid body and drains every source with `setBlockAndUpdate`, adding the fluid to its tank. A lake that crosses into a claim is drained. | `PumpBlockEntity.serverTick` → the single `Level.getBlockState(BlockPos)`, MixinExtras `@WrapOperation`, `allow=1` | The position reads as air, so it is dropped as a non-source. Nothing is drained and no fluid is credited. |
| Black Hole | Deletes the first eligible block within `pullRange` (default 16, Manhattan), forever. | `BlackHoleBlockEntity.serverTick` → the single `Level.getBlockState(BlockPos)`, `@WrapOperation`, `allow=1` | The candidate reads as air, so the scan skips it like empty space. |
| Particle Accelerator | An exited particle flies freely. `handleParticleBlockCollision` destroys the block it hits, or creates a black hole at a portal, and `handleParticleEntityCollision` deals magic damage. | `AcceleratorControllerBlockEntity.handleParticleBlockCollision(...)F` and `handleParticleEntityCollision(...)F` HEAD | Returns the particle's whole speed, which is the native answer for an unbreakable block. The particle stops there, and nothing is destroyed, created or damaged. |

## Machines already safe (static evidence)

| Machine | Why it is safe |
| --- | --- |
| Destroyer (quarry mode) | `finishBlockWork` uses only `quarryTarget` and `getQuarryDownwardState`, which uses only `BlockPos.below(int)`. It stays in the frame cell's column, so the same chunk, and `oritech-frame-claims` already checks that cell. |
| Placer, Fertilizer | Already covered by `oritech-frame-claims`. |
| Pump toolhead | `moveToolheadDown` uses only `BlockPos.below()` from the pump, so it stays in its own column. |
| Drone Port | Has no block or entity change calls. `sendDrone` empties its own inventory into the target port's `setIncomingPacket`, so it is a one-way delivery with no extraction. |
| Deep Drill | Has no block, entity or inventory extraction calls. It works its own ore node. |
| Shrinker | `doShrink` changes only its own connected addon blocks (`connectedAddons`, `currentCandidate`). |
| Nuclear explosion (reactor) | `NuclearExplosionEntity.explosionSphere` and `processBorderBlocks` call `OritechPlatform.canPlayerBreakBlock` with `getNukePlayerEntity()`. That posts `BreakEvent` with a fake player, and FTB Chunks denies fake players in claims because team default `def_fake_players=false`. |
| Reactor, Refinery, Tainted Refinery, Unstable Container, Enchantment Catalyst, Small Tank, Powered Furnace | Their only block writes target `worldPosition` or `getBlockPos()`, or the machine's own multiblock members, ports and rods. These are blocks the owner placed. |
| Laser Arm, laser hunter mode | Covered by `oritech-laser-claims` and `oritech-frame-claims`. |

These were found by scanning `rearth/oritech/block/**` for `destroyBlock`, `removeBlock`, `setBlock`, `setBlockAndUpdate`, `hurt` and `teleportTo`. Every hit is listed above.

## Inputs (SHA-256)

- Integrated.215 server ZIP `0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6` (read-only; its lock pins every provider below and carries the laser and frame companions)
- `oritech-neoforge-1.21.1-1.2.13.jar` `32600bf5b08fcf6d4a49e557f90ee45b238098170777872c8919d9fdb0a1b828`
- `ftb-chunks-neoforge-2101.1.24.jar` `4fd569936a0dc966e114d92d98277baec6c9b8337b215a30648b63f9cb860a1f`
- `ftb-teams-neoforge-2101.1.12.jar` `b3f33436070b7ae4a706280561f1d2f1d1eb1a089cb13ec9851e99646165aed2`
- `ftb-library-neoforge-2101.1.39.jar` `ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95`
- `architectury-13.0.12-neoforge.jar` `aa558d884c9d35399bf5471e042d6be30c32e4a1cf0a5d06a4480ad49dba3ac0`
- `geckolib-neoforge-1.21.1-4.9.3.jar` `20a1995e4074f387ff549e2c57ea79dd7d41ee83c6afb9dd6a6e840e592d1c47` (compile classpath only)
- MixinExtras 0.5.5 from the NeoForge universal JAR `f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf`. NeoForge, Minecraft and sponge-mixin are pinned in `build.py`.

## Build

`py -3.13 -B development/experiments/claude-lead216-permissions-oritech-machines/build.py`

Output: `testing/claude-lead216-permissions/oritech-machine-claims/atmx-oritech-machine-claims-0.1.0.jar`, SHA-256 `a9c4f98d46d720c462689c0ac75c3cd04419ef0b9a45411f61aab7db203e17f9`, and the receipt `oritech-machine-claims-0.1.0.json`. A second run reproduced the JAR byte for byte. `proposed-plan.json` has a preview.20 parent and a server-only `compiled` entry, with no overlays, `depends_on` or config.

## Verified (static, 2026-12-09)

- **Selection:**
  - The Integrated.215 ZIP and lock pin all six providers.
  - No class outside Oritech names any of the four target classes, across 468 upstream and 302 Integrated.215 JARs (laser and frame companions and jar-in-jar included).
  - No mixin targets `LaserArm*` or `FrameInteraction*`.
- **Native seams:**
  - **Treefeller:** the single `breakTreeBlock` call is in `serverTick`, and a `PASS` result is polled before any energy is spent.
  - **Pump:** `serverTick` has one `getBlockState`, ordered isSource → poll → drain → tank, and its toolhead uses only `below()`.
  - **Black Hole:** `serverTick` has one `getBlockState` inside the `withinManhattan(pullRange)` scan, and air is skipped before the pull.
  - **Accelerator:** the full speed is returned for an unbreakable block. Block collisions come only from `exitParticle`, and entity collisions only from `exitParticle` and `checkParticleEntityCollision`.
  - None of these machines checks permissions natively.
- **Compiled scope:** each mixin has exactly one class target, and the injectors are checked. There are no world writes, no `hurt`, and no chunk loads or tickets.
- **Other checks:**
  - The `ClaimRule` fixture passes 7/7.
  - `build_candidate.compiled_addition` accepts the entry (server only), and `require_baseline` accepts the pins against Integrated.215.

## Unverified

These need a disposable server:

- Mixin application at runtime, including MixinExtras wrapping.
- A Treefeller at a border cuts only its own side.
- A Pump at a shared lake drains only unprotected sources and credits no fluid from foreign ones.
- A Black Hole beside a claim leaves claimed blocks alone.
- An exited particle stops at a foreign claim without destroying, damaging or creating a black hole.
- The same-team and public-edit cases still work.
- Accelerator particle-on-particle collisions spawn small Nether and End portals through `onParticleCollided`, `spawnNetherPortal` and `spawnEndPortal` near the collision point inside the player's own ring. These are not gated, and their small offsets could reach a neighbouring chunk.
- The safety classifications above are static only.

## Rollback

Remove `atmx-oritech-machine-claims-0.1.0.jar` from server `mods/`, or drop the component. `piston_protection=false` also turns it off. It has no saved data, registry entries, config or world migration. Earlier changes are not restored.
