# Boss swab and spawner guard (BIO-05)

Requirement: BIO-05 (10.5): bosses and first victories must not be multiplied through the Mob Masher or Looting without a fight; do not bypass another mod's boss restriction. Tests: T-BIO-01..05 (runtime PENDING). Baseline: Integrated.211, parent Preview.20. Static verification only. No Minecraft launch.

## Gap
Mob Grinding Utils 1.1.10 lets a player swab a living mob and then spawn unlimited copies from an Entity Spawner into a Masher with Looting. Its native `mob_grinding_utils:no_swab` tag lists only `minecraft:wither` and `minecraft:ender_dragon`, and `no_spawn` is empty. Modded bosses (Cataclysm, Twilight Forest, Bosses of Mass Destruction, Aether, Undergarden, Eternal Starlight, Iron's Spellbooks, Ars Nouveau, Bumblezone) could be swabbed once during a fight, then spawned and mashed repeatedly with Looting XX. That reproduces boss drops and rare materials without any fight, which 10.5 forbids. The paid-Masher components do not look at this path.

## Change (data only, no code)
A new OpenLoader pack `atmx_boss_masher_guard` with `pack.mcmeta` (pack_format 48, as the other project packs) and two additive entity-type tags, `replace:false`, each holding `#c:bosses`:
- `mob_grinding_utils:no_swab`: the Mob Swab refuses these species.
- `mob_grinding_utils:no_spawn`: the Entity Spawner refuses these species, which also covers swabs taken earlier.

`#c:bosses` is the common tag the bosses mods already fill. From the pinned jars it holds eight Cataclysm bosses, four BOMD bosses (project-added `dimensional-bosses`), Twilight Forest's list, Aether, Undergarden, Eternal Starlight, Iron's Spellbooks, Ars Nouveau and Bumblezone entries. Because tags merge, upstream values stay. The tag follows later boss additions automatically. The plan expresses the project-added mod as `depends_on: ["dimensional-bosses"]` and pins `requires` `mob_grinding_utils 1.1.10+mc1.21.1`. There are no `upstream_sha256` pins because every destination is a new file.

## Verification (static)
`py -3.13 -B development/experiments/claude-lead211-mobloot-boss-spawn-tags/verify.py` checks: pins for the 211 client/server ZIPs, the MGU, Cataclysm and BOMD jars; upstream tags do not already contain `#c:bosses`; `ItemMobSwab` uses NO_SWAB and `TileEntityMGUSpawner` uses NO_SPAWN (class constants); the overlay content; the plan parent, `depends_on` and `requires`; no destination or MGU tag path in either 211 ZIP; `dimensional-bosses` is selected in the 211 receipt; and no existing plan mentions the pack. Result: 0 failures.

## Not covered or unverified
- The Industrial Foregoing Mob Imprisonment Tool has its own blacklist (a config) and is not changed here. Existing captured bosses are unaffected.
- Mobs outside `#c:bosses` (for example Warden or mini-bosses of mods that do not publish the tag) stay as before.
- A boss already inside a Masher via natural means is out of scope. Looting XX only applies to five common drops in this pack.
- Not checked in game: that OpenLoader tag reload reaches MGU's tag keys, that the spawner checks the tag at spawn time and not only at swab time (class constant shows use, not call site), and tag sync after `/reload`. Pending runtime test: swab a Wither Skeleton and a Cataclysm boss entity in a disposable world, expect refusal for the boss and normal behavior for the skeleton.

## Rollback
Omit the component from the plan, or delete `config/openloader/packs/atmx_boss_masher_guard` from the server. No saved data is changed.
