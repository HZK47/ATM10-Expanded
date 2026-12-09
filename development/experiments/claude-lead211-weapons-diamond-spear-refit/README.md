# Iron Spear to Diamond Spear refit

COMBAT-02 (spear material progression) and COMBAT-01. Backported Spears 1.8.1 gives each spear tier only a fresh crafting recipe, plus the native Diamond-to-Netherite smithing upgrade. Spear-compat adds a Diamond-to-Electrum upgrade. Nothing moves an invested Iron Spear forward. This component adds one paid Smithing Table refit from Iron to Diamond. It uses the same template and addition as the integrated `simply-sai-refit` Iron-to-Diamond weapon refit, so the two Iron-to-Diamond weapon refits share one recipe pattern.

## Recipe

At a vanilla Smithing Table, place:

- one Immersive Engineering Steel Mechanical Component (`immersiveengineering:component_steel`) in the template slot,
- the Iron Spear (`minecraft:iron_spear`) in the base slot,
- one Diamond in the addition slot.

Taking the output consumes all three and returns one native `minecraft:diamond_spear`. The recipe ID is `atmx_spear_refit:refit_iron_spear`. It is a native `minecraft:smithing_transform` in the dedicated OpenLoader pack `atmx_spear_refit`, and it loads only when both `spears` and `immersiveengineering` are present.

## Cost and progression

