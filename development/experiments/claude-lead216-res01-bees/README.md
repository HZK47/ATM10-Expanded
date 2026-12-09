# Gravitite Apiary (RES-01, lead216)

Detached static and fixture evidence against Integrated.215 (all four profile pairs). Minecraft has not been launched. Not packaged.

## Why gravitite

The Aether quest chapter asks for Gravitite Ore, Enchanted Gravitite and the full gravitite tool and armor set. All gravitite tools, armor and repairs spend `#aether:processed/gravitite`, which holds only `aether:enchanted_gravitite`. Two project recipes spend it as well: the Gravitite Sword refit (Zanite Sword) and the Valkyrie Axe refit, plus the Neptune gloves refit. The census (`scan_gravitite.py`, output `testing/claude-lead216-res01-bees/gravitite-census.json`) found one source of the raw ore in all 782 locked server JARs, the 215 server package and both upstream archives: mining it in Aether sky islands (placed features `gravitite_ore` and `gravitite_ore_buried`), plus dungeon chest loot of finished gear. No Create, Mekanism, Laser Drill, Occultism, crop or bee route exists, and the earlier Ambrosium gap review marked it "one-time gear" without a route. The Altar step (750 ticks) uses Ambrosium fuel, which is already renewable through the Ambrosium Apiary.

## Route

1. Mine two Gravitite Ore and enchant them at the Altar (Ambrosium fuel).
2. Feed one Enchanted Gravitite to an adult Gold Bee (stock: Nether gold nest, `productivebees:gold`) to convert it. Chance 1.0, exact item only.
3. Keep the second block beside an Advanced Beehive or on the Feeding Slab. It is the flower block and the breeding item, so each extra bee costs one more Enchanted Gravitite.
4. The hive gives one typed `productivebees:configurable_honeycomb` (`atmx_gravitite_apiary:gravitite`). A Centrifuge or Powered Centrifuge returns one `aether:gravitite_ore` at 25% plus the native 100 mB honey. The ore is raw: the Altar and its fuel stay in the loop.

Species `atmx_gravitite_apiary:gravitite`. Six shared resources (species, three native recipes, lang key, Field Manual entry), no item, block, tag, Java or world-generation change.

## Pricing and free-loop check (all from exact recipe data, `build.py` asserts it)

- No industrial route exists for gravitite, so the comparison is mining. 25% is below Zanite 40%, Ambrosium 50% and Rogdorium 30%. One comb needs hive time, a centrifuge and power, and the ore still needs an Altar enchant (750 ticks, three Ambrosium Shards).
- Colony cost: 2 ore + 2 Altar enchants (6 shards) to start, 1 enchanted block per extra bee. One conversion repays its block after 4 combs on average, which is the intended earned renewable.
- Producers: the only Aether recipe that outputs `enchanted_gravitite` is `aether:enchanting` (1 ore in, 1 block out). No recipe in any locked JAR outputs `gravitite_ore`. The apiary centrifuge is the only new producer and its input is a typed comb that only the new bee makes.
- Consumers spend and never return: every gravitite tool and armor recipe, the repair recipes, the jukebox recipes, the two refits and the Neptune refit (results checked). The Bumblezone file is a placement tag.
- No energy path: no fuel map, generator, crushing or other recipe names either item. The block packs and unpacks to nothing, because gravitite has no storage block.
- Loot: the ore block drops exactly one ore with no Fortune function, so fortune cannot multiply the starter stock.

## Verified (static and detached)

`py -3.13 -B development/experiments/claude-lead216-res01-bees/build.py` (about a minute). Two consecutive runs gave byte-identical output. It checks the four 215 archive and lock pins, 782 JAR census, the stock Aether and Productive Bees inputs, native conversion and centrifuge bytecode, and runs `GravititeApiaryNativeFixture.java` (native Productive Bees codecs): conversion needs the exact Enchanted Gravitite and a Gold Bee, rejects loose ore and wrong bees, hive output is the typed comb, centrifuge accepts only that comb, output one ore at 0.25 plus 100 mB honey.

Artifact `atmx-gravitite-apiary-0.1.0.zip` SHA-256 `5f9197e933ae15618fa8f3028c9f45b230d0b003ee4b16ba8bd1de235b1e4557`. `verification.json` SHA-256 `a885cacd2cfb0596698895d3388f456ad19b3bfaeee9e038d4e6542c3f8630d2`.

## Unverified

Client display of the species name and manual entry, in-world conversion, pollination, breeding, hive output, centrifuge output, restart persistence and measured throughput. The Field Manual entry uses the existing `atm10expanded:operations` category with no sortnum, like the Ambrosium, Zanite and Rogdorium entries. A sortnum, if wanted, must come from the Field Manual owner. `proposed-plan.json` was not run through `load_plan` (candidate plans are the lead's).

## Rollback

Remove the component from the plan and the six overlay files. Before a stopped-profile rollback, take Gravitite Bees out of hives and cages and process their typed combs in a backed-up copy, as for the Zanite Apiary. Existing ore and enchanted blocks keep their native identity.
