# Iron Furnaces gem and star fuel hold

ENERGY-01 and RES-01. Same pattern as `claude-lead211-resources-amethyst-fuel-hold` and `iron-furnaces-prismarine-fuel-hold`. One KubeJS server script removes four exact recipes: `ironfurnaces:generator_blasting/{diamond,emerald,netherite_ingot,nether_star}` (500,000, 125,000, 750,000 and 1,000,000 FE; double with the Fuel augment). Iron Furnaces 4.3.2 has 12 Blasting Generator recipes and no block variants. Static verification only. Baseline Integrated.211, parent Preview.20.

## Why (priced audit, `lead211-resources.md`)
Mystical Agriculture 8.0.29 turns farmed essence into these items with no recurring input: Diamond and Emerald are 9 essence in a 3x3 craft, Netherite Ingot 8 essence (`EEE/E E/EEE`), and Mystical Agradditions makes a Nether Star from 3 shards of 9 Nether Star Essence. The crop code (`MysticalCropBlock.getDrops`, bytecode) returns, at full age, one essence, a second essence with the soil's secondary chance, the base seed itself, and a 10% Fertilized Essence (`fertilizedEssenceChance = 0.1`). Seeds are therefore replanted free. No 211 file disables these crops; `mysticalcustomization/configure-crops.json` touches Enderium only.

Modest farm bound (lower bound, no Growth Accelerators, no soil bonus): 16 crops return at least 16 essence per growth cycle, which is 1.78 diamonds per cycle at 9 essence each. Using vanilla random-tick growth of roughly one hour per cycle (an estimate from vanilla crop rules, not read from this pack), that is about 1.8 diamonds per hour, 0.9 MFE per hour at 1x and 1.8 MFE per hour with the Fuel augment, from zero recurring input. Growth Accelerators (cooldown 10 s from `growthAcceleratorCooldown`) and soil secondary chance raise it, and Emerald, Netherite and Nether Star scale the same way (125k, 750k and 1M FE per item for 9, 8 and 27 essence). The loop is positive for every nonzero crop rate, so the exact rates only set its size.

## Change
Script `kubejs/server_scripts/atm10expanded/iron_furnaces_gem_fuel_hold.js`, four exact-ID `event.remove` calls. `depends_on` `iron-furnaces-generator-conservation`, as the other holds. A lot already debited keeps its saved remaining burn and existing bounded credit; a new item stops being fuel after reload. Crafting, trade, other uses and the other generator fuels are untouched.

## Collision with the Amethyst hold
None. The Amethyst hold ships `iron_furnaces_amethyst_fuel_hold.js` and this ships `iron_furnaces_gem_fuel_hold.js`. Both are distinct new files in the same directory, with distinct component keys. No shared file needs merging. They can be merged into one script and component later if the lead prefers, with the union of the five removed IDs.

## Verification (static)
`py -3.13 -B development/experiments/claude-lead216-resources-gem-fuel-hold/verify.py` checks: pins for the 211 client/server ZIPs, Iron Furnaces, Mystical Agriculture and Mystical Agradditions jars; each upstream recipe's exact FE and ingredient; 12 generator recipes and no block variants; the essence recipes above; script bytes; plan parent, `requires`, `depends_on`, no `side`; neither 211 ZIP ships the script, overrides these recipes or has a script mentioning them; 211 selects the conservation and Prismarine components; no plan collision. Result: 0 failures.

## Unverified
Actual essence per harvest and growth time in this pack (read from bytecode only, not run); that KubeJS removal applies after the data reload; other mods that burn these four items for energy (the earlier audit found none for Amethyst, and only the Iron Furnaces route was priced here); player-facing effect on existing generator builds (they lose these fuels after reload). This is a design hold, not a repricing; a lower `energy` data recipe could replace it.

## Rollback
Omit the component and reload or restart the stopped server. Saved fuel counters stay compatible.
