# REPL-03 part B: sponge, blaze powder, Venus Sandstone and MoreRed plate loops

Component `claude-lead216-repl03-b`, separate from `claude-lead216-repl03` (no overlap; different script name). Basis: Integrated.215 server archive. One server-side KubeJS script, `atmx_repl03b_recycling.js` (sha256 `b4385786...1f51`), replaces five recipes with the same recipe at a conserving count.

| Loop before | Change | Per cycle after |
| --- | --- | --- |
| Create Aquatic Ambitions channeling gives Wet Sponge 1 + 25%, smelting is 1:1 (x1.25) | drop the 25% result | 1 Sponge -> 1 Wet Sponge -> 1 Sponge |
| Integrated Dynamics mechanical squeezer: 1 Blaze Rod -> 5 Powder; Oritech assembler 4 Powder -> 1 Rod (x1.25) | squeezer count 5 -> 4 | 4 Powder -> 1 Rod -> 4 Powder |
| `ad_astra:venus_sandstone` 4 Sand -> 4 Sandstone; Mekanism crushing 1 -> 2 Sand (x2) | craft result 4 -> 2 | 4 Sand -> 2 Sandstone -> 4 Sand |
| MoreRed: 1 Smooth Stone Slab -> 4 Plates (stonecutting) or 3 Slabs -> 12 Plates; 3 Plates -> 1 Slab (x1.33) | stonecutting 4 -> 3, crafting 12 -> 9 | 1 Slab -> 3 Plates -> 1 Slab |

The upstream selected scripts do not edit these recipe ids (`ad_astra:venus_sandstone` appears only in a tag addition). `verify.py` applies component A and B to the scan of 96,074 recipes: hits go from 42 two-step and 4 three-step (none) to 22 and 1 (A) to 10 and 1 (A+B). The ten two-step and one three-step hits left are the Regions Unexplored raw redstone block (recipe removed upstream by `Tweaks/recipes.js`, outside the scan) and the mekmm uu_matter chemical-unit pair (not an item loop). No new loop appears and no sponge, blaze, Venus or MoreRed hit remains.

Unverified: runtime load of the script, and that custom recipes keep their ids after `remove`. No game was launched. Rollback: delete the script.
