# Simply Swords Iron-to-Diamond weapon refits

Component key: `claude-lead216-weapons`. Requirement: COMBAT-01 ("wider roles remain open").

## Gap

Simply Swords 1.70.2 gives every iron and diamond weapon only a fresh crafting recipe. The native smithing upgrade starts at Diamond to Netherite. The project already added a paid Iron-to-Diamond refit for the Sai (`simply-sai-refit`) and removed the Simply Swords spears in favor of Backported Spears. The other 13 weapon types still force a player to throw away an enchanted iron weapon to reach diamond. Integrated.214's early-gear dungeon cache (`atmx_early_gear`) hands out Iron Cutlasses and Iron Rapiers as loot, so the gap shows up early in play.

The 13 weapon types and their roles:

| Role | Weapon types |
| --- | --- |
| Sustained sword | Longsword, Katana, Cutlass, Twinblade, Warglaive |
| Precision | Rapier |
| Heavy impact | Claymore, Greataxe, Greathammer |
| Reach polearm | Glaive, Halberd, Scythe |
| Thrown | Chakram |

## Recipes

There are 13 native `minecraft:smithing_transform` recipes in OpenLoader pack `atmx_simply_weapon_refit`, with IDs `atmx_simply_refit:refit_iron_<type>`. Each loads only when both `simplyswords` and `immersiveengineering` are present.

| Slot | Item |
| --- | --- |
| Template | `immersiveengineering:component_steel` (same template discipline as the Sai and Diamond Spear refits) |
| Base | `simplyswords:iron_<type>` |
| Addition | `minecraft:diamond_block` |
| Result | `simplyswords:diamond_<type>` ×1 |

## Cost (paid retention)

A fresh diamond weapon costs 2 diamonds (Claymore, Cutlass, Glaive, Katana, Longsword, Rapier, Twinblade, Warglaive) or 3 (Chakram, Greataxe, Greathammer, Halberd, Scythe), plus sticks and nuggets. A smithing addition consumes exactly one item. One Diamond would therefore discount the diamond cost, so the addition is a Block of Diamond (9 diamonds). The refit always costs:

