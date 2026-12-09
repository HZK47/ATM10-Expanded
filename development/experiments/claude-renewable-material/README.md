# Rogdorium Apiary

RES-01. Rogdorium (`undergarden:rogdorium`, tag `c:ingots/rogdorium`) is the only item the Undergarden Infuser accepts in its Rogdorium fuel slot. It is also an ingredient of the Infuser itself and of the Spear. In the selected package its only sources are one scattered ore in Dreadrock and a natural nugget drop in the Rogdorium Grove, both available through exploration. This optional overlay adds a Productive Bees species that returns the same native item after a paid setup. Minecraft has not been launched.

## Why this material

The Integrated.199 provider set was scanned for every material with an ore or raw-material tag, then checked for a bee, miner, crop, quarry or machine route. Most candidates were already covered:

| Candidate | Existing route found |
| --- | --- |
| Deepsilver, Malarite, Starlit Diamond, Starcore, Amaramber | Stock Productive Bees species and centrifuge recipes under `eternal_starlight` (Deepsilver returns Raw Deepsilver at 80%) |
| Cloggrum, Froststeel, Regalium | Stock Productive Bees species. The Occultism Eldritch miner also lists raw Cloggrum and Froststeel |
| Ad Astra Planets metals | The mod ships its own Productive Bees recipes (46 typed comb recipes) |
| Iesnium | Occultism `miner/master/iesnium_ore.json` and Eldritch `raw_iesnium` |
| Thorium | NuclearCraft Thorium carries `c:ores/thorium`, which Occultism's weighted miner recipe reads |
| Zanite, Hafnium | Assigned elsewhere |
| **Rogdorium** | **None** |

For Rogdorium the census found no mention in any provider JAR other than The Undergarden, none in the four selected archives' scripts, datapacks or config, and none in the two original archives apart from translated display names. The one real exception is the Neo Vitae material list, covered below. Mystical Agriculture has no Rogdorium crop. The Occultism miner tag recipes have no `c:ores/rogdorium` entry. The quarry route is gated behind Allthemodium and Unobtainium tools in `AdditionalEnchantedMiner/Recipes.js`. The FTB Undergarden chapter asks for the item and the Rogdorium Grove.

## Route

1. Acquire 18 Rogdorium through ore or Ancient Root nuggets. Make two blocks from nine Rogdorium each. Craft with the stock 3x3 recipe.
2. Convert an adult Cloggrum Bee (stock: Iron Bee plus a Cloggrum Block) by feeding it one Rogdorium Block. The conversion has chance 1.0 and takes the exact block only. Loose Rogdorium, nuggets and other bees do not match.
3. Keep the second block beside an Advanced Beehive or on its Feeding Slab. It is the species' flower and breeding item.
4. Send the typed comb to a Powered Centrifuge. Each comb has a 30% chance to return one `undergarden:rogdorium`, plus the native 100 mB honey. Nothing else is returned.

Setup and running costs: 18 Rogdorium for the two blocks, the Cloggrum parent chain, hive space and upgrades, and centrifuge power. Output scales with colonies. One conversion repays its nine Rogdorium after 30 combs on average (60 for both blocks). The 30% chance is my balance call. It sits below every stock Undergarden metal comb (Cloggrum 80%, Froststeel 60%, Regalium 40%), and the build asserts that. Unlike the stock combs it returns no wax.

## Free-cycle check

The build proves the following from the exact archives and JARs.

- **Producers.** Rogdorium-family items (`rogdor`) appear in no provider other than The Undergarden. Its recipes are the ore smelt and blast (1 to 1), block to nine, nine to block, nugget to ingot and ingot to nugget. In nugget units (nugget 1, ingot 9, block 81) every conversion is exactly conserved. Natural loot is the ore (ingot grade) and the Rogdoric Ancient Root (nuggets). No recipe makes that root.
- **Consumers.** The Infuser and Spear recipes and the three Infuser slot recipes spend Rogdorium. None returns it. The Infuser class still references the Rogdorium fuel tag and state, and the tag holds exactly `undergarden:rogdorium`.
- **Neo Vitae.** Its material list treats Rogdorium as an ore to process: `generative` false, no generation items, 3 dust per ore. Its bytecode turns an ingot into exactly one dust and applies the ore bonus only to ore. The overlay supplies ingots, never ore, so it does not feed that bonus. The list is allowed by exact content, not ignored.
- **The new loop.** The only new producer is the centrifuge recipe. Its inputs are a typed comb that only the new bee makes and a block that the conversion spends. Nothing converts Rogdorium, honey or a comb back into a block at a gain. Other mods' comb recipes are bound to their own species (Ad Astra Planets, Metalworks).
- **Grades.** The result is the native ingot-grade item. Nuggets, blocks, ore and tags are untouched, and no tags are added.

## Rebuild

From `C:\ATM10-Expanded`:

    python -B development/experiments/claude-renewable-material/build.py

It checks the four Integrated.199 pairs against their receipts, the shared lock and the pinned JARs (The Undergarden 0.9.6, Productive Bees 13.14.0 with its embedded library, KubeJS 2101.7.2-build.381, Patchouli 93 and Neo Vitae 1.1.53). It runs the producer census across 801 provider JARs, then a detached fixture that loads the species and the three recipes through the native Productive Bees codecs. It writes `testing/rogdorium-apiary-build/atmx-rogdorium-apiary-0.1.0.zip` and `verification.json`. Reruns are byte-identical, and the build refuses to overwrite differing frozen output.

The ZIP holds six shared client and server resources, with the species `atmx_rogdorium_apiary:rogdorium`. It adds no item, block, ore, tag, world generation or Java. The Field Manual entry uses the existing `operations` category.

## Save data and rollback

Stored bees and combs reference the new species. Before removal, remove the species from hives and cages and process its combs in a backed-up copy, then retire the overlay at a stopped update. Existing Rogdorium, blocks and nuggets keep their native identity. Nothing else depends on the overlay.

## Not yet verified

- Minecraft was not launched. In-world conversion, hive habitat, breeding cost, centrifuge output rate and restart persistence are untested.
- The detached fixture stands in for registry objects, so it proves recipe shape and exact items, not live bee behavior.
- How much Rogdorium one Infuser operation consumes is not measured, so the 30% balance has no usage data behind it.
- The scan used tags, bee and miner recipes. A material with only a bespoke non-recipe route would not appear.
