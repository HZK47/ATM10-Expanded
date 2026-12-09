# Oritech laser claim boundary (`atmxoritechlaserclaims` 0.1.0)

Requirements: ATMX-REQ-001 §17.2 MP-02 (mining machines, indirect actions and fake players must not bypass claims). Acceptance test: T-MP-01 (cross-claim automation and fake players respect territorial ownership). Server-only companion. Lane notebook: `reference/coordination/claude-wave-205/lead211-permissions.md`.

## Gap

The Oritech 1.2.13 Enderic Laser (Laser Arm) acts on any block within `laserArmConfig.range` (default 128 blocks, Manhattan distance) of its head. Players aim it with a ray cast or a Target Designator, and area addons queue whole patches. Its default behaviour breaks the target with `Level.destroyBlock` and collects the drops. Other block behaviours harvest crops and budding amethyst and push power into machines. None of these posts `BlockEvent.BreakEvent` or calls Oritech's own `OritechPlatform.canPlayerBreakBlock`. Only the Portable Laser item and the Promethium Pickaxe call it. So FTB Chunks never sees the change, and a laser in the wilderness or in your own claim can strip a neighbour's base from about eight chunks away. No Integrated.211 component, no upstream JAR and no overlay JAR targets the Laser Arm.

FTB Chunks has no config key or tag that covers this. `edit_whitelist` and `interact_whitelist` only open blocks up, and the fake-player settings only apply to code that posts an event. So a mixin is the narrowest supported fix.

## Rule

The rule is the same one FTB Chunks 2101.1.24 uses for vanilla pistons (`PistonHelper.prevent`) and the one the proposed `create-claim-boundary` uses. It lives in `ClaimRule`, and a plain-JVM fixture checks it. An action is refused when all of these hold:

- the target block's chunk is claimed,
- it is not the same claimed chunk as the laser's block entity,
- the two owning teams differ (a laser in the wilderness counts as no team),
- the target team's block-edit mode is not public.

Allies are not exempt, the same as for vanilla pistons. A team that wants other teams' lasers to work in its land sets block edits to public. The check is active only while `piston_protection` is true (the FTB default, and not overridden by the Integrated.211 `ftbchunks-world.snbt`) and `disable_protection` is false. That gives one administrator switch with no hidden exception. It reads loaded claim data only. It never reads or loads chunks and never writes blocks.

## Mixin targets

Both targets are in Oritech 1.2.13 `rearth.oritech.block.entity.interaction.LaserArmBlockEntity`, with `remap=false`, `require=1` and the `server` list.

| Target | Injection | Effect |
| --- | --- | --- |
| `trySetNewTarget(BlockPos,Z)Z` | HEAD, returns false | Every block target passes here: the ray cast, the area queue and the Designator. A protected block is skipped like an out-of-range one, and the Designator reports an invalid target. |
| `fireAtBlocks(Level,BlockPos,BlockState,LaserArmBlockEntity)V` | HEAD, cancels | This is the single dispatch to every per-block behaviour. A target saved before the land was claimed is dropped without spending energy. The native tick re-scans every 40 ticks. |

Hunter mode, `fireAtLivingEntities`, is not changed.

## Inputs (SHA-256)

- Integrated.211 server ZIP `5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb` (read-only; its release lock pins every provider below)
- `oritech-neoforge-1.21.1-1.2.13.jar` `32600bf5b08fcf6d4a49e557f90ee45b238098170777872c8919d9fdb0a1b828`
- `ftb-chunks-neoforge-2101.1.24.jar` `4fd569936a0dc966e114d92d98277baec6c9b8337b215a30648b63f9cb860a1f`
- `ftb-teams-neoforge-2101.1.12.jar` `b3f33436070b7ae4a706280561f1d2f1d1eb1a089cb13ec9851e99646165aed2`
- `ftb-library-neoforge-2101.1.39.jar` `ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95`
- `architectury-13.0.12-neoforge.jar` `aa558d884c9d35399bf5471e042d6be30c32e4a1cf0a5d06a4480ad49dba3ac0`
- `geckolib-neoforge-1.21.1-4.9.3.jar` `20a1995e4074f387ff549e2c57ea79dd7d41ee83c6afb9dd6a6e840e592d1c47` (compile classpath only)
- NeoForge 21.1.266, Minecraft 1.21.1 SRG and extra, and sponge-mixin 0.16.4 from `testing/release-server-0.1.0-dev.integrated.21/libraries`, pinned in `build.py`

## Build

`py -3.13 -B development/experiments/claude-lead211-permissions-oritech-laser-claims/build.py`

Output: `testing/claude-lead211-permissions/oritech-laser-claims/atmx-oritech-laser-claims-0.1.0.jar`, SHA-256 `43c6e365de40b85458f5e0f794ee8b5f7ee7cae2cc6fcff177881744a821bb62`, and the receipt `oritech-laser-claims-0.1.0.json`. A second run reproduced the JAR byte for byte. The javac warnings about `Dist.CLIENT` come from annotations on client-only classes and do not matter here.

The candidate entry is in `proposed-plan.json` (parent preview.20, the `compiled` server-only entry). It needs no overlays and no `depends_on`. It adds no config and does not touch `config/ftbchunks-world.snbt`.

## Verified (static, 2026-12-09)

- Selection: the Integrated.211 ZIP hash and release lock pin all six provider JARs. The mod ID and artifact are not already packaged. Across all 468 upstream server JARs and 290 Integrated.211 JARs, jar-in-jar included, no class outside Oritech names `LaserArmBlockEntity`, so there is no Mixin-target collision.
- Native seams: `currentTarget` exists. `serverTick` is the only caller of `fireAtBlocks`, which dispatches `currentTarget` to `LaserArmBlockBehavior.fireAtBlock`. `trySetNewTarget` is called exactly three times: twice in `findNextBlockBreakTarget` and once in `setTargetFromDesignator`. `finishBlockBreaking` uses `Level.destroyBlock`. No Oritech laser block class calls `canPlayerBreakBlock` or posts `BreakEvent`. The FTB piston rule and its two switches are unchanged.
- Compiled scope: the build checks the injector annotations, the claim reads and the switches. It confirms there are no `setBlock`, `destroyBlock`, `removeBlock`, `getBlockState`, chunk-load or ticket calls.
- `ClaimRule` fixture: 7/7 pass.
- `build_candidate.compiled_addition` accepts the entry as `client=false, server=true`.

## Unverified

These need a disposable server, and launches are paused:

- Mixin application at runtime.
- A wilderness laser and a laser from another team refused at a claimed target, by both ray cast and Designator.
- Same-team targets across chunks, and public-edit targets, still work.
- A saved foreign target is dropped after load.
- An area addon skips only the protected cells.
- Performance: the native 40-tick re-scan is unchanged.

## Remaining gaps (not in this component)

- Hunter-mode entity damage across claims. FTB Chunks decides PvP and entity attacks separately.
- Oritech frame machines (Destroyer, Placer, Fertilizer) act inside a frame area that can enclose a foreign claim. `DestroyerBlockEntity.finishBlockWork` also uses `destroyBlock` directly. They are the next candidates for the same rule.

## Rollback

Remove `atmx-oritech-laser-claims-0.1.0.jar` from server `mods/`, or drop the component from the plan. Setting `piston_protection=false` also turns it off. It has no saved data, registry entries, config or world migration. Blocks a laser already broke are not restored.