- 6 or 7 more diamonds than a fresh craft,
- a Steel Mechanical Component (4 Steel Plates and 1 Copper Ingot, or 2 plates and 1 copper from the Engineer's Workbench blueprint),
- the iron weapon itself.

That premium buys keeping enchantments, wear, name, repair cost and compatible components, as in the Knightmetal armor refit, which also uses a block addition. Fresh recipes, the native Netherite upgrades and the Sai's one-diamond refit are unchanged. If the lead wants a lighter price, the addition is the only value to tune.

## Exact inputs

- Integrated.214 pairs. Each hash is checked against `reference/audits/integrated-development-candidate-214*.json` and the archive itself. Columns are client / server / shared lock.
  - `0.1.0-dev.integrated.214`: `e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b` / `a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd` / `10d7b3158ab0116ea25573bc8f6a78b8ab351ebcabc399b69e18db7c84546d37`
  - `-mobility.1`: `cb815c7bb2c61ea7815d59abd27d72d6505198b109270c371204d558b970ad17` / `6a0e7fa3f4f4b880b1f813ea9645446bb981f071eba6839390bca12f5f5e8d29` / `4a1dd0999276b9d736da8640ba2b5a2e5f3ed5bc1348b133dcd71694f74f5dfb`
  - `-skyfall.1`: `8a6e569e46e525e77ad8e85ff84f96255cb33e384c9f445e78d7067f55f504ee` / `6838960e519c1e06c95d342bc8f9918abd1a01fc428d1088e052f1cee37e1963` / `5bd2f5b305c19a77406105fb8f957632a091dff59e038b54d4f604242e415002`
  - `-stellar.1`: `df4bd8dea9b81eaf537efcf19d4e8dfcb715df53c3d8e52e459e8ca6dbcdba41` / `2c41b2946d1d5998ba23817869246a3caa534f86b5bb069036b2cf308a57dbdc` / `635a767fcaee4250da3535dcfb542daa0cc7413aac1327d860a9ea14178e337a`
- Parent `0.1.0-preview.20`, the same client and server hashes as in the plan.
- `downloads/candidates/simplyswords-neoforge-1.70.2-1.21.1.jar` `5e75bd66ea489079d60c9c1ed98762550fbc0bee88cd7af399f17bbeb56608c3`. This is the publisher JAR of project component `simply-swords`, and it matches each lock's addition row.
- Upstream `downloads/ServerFiles-8.6.zip` `394e4b38…c894`. It contains `ImmersiveEngineering-1.21.1-12.4.2-194.jar` `45942985…debc`.
- The project script `kubejs/server_scripts/atm10expanded/simply_swords.js` `5f771f84bfe42c023ba427283009fe3e0247588568f744d458be42efa4902029` is pinned. It only removes the Simply Swords spears and re-costs the Iron Sai.

Plan (`proposed-plan.json`):

- `depends_on`: `["simply-swords", "field-manual"]`. Simply Swords is added by a project component.
- `requires`: `immersiveengineering` 12.4.2-194, `openloader` 21.1.5 and `patchouli` 1.21.1-93-NEOFORGE, all ATM10 baseline.

The component has 15 overlays: `pack.mcmeta`, 13 recipes and the Field Manual entry `simply_weapon_refit.json` in `atm10expanded:operations`. Per-file hashes are in `testing/claude-lead216-weapons/verify-evidence.json`.

## Build and verify

```
py -3.13 -B development/experiments/claude-lead216-weapons/build.py
```

The build writes `testing/claude-lead216-weapons/atmx-simply-weapon-refit-0.1.0.zip`. It is deterministic, with SHA-256 `2996cd9cc78180fc6b0220971d1bc8d61705eb0a3bb840a5983af70313170686`.

## Verified (static and detached, 2026-12-09)

- All four Integrated.214 client and server archives and their locks match the audit records. Each lock has the preview.20 parent, the `simply-swords`, `simply-sai-refit` and `field-manual` components, the Simply Swords addition row and the baseline IE, OpenLoader and Patchouli pins.
- None of the 15 destinations appears in any lock's `overlay_sha256` or `server_overlay_sha256`, or in either archive. None of the 13 recipe IDs is used by an overlay recipe path or a KubeJS string, and the namespace is unused in the Simply Swords JAR.
- No other smithing recipe uses any of these iron weapons as its base. The only other overlays that name these weapons are the two pinned early-gear loot and advancement files. No other project KubeJS script mentions `simplyswords`. Upstream KubeJS does not mention Simply Swords or the Steel Mechanical Component.
- For each type, the native iron and diamond crafts share one pattern, with diamonds in place of the iron ingots. The fresh cost is 2 or 3 diamonds, below the 9-diamond block, and the native Netherite smithing continues from the diamond weapon. The IE component recipes are pinned.
- **Simply Swords config (follow-up, 19:40):** the upstream archive ships no `config/simplyswords*` file. The only one in every Integrated.214 pair is `config/simplyswords/loot.toml` (`a10bdb5ecf21fc342cdf6096058ba8cb449c1acb73b7be3f46bdf41c3e939380`, identical on client and server). It sets loot weights only and has `disabledUniqueWeaponLoot = []`, and it names none of the 13 types. The JAR's config classes (`LootConfig`, `GeneralConfig`, `WeaponAttributesConfig` and others) expose no item or recipe toggle, so none of the 13 iron or diamond types can be disabled or removed through config.
- **Block of Diamond (follow-up):** nothing overrides `data/minecraft/recipe/diamond_block.json`. That covers every upstream file and mod JAR, every Integrated.214 overlay, every JAR packaged in the server ZIP, and every lock addition or replacement JAR, each pinned to its lock SHA-256: the `downloads/candidates` cache and the two Modrinth supplements in `development/experiments/assembly-control/artifacts/`. No project KubeJS script mentions `minecraft:diamond_block`. Two upstream scripts mention it only as a machine ingredient, and both are pinned: `auto_forge.js` and `auto_hephaestus_forge.js`. The upstream remove calls touch no diamond block recipe.
- The template matches the integrated Sai refit's template. Mutation check: changing one addition to a single Diamond makes the build fail.

## Unverified

- Native codec decoding of these 13 files and the in-game recipe load. No launch was allowed and no Java fixture was written. The recipe shape is the same as the codec-tested Sai refit.
- Live Smithing Table UI, JEI and real carryover of enchantments and Apotheosis data.
- Weapon stats and balance. Simply Swords stats were not read from bytecode in this pass, and the refit changes no stats.

## Rollback

Remove the 15 overlays. New refits stop. Weapons already refit remain native diamond Simply Swords items. The component has no save data, Java or config changes.
