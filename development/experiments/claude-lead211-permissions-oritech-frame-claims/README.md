# Oritech frame and hunter claim boundary (`atmxoritechframeclaims` 0.1.0)

Requirements: ATMX-REQ-001 §17.2 MP-02 (mining machines, indirect actions and fake players must not bypass claims; automated grinders must not wreck other teams' bases). Acceptance test: T-MP-01. Server-only companion. It is independent of `oritech-laser-claims` (`atmxoritechlaserclaims`): neither depends on the other, and they share no Mixin target class. Lane notebook: `reference/coordination/claude-wave-205/lead211-permissions.md`.

## Gaps

- **Frame machines.** The Oritech 1.2.13 Destroyer, Placer and Fertilizer work every cell inside a machine frame, and a frame built in the wilderness can enclose someone else's claim. Their `finishBlockWork` changes blocks directly:
  - Destroyer: `destroyBlock` and `setBlockAndUpdate`
  - Placer: `setBlockAndUpdate`
  - Fertilizer: `setBlock` and `setBlockAndUpdate`

  None of them posts `BreakEvent` or calls `OritechPlatform.canPlayerBreakBlock`, so FTB Chunks never sees the change.
- **Enderic Laser hunter mode.** With hunter addons, the laser damages living entities up to 64.5 blocks away (`4^min(addons,3) + 0.5`). `LaserArmEntityBehavior.fireAtEntity` calls `LivingEntity.hurt` with a lightning-bolt damage source and the laser's fake player as attacker. A neighbour's livestock, pets and colonists can be killed from outside their claim. The creeper behaviour (`$2`) also powers the creeper first. The player behaviour (`$1`) only charges items and deals no damage.

FTB Chunks has no config key or tag that covers code that posts no event, so a narrow mixin is the fix.

## Rule

The rule is the same as in `oritech-laser-claims`, `create-claim-boundary` and FTB Chunks 2101.1.24 `PistonHelper.prevent`. It lives in `ClaimRule`, and a plain-JVM fixture checks it. An action is refused when all of these hold:

- the target cell's chunk (or the attacked entity's block position) is claimed,
- it is not the machine's own claimed chunk,
- the owning teams differ (a machine in the wilderness counts as no team),
- the target team's block-edit mode is not public.

Allies are not exempt. The check is active only while `piston_protection` is true (the FTB default, and not overridden in Integrated.211) and `disable_protection` is false. It reads loaded claim data only, and never loads chunks, writes blocks or deals damage.

Entities are judged by the same claim rule as blocks. FTB Chunks itself does not protect living mobs from players. This rule only stops an ownerless remote machine from reaching into another team's land.

## Mixin targets

All targets are `remap=false` and in the `server` list. None is `LaserArmBlockEntity`.

| Target | Injection | Effect |
| --- | --- | --- |
| `FrameInteractionBlockEntity.serverTick` → `hasWorkAvailable(BlockPos)Z` | MixinExtras `@WrapOperation`, `require=1`, `allow=1` | A protected cell reports no work, so the head moves on as it does over an empty cell. |
| `FrameInteractionBlockEntity.serverTick` → `finishBlockWork(BlockPos)V` | `@WrapOperation`, `require=1`, `allow=1` | Skips a cell that was claimed while the head was already working on it. |
| `LaserArmEntityBehavior.fireAtEntity(Level,LaserArmBlockEntity,LivingEntity)Z` | HEAD, returns false | No hunter damage into foreign claims. The laser drops the target and loads the next one without spending energy. |
| `LaserArmEntityBehavior$2.fireAtEntity(...)Z` (creeper) | HEAD, returns false | No powering of creepers that stand in foreign claims. |

MixinExtras 0.5.5 ships inside NeoForge 21.1.266, so it is not a new dependency.

## Inputs (SHA-256)

