# Industrial Foregoing Mycelial Nether Star generator hold

ENERGY-01 / RES-01, companion to `claude-lead216-resources-gem-fuel-hold`. Static only; no launch. Baseline Integrated.214 (Server SHA-256 a6d52cff...fcfd), parent Preview.20.

## Audit result
Mods scanned (baseline-8.6 jars, same set as the 214 server): Generator Galore, Powah, Mekanism and Generators, Oritech, IE, MI, EnderIO, Flux Networks, ExtremeReactors2, Actually Additions, RFTools Power, Create Additions, Just Dire Things, EvilCraft and others (Thermal is not in the pack). Method: all `data/**/recipe` JSON using the four items or their `c:` tags with burn/fuel/energy/power keys; all `data_maps/**/furnace_fuels.json` (none lists diamond, emerald, netherite or nether star; Mekanism's lists bio fuel and charcoal only); generator-like class bytecode for NETHER_STAR, DIAMOND, EMERALD, NETHERITE_INGOT; the 214 server ZIP KubeJS/data for burn or fuel entries.
- Generator Galore: SOLID fuel generators use vanilla burn time; no gem fuel. Diamond/netherite appear only as tier or upgrade crafting.
- Powah, Mekanism, Oritech, IE, MI, EnderIO, Flux: hits are machine inputs or crafting, not power sources.
- **Industrial Foregoing Mycelial Nether Star Generator** (`industrialforegoing:mycelial_netherstar`): consumes 1 Nether Star per run. `NetherStarGeneratorType.calculate()` returns Pair(2400, 4000), read as 2400 ticks at 4000 FE/tick = 9,600,000 FE per star, about 9.6x the Iron Furnaces 1,000,000. Qualifies (>= 100k). Not data-driven (hardcoded Item check), so recipe removal is the data hold.
- Iron Furnaces Blasting Generator: already held by the gem fuel hold.

## Change
KubeJS server script `kubejs/server_scripts/atm10expanded/industrial_foregoing_netherstar_generator_hold.js` removes crafting recipe `industrialforegoing:mycelial_netherstar`. Component key `industrial-foregoing-netherstar-generator-hold`, requires `industrialforegoing` 1.21-3.6.39 and `kubejs` 2101.7.2-build.381, no side, no depends_on. Script SHA-256 `40cf290730cec24c24a8b4c4a66fdbe38a8ea4fec9018b23d2218057dbc31a2d`. No collision: 214 ships no script or data mentioning it and no plan references the file.

## Verification
`py -3.13 -B development/experiments/claude-lead216-gem-burners/verify.py`: pins 214 server ZIP and IF jar; recipe shape; 2400 and 4000 constants in bytecode; exact script bytes; plan; no collisions. 0 failures.

## Unverified
Pair order (time, power) is inferred from the default Pair(0, 80) and method name, not run. Any IF config or multiplier scaling the output. Existing placed Nether Star generators keep working (the hold only stops new ones); the Mycelial Reactor reads placed owner-linked generators, from bytecode only. Whether an item-level hold (hardcoded predicate) is wanted instead, which would need a mixin. Other paths to obtain the generator block (loot, quests, trades) were not enumerated beyond the crafting recipe. Other mycelial types do not use the four items (only NETHER_STAR hit).

## Rollback
Omit the component and reload.
