# RFTools syringe and spawner boss guard (BIO-05)

Requirement: BIO-05 (10.5), bosses must not be captured, relocated or multiplied without a fight. Tests T-BIO-01..05 (runtime PENDING). Closes the "Not covered" RFTools item in `development/experiments/claude-lead216-mobloot-capture-guards/README.md`. Baseline: Integrated.215, parent Preview.20. Static verification only. No Minecraft launch.

Component key `rftools-syringe-boss-guard`, mod `atmxrftoolsbossguard` 0.1.0, server-only Mixin JAR `atmx-rftools-boss-guard-0.1.0.jar` (sha256 `fb26d4e7e17793a538bc30f2badd65f687ba6d19bdccfba6ec8c5462ee498553`). `requires`: `rftoolsutility` `1.21-7.0.13`. No `depends_on`.

## Gap
RFTools Utility 1.21-7.0.13 (`rftoolsutility-1.21-7.0.13.jar`, sha256 `2efc3224...0c77`, locked by Integrated.215):
- `SyringeItem.onLeftClickEntity` fills the held syringe with `findSelectedMobId(entity)` (= the entity type id) for any `LivingEntity`. No tag, config or boss check. NeoForge `CommonHooks.onPlayerAttackTarget` calls it on the server for every melee hit.
- `SpawnerTileEntity` takes the mob from the syringe in slot 0 (`testSyringe`), stores it in `SpawnerData`, accepts matter for it (`addMatter`, fed by the Matter Beamer) and spawns it in `tickServer` when it has a spawner recipe. RFTools ships 71 spawner recipes, including `minecraft:wither` and `minecraft:ender_dragon`, both in NeoForge `#c:bosses`. A filled Wither or Dragon syringe therefore turns into a boss farm.
- Other routes to a boss mob in the spawner: a syringe filled before this guard (old saves), creative-tab syringes (one per spawner recipe, Wither and Dragon included), `/give` with a `syringe_data` component, and a Spawner item that keeps its `SpawnerData` component when broken and placed again.
- No KubeJS script, datapack or other JAR in Integrated.215 adds or changes `rftoolsutility:spawner` recipes or names the two target classes (full scan of 468 baseline and 302 overlay JARs plus the server ZIP's data and scripts). The 16 environmental-module recipes that consume filled syringes use only non-boss mobs.

## Change (server-only Mixin)
`BossGuard` resolves the entity type and tests `Tags.EntityTypes.BOSSES` (`#c:bosses`) through the plain rule `BossRule.refuses`. No id, or an id that names no registered type, is left to RFTools.
- `SyringeBossMixin` (target `SyringeItem`, `remap=false`): `findSelectedMobId(Entity)` HEAD, cancellable, returns `null` for a boss. The upstream branch then jumps straight to the super call, so the stack is not written (no mob, no level change). A second HEAD inject on `onLeftClickEntity` only resends the server's unchanged inventory (`containerMenu.sendAllDataToRemote()`) to the player, because the client has no copy of the guard and fills its own stack locally. The hit itself still lands (the method keeps returning `false`).
- `SpawnerBossMixin` (target `SpawnerTileEntity`, `remap=false`), three `@WrapOperation` reads, `require=1, allow=1` each, that report a boss id as `null`:
  - `testSyringe` -> `SyringeData.mob()`: the spawner records no mob and clears matter exactly as for an empty syringe (upstream behaviour when the syringe is removed or changed). The boss syringe stays in the slot unchanged.
  - `addMatter` -> `SpawnerData.mob()`: the spawner refuses Matter Beamer matter (the beamer keeps it).
  - `tickServer` -> `SpawnerData.mob()`: no spawn, no energy or matter spent, for any stored boss mob (old saves, item component).
The guard only reads; it writes no stack, spawner data or world state (checked in the compiled classes). Mixins are listed under `server` only.

## Exact inputs
Integrated.215 server ZIP `0b5a7dc9...ccbc6`; `rftoolsutility-1.21-7.0.13.jar` `2efc3224...0c77`, `mcjtylib-1.21-9.0.22.jar` `f4b66e52...d060`, `rftoolsbase-1.21-6.0.11.jar` `5195ba53...4b00` (compile classpath, all locked by 215); NeoForge 21.1.266 universal and server, Minecraft 1.21.1 srg and extra, sponge-mixin 0.16.4, MixinExtras 0.5.5 from `testing/release-server-0.1.0-dev.integrated.21/libraries` (same pins as the lead216 permissions components). Full hashes in `build.py` and the receipt.

## Verified (static)
`py -3.13 -B development/experiments/claude-lead216-rftools-syringe/build.py`, all PASS, run twice with identical JAR bytes:
- Pins of the 215 ZIP, its lock and the three RFTools-family JARs; no other baseline or overlay JAR names `SyringeItem` or `SpawnerTileEntity`; mod not yet packaged.
- javap seams: `findSelectedMobId(Entity)` private, one caller; in `onLeftClickEntity` its result is `ifnull`-checked and the branch lands on the `BaseItem.onLeftClickEntity` super call; `ItemStack.set` comes only after it. `testSyringe` resets the mob, reads `SyringeData.mob()` once and clears/returns on null. `tickServer` reads `SpawnerData.mob()` once and returns on null before `getMobData`, `Tools.getEntity` and `Level.addFreshEntity`. `addMatter` reads it once and returns `false` on null before `getMobData`. Neither class reads any tag today. Spawner recipes include Wither and Ender Dragon; NeoForge `#c:bosses` holds both; NeoForge calls `Item.onLeftClickEntity` from `onPlayerAttackTarget`.
- Compiled scope: both mixins target one class each with `remap=false` and `require=1`; no `ItemStack.set`, `setData`, `withMob`, `clearMatter`, `addFreshEntity`, block or damage calls in any class; mixin config server-only.
- Detached fixture `fixture/BossRuleFixture.java`: `PASS 11 BossRule cases` (Wither, Dragon, modded and Twilight bosses refused; Zombie, untagged Elder Guardian, empty syringe, unregistered id and an emptied tag allowed).
- Plan: `require_baseline` and `checked_jar` from `build_candidate.py` accept the plan entry (rftoolsutility 1.21-7.0.13 matches `reference/mods/rftoolsutility.json`).
- Receipt: `testing/claude-lead216-rftools-syringe/rftools-boss-guard-0.1.0.json`.

## Unverified (runtime, launches paused)
- Mixin application at server boot (the three `WrapOperation` reads and two injects), and no conflict with other transformers.
- Left-click a Wither (or `cataclysm:ignis`) with an empty syringe: syringe stays empty on the client after the resync, boss takes the normal hit. Zombie: syringe fills as before.
- Insert a pre-filled Wither syringe (creative or `/give`) into a powered Spawner fed by a Matter Beamer: no mob shown, beamer keeps matter, nothing spawns. Zombie syringe: unchanged behaviour.
- Spawner whose saved `SpawnerData` already names `minecraft:wither`: idles without spawning or spending matter.
- Whether the client briefly shows a filled syringe before the resync, and whether a client-only GUI display of the stored mob differs.
- Runtime contents of `#c:bosses` in the pack (static: NeoForge Wither and Dragon plus whatever mods add).

## Not covered / design notes
- Only `#c:bosses` is refused. `minecraft:elder_guardian` has an RFTools spawner recipe but is not in NeoForge's `#c:bosses`; it stays spawnable unless a pack tag adds it (lead decision; same rule as the capture guard component).
- No player message on refusal: `Component` needs Brigadier on the compile classpath, and the request was to change nothing for the player. Can be added later.
- Syringes or spawners already holding a boss are not cleared or destroyed; they simply stop working for that mob.
- Single-player/integrated clients do not load server-only mixins; the component ships only in the server package.

## Rollback
Omit the component (or delete `mods/atmx-rftools-boss-guard-0.1.0.jar` from the server). No saved data is written; existing syringes and spawners resume upstream behaviour.
