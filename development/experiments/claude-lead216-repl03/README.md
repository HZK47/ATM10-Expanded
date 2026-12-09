# REPL-03 recycling loop closure (quartz laser, Utilitarian ice unpack, gem crusher bonus)

Component `claude-lead216-repl03`. Basis: Integrated.215 server archive (sha256 `0b5a7dc9...ccbc6`). Parent preview.20. Requires `kubejs 2101.7.2-build.381`, `alltheores 3.2.0`. Overlay: one server-side KubeJS script (sha256 `04fd3463...3cb3`).

## Method
`loops.py` loads the 96,074 recipes of the 215 server package through `claude-wave-replication/conservation_audit.py` (providers, upstream KubeJS data, overlay data packs), keeps every active recipe whose consumed inputs are items only, then looks for craft-then-process cycles (two steps, and three steps through one intermediate) in which expected output is at least the inputs consumed and strictly higher for one item, using expected yields (chances multiplied). KubeJS script-side edits are not modeled, so every hit is checked against the selected scripts by hand. Result: 42 two-step and 4 three-step hits. Most are known conserving packing pairs or removed by upstream scripts (Regions Unexplored raw redstone block is removed by `Tweaks/recipes.js`). The three families below are the largest that survive.

## Closed loops (numbers)
1. **Quartz via prismarine (priced item).** `actuallyadditions:laser/prismarine_shard` turns 1 Quartz into 1 Prismarine Shard (30,000 energy). `actuallyadditions:crushing/prismarine_shard` gives 1 Crystal, and `oritech:grinder|pulverizer/prismarine` gives 2 Crystals. `create:crushing/prismarine_crystals` gives 1 + 0.5 x 2 = 2.0 Quartz expected per Crystal. One Quartz therefore returns 2.0 (AA) or 4.0 (Oritech) Quartz per cycle, repeatable. Fix: remove the laser recipe. Shards still come from the monument, Create haunting, Malum and the Replicator route, so no paid production is touched.
2. **Ice ladder x9.** `utilitarian:utility/ice` turns 1 Packed Ice into 9 Ice, and `utilitarian:utility/packed_ice` turns 1 Blue Ice into 9 Packed Ice. Freezing is 1:1 (`aether:*_freezing`, `create:splashing/ice`, `create_dragons_plus:freezing/*`, `refurbished_furniture:freezing/*`). One Packed Ice becomes 9 Ice and then 9 Packed Ice (x9 per cycle; Blue Ice likewise). Fix: remove both Utilitarian recipes. Vanilla 9-to-1 packing and every freezing machine stay.
3. **Gem crusher bonus x1.5.** Five `alltheores:crushing/<gem>/from_gem` Actually Additions recipes (cinnabar, fluorite, peridot, ruby, sapphire) give 1 dust + 50% for a second. Enriching returns 1 gem per dust (`alltheores:processing/*/from_dust`, `mekanism:processing/fluorite/from_dust`). One gem returns 1.5 gems per cycle. Fix: replace the five recipes with the same recipe without the bonus roll. Ore processing recipes are untouched.

`verify.py` re-runs the search with the removals and replacements applied. Before: 42 two-step and 4 three-step hits. After: 22 and 1, with no new hit, and no quartz, ice or gem hit left (it exits non-zero otherwise). The remaining hits are open; see below.

## Open (not closed here, narrowest fix named)
- Sponge: `create_aquatic_ambitions:channeling/wet_sponge_revival` gives 1 + 25% Wet Sponge per Sponge, and smelting is 1:1, so x1.25. Drop the bonus result. Sponge is a Replicator-priced item.
- Blaze: `integrateddynamics:mechanical_squeezer/convenience/minecraft_blaze_powder` gives 5 Powder per Rod, but `oritech:assembler/blazerod` costs 4 Powder (x1.25). Set the count to 4.
- Venus Sandstone: `ad_astra:venus_sandstone` makes 4 from 4 Venus Sand, and Mekanism crushing gives 2 Sand each (x2). Set the craft result to 1.
- MoreRed stone plates: 3 plates make 1 slab, and 1 slab makes 4 plates by stonecutting (x1.33, cheap stone).
- `mekmm` uu_matter item/chemical pair (500 items to 1 chemical unit and back at 250,000x) is a chemical unit mismatch in the scan, not an item loop; unreviewed.
- Redstone/raw redstone block hits are false: the recipe is removed by upstream `Tweaks/recipes.js`.
- The known Malum Clay-to-Prismarine energy route (ENERGY-01) is separate and unchanged.

## Verified vs unverified
Verified statically: package hash, recipe presence, no selected script already references the ids, before/after loop counts. Unverified: runtime load of the script, that `event.custom(...).id(...)` after `remove` keeps the recipe ids for the Actually Additions serializer, and the Rhino parse of the script. No game or server was launched.

## Rollback
Delete `kubejs/server_scripts/atmx_repl03_recycling.js` from the package; the upstream recipes return unchanged.