- Integrated.211 server ZIP `5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb` (read-only; its lock pins every provider below)
- `oritech-neoforge-1.21.1-1.2.13.jar` `32600bf5b08fcf6d4a49e557f90ee45b238098170777872c8919d9fdb0a1b828`
- `ftb-chunks-neoforge-2101.1.24.jar` `4fd569936a0dc966e114d92d98277baec6c9b8337b215a30648b63f9cb860a1f`
- `ftb-teams-neoforge-2101.1.12.jar` `b3f33436070b7ae4a706280561f1d2f1d1eb1a089cb13ec9851e99646165aed2`
- `ftb-library-neoforge-2101.1.39.jar` `ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95`
- `architectury-13.0.12-neoforge.jar` `aa558d884c9d35399bf5471e042d6be30c32e4a1cf0a5d06a4480ad49dba3ac0`
- `geckolib-neoforge-1.21.1-4.9.3.jar` `20a1995e4074f387ff549e2c57ea79dd7d41ee83c6afb9dd6a6e840e592d1c47` (compile classpath only)
- MixinExtras 0.5.5 from the NeoForge universal JAR `f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf`. NeoForge, Minecraft and sponge-mixin are pinned in `build.py`.
- Independence check input: `atmx-oritech-laser-claims-0.1.0.jar` `43c6e365de40b85458f5e0f794ee8b5f7ee7cae2cc6fcff177881744a821bb62`

## Build

`py -3.13 -B development/experiments/claude-lead211-permissions-oritech-frame-claims/build.py`

Output: `testing/claude-lead211-permissions/oritech-frame-claims/atmx-oritech-frame-claims-0.1.0.jar`, SHA-256 `c8146fb3976d665a72cba1445204807eb8aeb3b32f6aefc67a4604d6d8ab6c27`, and the receipt `oritech-frame-claims-0.1.0.json`. A second run reproduced the JAR byte for byte. The `Dist.CLIENT` javac warnings do not matter here.

The candidate entry is in `proposed-plan.json` (parent preview.20, a server-only `compiled` entry). It needs no overlays or `depends_on`, and adds no config.

## Verified (static, 2026-12-09)

- **Selection:** the Integrated.211 ZIP and lock pin all six providers. Across 468 upstream JARs, 290 Integrated.211 JARs and the laser component, jar-in-jar included, no class outside Oritech names `FrameInteractionBlockEntity`, `LaserArmEntityBehavior` or `LaserArmEntityBehavior$2`. There is no Mixin-target collision, and no target is shared with the laser component.
- **Frame seams:**
  - `hasWorkAvailable(currentTarget)` and `finishBlockWork(lastTarget)` are each called exactly once in the class, in `serverTick`.
  - The only classes outside the base package that extend the frame bases are the Destroyer, Placer and Fertilizer. None overrides `serverTick`.
  - Each `finishBlockWork` changes blocks directly, and none checks permissions.
- **Hunter seams:**
  - The base `fireAtEntity` calls `hurt` with the laser's fake player.
  - The registry maps PLAYER to `$1` (power only, no `hurt`) and CREEPER to `$2`, which powers the creeper before calling the base method.
  - `LaserArmBlockEntity.fireAtLivingEntities` is the only dispatch.
- **FTB:** the piston rule and both switches are unchanged.
- **Compiled scope:**
  - The class-level `@Mixin` targets are exact.
  - The injector counts, `allow`, `require` and `remap=false` are checked.
  - There are no block reads or writes, no `hurt`, and no chunk loads or tickets.
- **Fixture:** `ClaimRule` passes 7/7.
- **Plan entry:** `build_candidate.compiled_addition` accepts the entry as `client=false, server=true`.

## Unverified

These need a disposable server, and launches are paused:

- Mixin application at runtime, including the anonymous `$2` target and MixinExtras wrapping.
- A wilderness frame enclosing a claim skips only the claimed cells, for the Destroyer, Placer and Fertilizer.
- A same-team frame across chunks and public-edit claims still work.
- Hunter mode spares mobs and creepers in foreign claims but still hunts in its own claim and in the wilderness.

## Remaining gaps

- A Destroyer in quarry mode works downward in the same column, which stays in the same chunk, so the rule still holds. This was not separately verified.
- Item pickup by frame machines and power transfer to players are unchanged.
- Other ownerless Oritech machines (Treefeller, Pump, Drone Port) were not reviewed.

## Rollback

Remove `atmx-oritech-frame-claims-0.1.0.jar` from server `mods/`, or drop the component from the plan. `piston_protection=false` also turns it off. It has no saved data, registry entries, config or world migration. Earlier changes are not restored.
