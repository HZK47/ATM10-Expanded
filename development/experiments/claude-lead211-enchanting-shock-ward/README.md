# Shock Ward (energy protection family)

Requirements: ENCH-04 (section 11.4, "Energy" candidate protection). Related tests: T-ENCH-01 (no ordinary table, trade or loot source), T-ENCH-02 (anvil tiers and real XP payment), T-ENCH-04 (Transcendent restrictions unchanged), T-SAVE-01 (new saved enchantment ID).

Shock Ward I is a paid, data-only enchantment for native Netherite Leggings. It is the fifth specialized ward and fills the one armor slot the earlier wards leave free: Radiation Attenuation (helmet), Arcane Ward (chestplate), Impact Ward (Elytra) and Frost Ward (boots). No code, Mixin or saved-data schema is added.

## Acquire and apply

1. Craft one Shock Ward I book from one Book, one Trident, two Lightning Rods and one Netherite Scrap (shaped: rods above and below the book, Trident on the left, Scrap on the right). The craft consumes all five items and returns nothing.
   - Tridents come only from Drowned equipment drops (checked in the selected `Drowned.populateDefaultEquipmentSlots`). Lightning Rods are crafted from copper. Netherite Scrap comes from Ancient Debris.
   - Picking up a Trident unlocks the recipe in the normal recipe book.
   - A vanilla ingredient matches any Trident, including an enchanted one. Players should use a spare Trident.
2. Apply the book to Netherite Leggings in any anvil from the Iron Anvil up, and pay the native XP quote. Rank I is the original maximum, so Progressive Anvils admits it at Iron and refuses rank II everywhere.
3. The ward has no exclusive set. Protection, Blast Protection, Mending and Unbreaking stay ordinarily compatible, and it uses no Transcendent allowlist entry. The existing Transcendent rules for mixed vanilla protections are unchanged.

The enchantment is in no table, treasure, tradeable, random-loot, mob-equipment or Create Blaze Enchanter tag on any Integrated.211 variant. A legitimate book can still be traded or reproduced through the existing paid library and printing machinery. The CEI rank-I print costs 37 XP at the pinned 1.0 multiplier.

## What it protects

From the equipped legs slot, the ward adds 6 enchantment protection points (EPF) when the damage type is in `atmxshockward:warded_shock`. That tag resolves, on all four Integrated.211 variants, to:

- `#minecraft:is_lightning`: `minecraft:lightning_bolt` (storms, Channeling), `cataclysm:lightning` (Scylla), `ars_elemental:spark`, and `mekanism:sps`. Mekanism's SPS type bypasses enchantments, so the predicate's bypass guard leaves it unprotected.
- Mob and boss electricity: `iceandfire:dragon_lightning`, `goety:lightning`, `goety:shock`, `goety:direct_shock`, `goety:indirect_shock`, `aether:thunder_crystal`, `eternal_starlight:electric_shock`.
- Industrial hazards: `immersiveengineering:wire_shock`, `railcraft:electric`, `railcraft:track_electric`, `createaddition:tesla_coil`.

Modded entries are `required: false`, so removing one provider does not break the tag. The following are deliberately left out:

- Player base defenses and turrets: SecurityCraft electrified fences, MFFS fields, and IE tesla coils and razor wire.
- Iron's Spellbooks lightning school, which has its own resistance attribute.
- Sonic and void types, which bypass the enchantment stage.

Under the selected Apothic Attributes 2.11.0 default (`1 - min(0.025 * protPoints, 0.85)`), 6 EPF is 15 percentage points within the shared 85% cap. At the enchantment stage, a 5 HP natural bolt drops to 4.25 HP. A saturated loadout stays at the 85% ceiling and still takes positive damage, so there is no immunity. These figures come from the detached fixture, not from gameplay.

## Build and verify

`py -3.13 -B development/experiments/claude-lead211-enchanting-shock-ward/build.py` (about 60 s). The script checks the following:

