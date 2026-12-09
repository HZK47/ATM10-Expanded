# Mechanical endgame roles (IND-01)

Lane `machinery`, Claude wave 205. This is a data-pack-only component on the exact Integrated.205 mobility server (`0.1.0-dev.integrated.205-mobility.1`, lock `35897888…bdf3`). It gives three mechanical machine families durable roles past the early game. It uses native recipe types and tags only, adds no Java, and leaves every original recipe in place.

## What it adds

OpenLoader pack `config/openloader/packs/atmx_machinery_roles`:

| ID | Machine | Input → output | Cost |
| --- | --- | --- | --- |
| `atm10expanded:machinery_roles/energising_spirited_crystal` | Create: New Age Energiser | `#c:gems/emerald` → `powah:crystal_spirited` | 1,000,000 FE per crystal, the same as Powah's `powah:energizing/spirited_crystal` |
| `atm10expanded:machinery_roles/energising_blazing_crystal` | Create: New Age Energiser | `#c:rods/blaze` → `powah:crystal_blazing` | 120,000 FE per crystal, the same as Powah's `powah:energizing/blazing_crystal_2` |
| `atm10expanded:machinery_roles/crushing_raw_allthemodium` | Create Crushing Wheels | `#c:raw_materials/allthemodium` → 1 dust + 50% second dust | 600-tick processing time, rotation only |
| `atm10expanded:machinery_roles/crushing_raw_vibranium` | Create Crushing Wheels | `#c:raw_materials/vibranium` → 1 dust + 50% second dust | same |
| `atm10expanded:machinery_roles/crushing_raw_unobtainium` | Create Crushing Wheels | `#c:raw_materials/unobtainium` → 1 dust + 50% second dust | same |
| tag `c:plates/plastic` += `tfmg:plastic_sheet` (optional entry) | TFMG petrochemistry | TFMG sheets feed 51 Oritech, Immersive Engineering and NuclearCraft recipes | — |
| tag `pneumaticcraft:plastic_sheets` += `tfmg:plastic_sheet` (optional entry) | TFMG petrochemistry | TFMG sheets feed 41 PneumaticCraft recipes | — |

Why each role:

- **New Age Energiser.** Before this pack, nothing outside New Age used its energising products. Charging Powah's Spirited and Blazing crystals on belts gives it a mid-to-endgame job feeding Powah's Nitro tier. The energy price equals Powah's, so the route adds no cheaper energy and no free conversion. The advantage is belt-parallel, whole-stack processing. The Powah Energizing Orb remains the native route.
- **Crushing Wheels.** No Create recipe touched the Allthemodium, Vibranium or Unobtainium metals. A mean of 1.5 dust per raw sits between smelting (1.0) and Mekanism enriching (4/3 per raw) on one side and Occultism crushing (2.0) on the other. Mekanism's 3×–5× chains stay dominant, so the route adds a mechanical role without becoming the best route. It deliberately returns no Create Experience Nugget, so XP-01 accounting is unchanged.
- **TFMG plastic.** TFMG's plastic sheet was only in `c:ingots/plastic`, which no recipe consumes. TFMG's refinery, vat and casting line therefore produced plastic that no other mod could use. Oritech's equivalent sheet is already in these two tags, and this follows that precedent.

## Decisions and constraints found in the exact providers

- **No diamond energising.** New Age resolves Energiser recipes by first match (`EnergiserBehaviour.getRecipe` iterates `getAllRecipesFor`). Its own `overcharged_diamond` already consumes `#c:gems/diamond`, so a diamond → Niotic recipe would be ambiguous.
- **Every Energiser result is count 1.** `EnergiserBehaviour.lambda$itemHeld$0` multiplies the result count by the held stack size into a single `ItemStack`. A count-9 batch on a 64-stack would make a 576-item stack, which a 1.21.1 `ItemStack` codec cannot save (maximum 99). Count 1 keeps the output at most 64.
- **Energiser numbers.** The required energy is `stack count × energy_needed` (as a long). Each tick the Energiser charges `min(4^tier × energiserSpeedMultiplier × floor(|RPM| × 0.1), remaining)` from its own storage (capacity `10^tier × 1000`). Any overshoot is returned to the storage after completion. The remaining-energy subtraction passes through `float`. Per-item energy stays at or below 2^24, so each step is exact. The tier index of the three Energiser blocks (basic, advanced, reinforced) was not decoded and is unverified.
- **`c:plastics` is excluded.** Almost Unified 1.4.2 unifies `c:plastics` with Industrial Foregoing as priority, and only Oritech's and PneumaticCraft's sheets are on its ignore list. Adding TFMG there would rewrite TFMG's own cast output to Industrial Foregoing plastic and break TFMG's direct-ID recipes. Neither `c:plates/plastic` (plastic is not an AU material) nor `pneumaticcraft:plastic_sheets` is unified. Industrial Foregoing machines therefore still need their own plastic.
- **No plastic multiplication.** The only consumer of these tags that returns plastic is `oritech:plastic_blockblock`: 9 sheets make 1 block, which gives 9 Oritech sheets back. That is 1:1. TFMG's plastic block was already in `c:storage_blocks/plastic` before this change.

## Verification

Implementation evidence only. Nothing was launched.

```powershell
py -3.13 -B development/experiments/claude-wave-machinery/tools/recipe_index.py
py -3.13 -B development/experiments/claude-wave-machinery/mechanical-endgame-roles/verify.py
```

The indexer checks the 205-mobility server ZIP against its receipt hash. It reads all 797 locally available pinned server JARs (three non-mechanical additions, `immersive_armors`, `oc2` and `markdown_manual`, are not cached), the package overlays, ATM10 KubeJS data, and the NeoForge 21.1.266 and vanilla 1.21.1 data JARs. It writes `testing/claude-wave-machinery/recipe-index.json`, which holds 93,476 recipe IDs.

On 2026-12-09 `verify.py` reported 53/53 checks passing. The checks cover: every referenced item, tag and recipe type exists; no recipe ID collides with a JAR, overlay or KubeJS `.id()`; Energiser inputs are unique; results are count 1; FE is at least Powah's; crushing inputs are unique; yields are bounded against the exact Mekanism and Occultism JSON; AU does not unify the two tags; and plastic consumers conserve sheets. Evidence is in `testing/claude-wave-machinery/mechanical-endgame-roles-audit.json`.

**Unverified (needs a runtime):** OpenLoader actually loads the pack, the recipes register and appear in JEI, Energiser throughput by tier and RPM, Crushing Wheel stress and timing, and live use of TFMG plastic in Oritech, IE and PneumaticCraft machines.

## Rollback

Omit `config/openloader/packs/atmx_machinery_roles`. The pack has no saved data. Crystals, dusts and plastics already produced remain ordinary items.
