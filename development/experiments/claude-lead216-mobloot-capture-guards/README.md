# Boss capture guard (BIO-05)

Requirement: BIO-05 (10.5), bosses must not be captured, relocated or multiplied without a fight and no other mod's boss restriction is bypassed. Tests T-BIO-01..05 (runtime PENDING). Baseline: Integrated.214, parent Preview.20. Static verification only. No Minecraft launch.

## Audit scope
Every mob capture, duplication, spawner-reconfiguration and soul-to-spawn route found by class and tag scan of the 797 locked server jars plus `downloads/candidates` (class names Spawner, Capture, Catcher, Cage, Jar, Soul*, Imprison, Duplicat; every `data/*/tags/entity_type` file with a blacklist-like name). Key finding: the upstream ATM10 KubeJS script `kubejs/server_scripts/Tweaks/tags.js` (sha256 `900e37ef...ce83`, not touched by any project overlay) already defines `allthemods:jank_blacklist` containing `#c:bosses` and adds it to `mob_grinding_utils:no_swab/no_spawn`, `industrialforegoing:mob_duplicator_blacklist/mob_crusher_blacklist`, `enderio:soul_vial_blacklist/spawner_blacklist`, `apothic_spawners:blacklisted_from_spawners`, `ars_additions:source_spawner_denylist`, `oritech:spawner_blacklist`, `occultism:soul_shattered_deny_list`, `justdirethings:paradox_deny`, and (through the Apothic list) `neovitae:deny_imprisonment`. The lead211 MGU and IF overlays are therefore additive and redundant with that script (harmless).

## Gap closed
Five routes read only NeoForge `c:capturing_not_supported`, plus a hard-coded Ender Dragon and Wither check or a tiny own list, and `#c:bosses` is not in that tag (it holds Aether, Mowzie, Artifacts mimic, Astral Sorcery, SecurityCraft, Mekanism robit and similar):
- Ars Nouveau Containment ritual (`RitualMobCapture.canJar`: whitelist, then `jar_blacklist` which is `#ars_nouveau:familiar` + `#c:capturing_not_supported`, then any non-player living entity). Cataclysm, Twilight Forest, Eternal Starlight, Iron's Spellbooks and BOMD bosses could be jarred.
- Just Dire Things Creature Catcher (`CreatureCatcherEntity.canCapture`: `c:capturing_not_supported`, then `creature_catcher_deny` = Ender Dragon only).
- Sophisticated Backpacks Mob Catcher (`MobCatcherHandler.getEligibilityError`: instanceof EnderDragon/WitherBoss, then `c:capturing_not_supported`, then config `entityBlockList`).
- Supplementaries cage and jar (`capture_blacklist` lists `#c:capturing_not_supported`; size gating applies).
- Create: Enchantment Industry ender-woven bag `CaptureEntityBehaviour`.
Also consumers that benefit: Apothic Enchanting Ender Lead, Shrink API, Utilitarian Yanking Rope, Primal Magick tag helper, Create seats (`ignore_seat`), Productive Bees and Bumblezone bee pickup lists.

## Change (data only)
OpenLoader pack `atmx_boss_capture_guard` (`pack_format` 48) with one additive tag, `replace:false`, `["#c:bosses"]`: `data/c/tags/entity_type/capturing_not_supported.json`. This is the native hook for all five routes (the Sophisticated Backpacks config `entityBlockList` was rejected: it would need a full-file overlay of an existing generated server config). All destinations are new files; no overlay owner's file is replaced. `requires`: ars_nouveau 5.13.5, create_enchantment_industry 2.5.4b, justdirethings 1.5.7, sophisticatedbackpacks 3.26.21, supplementaries 1.21.1-4.1.1 (all present in `reference/mods`). No `depends_on`: `#c:bosses` always exists in the base.

## Routes checked and already safe
- Apothic Spawners: native `blacklisted_from_spawners` = warden, elder guardian, `#c:bosses`.
- EnderIO soul vial and powered spawner: native `soul_vial_blacklist` and `spawner_blacklist` hold `#c:bosses`.
- Occultism soul gems: native `soul_gem_deny_list` and `fragile_soul_gem_deny_list` hold `#c:bosses`.
- Forbidden Arcanus Quantum Catcher: `quantum_catcher_blacklisted` holds `#c:bosses`.
- PneumaticCraft Vacuum Trap: `VacuumTrapBlockEntity` references `Tags$EntityTypes.BOSSES` in bytecode.
- Ars Additions source spawner: native `source_spawner_denylist` holds `#c:bosses`.
- Industrial Foregoing Imprisonment Tool (hard-coded `c:bosses`), Duplicator (jank + lead211 overlay), MGU swab and spawner (jank + lead211 overlay), Oritech spawner controller (`spawner_blacklist` with jank), Neovitae imprisonment array (`deny_imprisonment` via Apothic list).
- Draconic Evolution Stabilized Spawner: boss mob souls gated by `DEConfig.allowBossSouls`, default false (bytecode `iconst_0`; no package config sets it).
- Mystical Agriculture soul jar and Soulium spawner: fixed `ModMobSoulTypes` set, no boss type.
- Productive Bees (bees only), Easy Villagers (villagers only), Mekanism (no entity capture), EvilCraft Box of Eternal Closure (Vengeance Spirits only), Oritech Mob Capture item (fixed target list, kills and converts).
- Twilight Forest boss spawners and own jar tag: not capture routes.

## Not covered
- RFTools Utility Syringe and Spawner: syringes are filled by left-clicking any living entity and the spawner has no entity tag or config hook (bytecode scan, no boss reference). No data overlay possible. Needs a recipe removal or a companion mixin, a lead decision.
- Hostile Neural Networks models for Wither, Ender Dragon, Elder Guardian, Allthemodium Piglich and Twilight Forest bosses give Fabricator drops (nether star, dragon egg) from the HNN lane (BIO-01); not a capture route and not changed.
- Ars `jar_release_blacklist` (Ender Dragon, release only) and bosses already jarred in older saves are not changed. Existing captured bosses are unaffected.
- Not checked in game: OpenLoader tag reload reaching `c:capturing_not_supported`, KubeJS `add` order against the datapack tag, `/reload` sync. Runtime test: try the Containment ritual, Creature Catcher and Backpack Mob Catcher on `cataclysm:ignis` and a Zombie in a disposable world; expect refusal for the boss only.

## Verification (static)
`py -3.13 -B development/experiments/claude-lead216-mobloot-capture-guards/verify.py` checks pins (214 client/server ZIPs, Ars, JDT, SBP, Supplementaries, CEI, `tags.js`), consumer bytecode references, the Ars and Supplementaries tags, no jar adding `#c:bosses` to the tag upstream, overlay content, plan parent and `requires` against `reference/mods`, no collision with the 214 archives or any plan, and the jank_blacklist evidence. Result: 0 failures.

## Rollback
Omit the component or delete `config/openloader/packs/atmx_boss_capture_guard`. No saved data changes.
