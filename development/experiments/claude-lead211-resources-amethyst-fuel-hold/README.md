# Iron Furnaces Amethyst fuel hold

ENERGY-01 and RES-01. Same pattern as `iron-furnaces-prismarine-fuel-hold`: one shared KubeJS server script removes the exact recipe `ironfurnaces:generator_blasting/amethyst` (40,000 FE per Amethyst Shard in Iron Furnaces 4.3.2) from the loaded recipe set. Static verification only. No Minecraft launch. Baseline Integrated.211, parent Preview.20.

## Basis (exact installed evidence)
- Iron Furnaces 4.3.2 supplies 12 Blasting Generator recipes. Amethyst Shard is 40,000 FE, double the Quartz original and equal to Prismarine's original 40,000. Quartz is already 4,500 and Prismarine is already held, so Amethyst is the one remaining free-to-grow, high-FE item left on that list.
- Ars Nouveau 5.13.5 `budding_conversion/budding_amethyst.json` converts `minecraft:amethyst_block` into `minecraft:budding_amethyst`, and its Amethyst Golem (`ConvertBuddingGoal`, per the mod's own text) converts blocks, harvests clusters, speeds budding growth and stores shards without a player. Four shards make a block, a Budding block regrows clusters indefinitely, and a harvested cluster returns shards. The shard supply therefore compounds from a one-time stock with no recurring input, and each shard converts to 40,000 FE (80,000 with the Fuel augment) in the generator. The XyCraft Extractor adds a separate zero-input path of one shard per 1,200 ticks per the existing recovery audit.
- The project already priced Quartz and Prismarine for the same reason (`replication-policy/gravel-quartz-recovery`). The Tinted Glass README records the 40,000-FE Amethyst fuel recipe and says its broader energy return was left unreviewed. This closes that open edge for the fuel use only.

## Change
New script `kubejs/server_scripts/atm10expanded/iron_furnaces_amethyst_fuel_hold.js`, exact-ID `event.remove`. `depends_on` `iron-furnaces-generator-conservation`, as the Prismarine hold does, so a lot already debited keeps its saved remaining burn and existing bounded credit, and a new shard stops being fuel after reload. Nothing else changes: Amethyst crafting, Source recovery, Tinted Glass, Bumblezone XP, the 11 other generator fuels, tags, loot and Replication policy are untouched.

## Verification (static)
`py -3.13 -B development/experiments/claude-lead211-resources-amethyst-fuel-hold/verify.py` checks: pins for the 211 client/server ZIPs, Iron Furnaces and Ars Nouveau jars; the upstream recipe is exactly 40,000 FE for the shard; 12 generator recipes exist upstream; the budding conversion and golem goal exist; script bytes; plan parent, `requires`, `depends_on` and no `side`; neither 211 ZIP ships the script, overrides the recipe, or has a script mentioning it; 211 selects `iron-furnaces-generator-conservation` and the Prismarine hold; no plan collision. Result: 0 failures.

## Unverified
Whether golem throughput or Extractor rates make this loop practically large (no measurement); that KubeJS removal applies after the hold's data reload; other mods that burn Amethyst Shard for energy (only the Iron Furnaces route was audited here). This is a design hold, not a repricing. If the owner wants a small fuel value instead, replace the script with a data recipe at a lower `energy`, as Quartz does.

## Rollback
Omit the component and reload or restart the stopped server. Saved fuel counters stay compatible.
