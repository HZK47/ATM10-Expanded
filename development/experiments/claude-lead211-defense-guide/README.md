# Field Manual: Armor Wards and Mace Sockets

Requirements: ENCH-04 (specialized wards), GEAR-01 (mace socket tiers) and GEAR-03 (guidance for defensive equipment). Status: written and statically verified. Unselected and not run.

This component adds one Patchouli entry, `atm10expanded:armor_wards_and_mace_sockets`, to the Operations category of the ATM10 Expanded Field Manual (sortnum 72, after Impact Ward at 70 and the Wyvern Bow entry at 71). The entry has seven `patchouli:text` pages:

1. **One ward per piece.** The slot map: Radiation Attenuation and Corrosion Ward on the helmet, Arcane Ward on the chestplate, Impact Ward on Elytra, Shock Ward on leggings, Frost Ward on boots. It also says that Elytra and chestplate share the chest slot.
2. **Helmet: hazmat pair.** Both helmet enchantments fit together. Radiation Attenuation is described only as an ambient-dose reduction, and the player is sent to its own entry. Corrosion Ward lists its five acid types, notes that acid rain and poison are excluded, and gives the Turtle Scute unlock.
3. **Chest slot.** Arcane Ward (4 points; magic and indirect magic; Totem unlock) and Impact Ward (6 points, with a pointer to its own entry).
4. **Leggings: Shock Ward.** 6 points, the named lightning, mob and industrial sources, the excluded base defenses and Iron's lightning spells, and the Trident unlock.
5. **Boots: Frost Ward.** 6 points against freezing, Ice Bomb and chilling breath, and the Alpha Yeti Fur unlock.
6. **Protection limits.** The shared 85% cap: 6 points give up to 15 percentage points and 4 points up to 10. Part of the hit always remains. Without exclusive sets, Protection, Mending and Unbreaking stay compatible.
7. **Mace sockets.** Allthemodium, Vibranium and Unobtainium maces reach 4, 6 and 8 sockets through the ordinary sigil with an empty template, and the vanilla mace stays at 2. Smithing upgrades keep sockets and gems.

The existing Impact Ward and Radiation Attenuation entries are not edited or repeated. The new entry points to them for their details.

## Inputs (SHA-256)

| Input | SHA-256 |
| --- | --- |
| Integrated.211 client / server | `34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba` / `5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb` |
| Integrated.211-mobility.1 client / server | `1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d` / `563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138` |
| Integrated.211-skyfall.1 client / server | `75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b` / `0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5` |
| Integrated.211-stellar.1 client / server | `d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab` / `c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43` |
| Integrated.214 client / server (base) | `e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b` / `a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd` |
| Packaged `elytra_impact_ward.json` | `ee8ee3a14f22c3e753953a60fe89ed02549ba15478fd732123b23368cf3eec7b` |
| Packaged `radiation_attenuation.json` | `e6fcd86361dee51f3a121d8b37f62a28e4923c71bee5c179f9f0c5d31b9a1b0c` |
| Packaged `categories/operations.json` | `5665fed7c8adba1712fc67d9d09a9f376e0d15fd6af58e367e84f57f5dd7eec3` |
| Packaged `sigil_add_sockets.json` | `55661acb9cdb1936ef4eae79d1e97feae4cdf23e37f15a40f353eed2e52e69ae` |
| Shock Ward enchantment / tag / advancement / plan | `a6330361…a1a7` / `61c5e92f…f57c` / `3ee8a753…63b6` / `dfc1cc32…3f47` |
| Corrosion Ward enchantment / tag / advancement / plan | `3c76c8a9…922c` / `8b9933e9…a107` / `78323024…9667` / `3caf6285…927a` |
| Mace script / plan | `7b7174db…7dd2` / `63cb31e9…e9d5` |

The full source hashes are in `verify.py` and the receipt.

## Verify

    py -3.13 -B development/experiments/claude-lead211-defense-guide/verify.py

The run takes about 40 seconds and **passed 5055 checks**. Receipt: `testing/claude-lead211-defense/guide-verification.json`, `b0cb64983b016c7babad40f187a51a07913ba716b6b42dd843757ceaeddfbf16`.

- **Format.** The entry uses the book's entry keys and the Operations category. Every page is a titled `patchouli:text` page of at most 410 characters (the longest existing page is 476).
- **Collisions on both sides of the four Integrated.211 variants and Integrated.214:**
  - The entry path is free.
  - No other entry uses the same name.
  - Operations sortnum 72 is unused.
  - No other entry already mentions Shock, Corrosion, Arcane or Frost Ward or the ATM mace sockets.
  - The two referenced entries and the category are byte-pinned.
- **Facts read from data, so the text cannot contradict the shipped definitions.** Each ward's item, slot, single rank, absence of an exclusive set, protection value, bypass guard, warded damage-type set and recipe-unlock item come from the packaged enchantments (or, on 211, from the pinned Shock and Corrosion sources). The mace caps are derived from the packaged sigil recipe together with the pinned script. On 214 the verifier also confirms that the shipped Shock, Corrosion and mace bytes equal those pinned sources.
- **Composition.** The verifier composes each 211 plan in memory with Shock Ward, Corrosion Ward, the mace tiers and this guide, and the 214 plan with this guide alone. Every packaged overlay stays byte-identical and no JAR changes. The additions are exactly the 12 expected files on 211 and only the entry on 214.
- **Mutation checks.** Changing the Arcane points to six, the Frost points to five or the mace caps to ten is rejected.

## Select

Use the `field-manual-armor-wards-and-mace-sockets` component in `proposed-plan.json` (parent Preview.20). It depends on `field-manual`, `specialized-radiation-attenuation`, `arcane-ward-commission`, `elytra-impact-ward`, `frost-ward-commission`, `claude-lead211-enchanting-shock-ward`, `claude-lead211-enchanting-corrosion-ward` and `atm-mace-socket-tiers`. All of these are in the Integrated.214 plan. It requires `kubejs` 2101.7.2-build.381. The overlay is `kubejs` and ships on both sides.

## Not verified

- In-game rendering: page fit at the client's GUI scale, the entry's position in Operations, and the icon.
- The described behavior in game. This entry only restates the static facts already recorded by the ward and mace components, and their runtime gaps still apply.
- The 85% cap and 0.025 per point follow the selected Apothic Attributes default recorded by the Shock Ward and Arcane Ward builds. This verifier does not re-read that config.
- The 214 mobility, skyfall and stellar variants were not built yet, so they were not checked.

## Rollback

Remove the component from both sides while they are stopped. The entry has no saved state, and Patchouli simply stops listing it.