- The exact four Integrated.211 pairs (release lock, server ZIP and client ZIP SHA-256), the original ATM10 8.6 server and client archives, and the vanilla data JAR `24a5d2d1…30fd`.
- Pinned providers: OpenLoader 21.1.5, Apothic Attributes 2.11.0, Apothic Enchanting 1.6.4, Progressive Anvils 0.1.0 `bad4dd87…18a1`, Placebo 9.9.4, CEI 2.5.4b and Industrial Foregoing 3.6.39.
- Every selected JAR (including jar-in-jar) and both overlays:
  - The `atmxshockward` namespace and `atmx_shock_ward` pack folder are unused.
  - No server script touches the ward or `is_lightning`.
  - No other recipe uses both Trident and Lightning Rod.
  - No enchantment tag reaches the ward.
  - No CEI custom price covers the ward.
  - No CEI or Apothic Attributes config overrides are present.
- The resolved warded set equals the expected 15 identities, each with a registered damage type, and its only bypass overlap is `mekanism:sps`.
- Native emitters and sources through `javap`:
  - `Entity.thunderHit` uses `lightningBolt`, and the enchantment-stage order in `getDamageAfterMagicAbsorb` is unchanged.
  - The Drowned Trident source, the Lightning Rod and Netherite Scrap recipes, and the vanilla `is_lightning` tag are unchanged.
  - The Apothic formula, the Progressive Anvils authority and the OpenLoader data loader are present.
- `NativeShockReadback.java` (28 assertions) decodes the pack with the real 1.21.1 codecs, the pinned modded damage-type JSONs and a detached classpath. It checks:
  - The item and slot scope, one rank, and the cost of 15.
  - That every warded type is admitted, and that bypass, unrelated and widened-tag types are refused.
  - The 6 EPF value and the Apothic arithmetic.
  - The CEI quote of 37 XP.
  - Compatibility with Protection, Blast Protection, Mending and Unbreaking, and the Iron-tier admission.
  - The exact recipe, including refusal of substitutes and full consumption.
  - The recipe-only advancement.

Outputs, written to `testing/claude-lead211-enchanting/shock-ward-build/` (`freeze` refuses to overwrite different bytes):

- `atmx-shock-ward-0.1.0.zip` SHA-256 `3cd90575ba98c15e126765e3759e1cbec04b86d48f90f1787d3060d3fc3789e8`. Two runs produced identical bytes.
- `verification.json` SHA-256 `fb883e73dcca446ecbf8cd6400edb6ce3c23072382785bec12d152185e938be9`.

Deployment: copy `pack/` to `config/openloader/packs/atmx_shock_ward/` on both sides. See `proposed-plan.json`, whose parent is preview.20 and which depends on `enchantment-source-progression`.

## Verified (offline only)

Pins, tag resolution and bypass overlap across all four Integrated.211 variants, the collision checks above, native codec decoding, the predicate, the protection arithmetic, anvil-tier admission, the CEI quote and recipe behavior.

## Unverified

- No Minecraft launch. OpenLoader load order and client registry sync of the new enchantment are untested.
- In-game anvil UX and XP payment, and the recipe-book unlock.
- An actual lightning strike, boss attack or industrial shock against a player. Only the registration of the modded damage types was checked. Which code paths emit each modded type, and whether each hits players, was not traced. `cataclysm:lightning` is referenced from the Scylla classes.
- Interaction with other armor-stage providers (for example MekaSuit or Draconic shields absorbing first). Stacking belongs to the `defense` lane.

## Rollback

Stop the server and remove `config/openloader/packs/atmx_shock_ward/` on both sides. The pack adds the saved enchantment ID `atmxshockward:shock_ward` to books and leggings. Before first use, keep a stopped pre-install world and profile snapshot, and restore it for a clean removal once players have the enchantment. Without that snapshot, books and leggings that hold the missing ID may not decode cleanly. This behavior has not been tested.
