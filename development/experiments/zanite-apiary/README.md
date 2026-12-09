# Zanite Apiary

RES-01. The Aether Altar, Nature Staff, native gear and the two selected Zanite weapon refits consume the original gemstone or weapons crafted from it. Integrated.197 supplies new Zanite from Aether ore and exploration rewards. The existing Create crushing route processes the same ore. The new apiary supplies the literal native gemstone after the original material is available.

Craft two Zanite Blocks from eighteen gemstones. Feed one block to an adult Amethyst Bee to convert that bee. Place the second beside an Advanced Beehive or on its Feeding Slab as the dedicated pollination block. Two established Zanite Bees can breed with the native block as their food. This uses the existing bee limits and no extra chunk load. The exact ordinary Zanite comb goes to a Centrifuge. The Powered Centrifuge accepts piped input and output and uses its native power configuration. Each processed comb has a 40% chance to return one gemstone and keeps the standard 100 mB honey output before native modifiers. Habitat and production use ordinary Productive Bees systems, so observed rates depend on bee and hive upgrades, outlet space and native machine load.

The bee is a configurable Productive Bees species, with the identity atmx_zanite_apiary:zanite. It reuses the native bee entity, renderer, recipe types and component. No new item, block, ore, tags, world generation or other producer is supplied. Its ordinary gemstone can move through existing crafting as before. The stock Amethyst Bee chain is available through Diamond Bee conversion, and the two Aether blocks make a fresh colony start after the expedition rather than before.

Build with the installed Python 3.13:

    python -B development/experiments/zanite-apiary/build.py

The six resources are shared between client and server. Requires the selected Aether 1.5.10, Productive Bees 13.14.0 with embedded ProductiveLib 0.2.0, KubeJS 2101.7.2-build.381 and the existing Field Manual category. Before rollback, remove this species from hives and cages and process its typed combs in a backed-up copy. Then retire the overlay at a stopped update. Stored bees and combs use existing registries but their saved species would have no definition after removal. Existing gemstones and blocks keep their original identity. In-world conversion, colony operation, restart and scaling remain gameplay checks.
