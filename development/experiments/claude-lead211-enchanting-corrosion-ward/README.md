# Corrosion Ward (corrosion protection family)

Requirements: ENCH-04 (section 11.4, "Corrosion" candidate protection). Related tests: T-ENCH-01 (no ordinary table, trade or loot source), T-ENCH-02 (anvil tiers and real XP payment), T-ENCH-04 (Transcendent restrictions unchanged), T-SAVE-01 (new saved enchantment ID).

Corrosion Ward I is a paid, data-only enchantment for native Netherite Helmets. It is the sixth specialized ward. It adds no code, Mixin or saved-data schema.

## Slot choice: sharing the helmet

Every armor slot already holds a ward:

| Slot | Ward |
| --- | --- |
| Helmet | Radiation Attenuation |
| Chestplate | Arcane Ward |
| Elytra | Impact Ward |
| Leggings | Shock Ward |
| Boots | Frost Ward |

The helmet is the right slot to share for four reasons:

- Radiation Attenuation has no `damage_protection` effect. It only reduces Mekanism's ambient dose through its companion JAR, so two wards never stack enchantment protection points (EPF) on one piece.
- Corrosion and radiation together give a coherent "hazmat helmet" identity.
- Radiation Attenuation has no exclusive set. The fixture proves the two enchantments are ordinarily compatible on the same Netherite Helmet.
- The other shared-slot candidates would put two damage wards on one piece: Arcane (chest) or Impact (Elytra, also the chest slot).

Compatibility with the accepted Shock Ward is checked against its pinned enchantment JSON (SHA-256 `a6330361…a1a7`). Neither ward has an exclusive set, Shock Ward stays on leggings, and Progressive Anvils needs no exceptional pair for them.

## Acquire and apply

1. Craft one Corrosion Ward I book from one Book, two Honeycomb, one Turtle Scute and one Netherite Scrap. The shape is Honeycomb above and below the Book, the Scute on the left and the Scrap on the right. All five items are consumed.
   - Turtle Scutes come from baby turtles growing up (`Turtle.ageBoundaryReached`). Honeycomb comes from shearing a full hive (`BeehiveBlock.dropHoneycomb`). Netherite Scrap comes from Ancient Debris.
   - The theme is wax, which stops copper from corroding.
   - Picking up a Turtle Scute unlocks the recipe.
2. Apply the book to a Netherite Helmet in an Iron Anvil or any higher tier, and pay the native XP quote. Rank I is the original maximum.
3. The following stay ordinarily compatible: Protection, Blast Protection, Respiration, Aqua Affinity, Mending, Unbreaking, Radiation Attenuation and Shock Ward. No Transcendent allowlist entry is used.

The enchantment is in no table, treasure, tradeable, random-loot, mob-equipment or Create Blaze Enchanter tag on any Integrated.211 variant. A CEI rank-I print costs 37 XP.

## What it protects

From the equipped head slot, the ward adds 6 EPF when the damage type is in `atmxcorrosionward:warded_corrosion`. On all four Integrated.211 variants, that tag resolves to exactly these types:

- `goety:acid`
- `immersiveengineering:acid`
- `nuclearcraft:acid`
- `pneumaticcraft:etching_acid`
- `tfmg:acid`

None of these types bypasses enchantments. Each entry is marked `required: false`.

These types are deliberately excluded:

- `twilightforest:acid_rain`, a Twilight Forest progression barrier.
- `ad_astra:acid_rain`, an Ad Astra planet hazard.
- Poison and venom types: Goety, Ars Elemental, Eternal Starlight, Iron's Spellbooks and Everything Copper.

The fixture confirms that both excluded acid rains are refused.

Under the selected Apothic Attributes 2.11.0 default, 6 EPF is worth 15 percentage points within the shared 85% cap. At the enchantment stage, a 4 HP acid hit drops to 3.4 HP. A saturated loadout stays at the cap and still takes positive damage. These figures come from offline arithmetic.

## Build and verify

Run `py -3.13 -B development/experiments/claude-lead211-enchanting-corrosion-ward/build.py`. It takes about 60 seconds.

It uses the same pins and checks as the Shock Ward build:

- The four Integrated.211 lock and ZIP pairs.
- The original 8.6 archives and the vanilla data JAR.
- The seven native providers.
- The packaged `atmx-radiation-attenuation-0.1.0.jar`, pinned at `7136e9e6…89c2`.

Additional checks:

- The namespace and pack folder are unused.
- No server script mentions the ward.
- No other recipe uses both Honeycomb and Turtle Scute.
- No enchantment tag reaches the ward.
- No CEI price or config override applies to the ward.
- The resolved set equals the expected five identities, with no bypass overlap.
- Both excluded rains are registered.
- `javap` confirms the native sources: enchantment-stage order, Turtle Scute, Honeycomb, Apothic formula, anvil authority and data loader.

`NativeCorrosionReadback.java` makes 34 detached assertions with the real 1.21.1 codecs.

Outputs go to `testing/claude-lead211-enchanting/corrosion-ward-build/`. Two runs produced identical bytes:

- `atmx-corrosion-ward-0.1.0.zip`: `179cc5a784cfa5649bf2e7494d9632e475800d95795af1f5d8c865c337feaaa8`
- `verification.json`: `53e9bf39f654054c925bd97d7844e396a4a62745a8c0d56836306a9426726190`

Deploy by copying `pack/` to `config/openloader/packs/atmx_corrosion_ward/` on both sides. See `proposed-plan.json`, whose parent is preview.20 and which depends on `enchantment-source-progression`.

## Unverified

- No Minecraft launch. OpenLoader load order and client registry sync are untested.
- The in-game anvil UX, XP payment and recipe-book unlock are untested.
- No acid hit has been applied to a player. Only the registration of the five types was checked. Their emitters (fluids, projectiles, chemthrower and mobs) were not traced.
- Stacking with armor-stage providers such as MekaSuit or Draconic shields was not checked. That belongs to the `defense` lane.

## Rollback

Stop the server and remove `config/openloader/packs/atmx_corrosion_ward/` on both sides. The pack adds the saved enchantment ID `atmxcorrosionward:corrosion_ward`. Keep a stopped pre-install snapshot of the world and profile, and restore it for a clean removal after use.