| Route | Cost |
| --- | --- |
| Fresh Diamond Spear (native) | 1 Diamond + 2 sticks |
| This refit | 1 Steel Mechanical Component (4 Steel Plates + 1 Copper Ingot on a grid, or 2 plates + 1 copper with the Engineer's Workbench Components blueprint) + 1 Diamond + the Iron Spear |

The refit always costs more than a fresh craft. The extra cost is a finite step on the Immersive Engineering steel line, and it buys the retention of enchantments (Lunge, Sharpness and so on), wear, name, repair cost and compatible components. The fresh recipes, the Netherite upgrade and the spear-compat Electrum upgrade are unchanged. A refit Diamond Spear can feed either upgrade.

## Native stats (Backported Spears 1.8.1, read from bytecode)

| | Iron Spear | Diamond Spear |
| --- | --- | --- |
| Tier | `Tiers.IRON` | `Tiers.DIAMOND` |
| Jab damage, no bonuses | 3 HP | 4 HP |
| Jabs per second (1 / swing seconds) | 1.053 | 0.952 |
| Durability | 250 | 1561 |
| `registerSpearRaw` floats | 0.95, 0.95, 0.6, 2.5, 8.0, 4.5, 5.1, 11.25, 4.6 | 1.05, 1.075, 0.5, 3.0, 7.5, 4.0, 5.1, 10.0, 4.6 |

The remaining registration floats are the native kinetic, charge and reach parameters. They are item default components, so the refit result uses the Diamond Spear's own values unless the donor stack has an explicit override in its saved data. Both items stay in `minecraft:spears`, which feeds Lunge, `enchantable/melee_weapon` and `enchantable/sharp_weapon`. The Plague jab and charge delivery components are unchanged.

Absolute wear carries over. A badly worn Iron Spear becomes a Diamond Spear with the same damage value out of 1561. That is never better than a fresh Diamond Spear, which costs less.

## Exact inputs

- Integrated.211 pairs in `testing/packaged-candidates/`, verified by SHA-256 (client / server):
  - `0.1.0-dev.integrated.211`: `34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba` / `5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb`
  - `0.1.0-dev.integrated.211-mobility.1`: `1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d` / `563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138`
  - `0.1.0-dev.integrated.211-skyfall.1`: `75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b` / `0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5`
  - `0.1.0-dev.integrated.211-stellar.1`: `d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab` / `c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43`
- Parent `0.1.0-preview.20`, `releases/staging/0.1.0-preview.20/ATM10-Expanded-Server.zip` `d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f`. Its lock already contains the Backported Spears 1.8.1 publisher addition.
- Backported Spears: `downloads/candidates/spear-backport-neoforge-1.8.1-1.21.1.jar` `10dddc3060b15b2e5fdb7a068cb6b16b7e3a054573fc04f41722505af3438002`. This is the build_candidate cache for inherited publishers, and it matches every lock's addition row.
- Upstream `downloads/ServerFiles-8.6.zip` `394e4b385e9e255eb031b2b9777235fea712360f8fe20965f1a85c754963c894`. It contains `ImmersiveEngineering-1.21.1-12.4.2-194.jar` `45942985a4a4aebf265b8e22a0c54a96208637471f36f2532ff5d4911322debc`. OpenLoader 21.1.5 and Patchouli 93 are pinned as baseline JARs in each lock.
- The native recipe, tag and class witnesses are listed in `SPEARS_NATIVE` and `IE_NATIVE` in `build.py`.

Overlay files (SHA-256):

- `config/openloader/packs/atmx_spear_refit/pack.mcmeta`: `9399c4cc03e39d4b02fba2ee0816aa775376df86e375f009ebb40bb26459fcff`
- `config/openloader/packs/atmx_spear_refit/data/atmx_spear_refit/recipe/refit_iron_spear.json`: `8e133515c1c69b494ac32ce1e9fd357ed069225a7175f19c3b25ef20bdf57531`
- `kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/iron_spear_refit.json`: `a2943a1c968d84337bd8d29dfea0f2ada3d352d237755bd34fbc7c14a0734773` (optional, in the existing `atm10expanded:operations` category)

The plan is `proposed-plan.json`:

- `depends_on: ["field-manual"]`
- `requires`: `immersiveengineering` 12.4.2-194 and `openloader` 21.1.5 (ATM10 baseline)
- `requires_inherited_publishers`: `spears` 1.8.1 with its SHA-256. This is the same convention as `plague-kinetic-charge-delivery`, because Spears comes from the preview.20 parent's publisher additions and not from a project component.

## Build and verify

```
py -3.13 -B development/experiments/claude-lead211-weapons-diamond-spear-refit/build.py
```

Writes `testing/claude-lead211-weapons/spear/atmx-iron-spear-refit-0.1.0.zip` (deterministic, SHA-256 `3927b83bc03e3875a7b45e0d82f3f35f328f30980ea0a6264151ac2f5844c344`) and `verify-evidence.json` next to it.

## Verified (static and detached, 2026-12-09)

- All four Integrated.211 pairs and the parent server archive match their pins, and each pair's client and server locks are identical. Every lock has the preview.20 parent, the `field-manual` component, the same Spears addition row and the baseline IE, OpenLoader and Patchouli pins.
- None of the destinations appears in any lock's `overlay_sha256` or `server_overlay_sha256`, or in any archive. The recipe ID and namespace are unused.
- Only three existing overlays name the Iron or Diamond Spear, and each is pinned by hash: the spear-compat Diamond-to-Electrum upgrade and two Plague Field Manual entries. None of them changes the Iron or Diamond Spear recipe. No overlay or upstream KubeJS script changes the Steel Mechanical Component or either spear.
- The native costs are confirmed: Iron Spear 1 ingot, Diamond Spear 1 diamond, Steel Mechanical Component 4 plates + copper (blueprint 2 plates + copper). The Netherite smithing upgrade and the spear tag are confirmed too. `javap` confirms each spear's tier and registration constants.
- The template, addition and type are identical to the integrated `atmx_sai_refit:refit_iron_sai`, whose recipe shape the native codec decoded in that component's fixture.
- Mutation check: changing the template to a stick makes the build fail.

## Unverified

- Native codec decoding of this exact file and the in-game recipe load. No launch was allowed and no Java fixture was written.
- Live Smithing Table UI and JEI. Real carryover of enchantments, Apotheosis data and Plague-related components.
- Live jab, charge, reach and Lunge behavior on the refit Diamond Spear. Balance against swords and the Sai at the same tier.

## Rollback

Remove the three overlays. New refits stop. Spears already refit remain ordinary native Diamond Spears. The component has no save data, Java or config changes.
