# GRID-03 Nitro supercapacitor cell cost

Requirement: section 7.3 (GRID-03), follow-up to `claude-lead216-grid-capacitor` (Nitro cell now 100 GFE at 1 GFE/t). Tests: T-GRID-03 (static only here).

## Finding

In Integrated.215 the Nitro Energy Cell (native `powah:crafting/energy_cell_nitro`) costs 4 Nitro crystals, 2 Nitro capacitors (4 crystals each plus a large capacitor), 2 Spirited cells and a casing. That is 12 Nitro crystals, about 0.75 nether star (one batch of 16 crystals needs 1 nether star, 2 redstone blocks, 1 Blazing block, 20 MFE), with no netherite. For 100 GFE that is far too cheap: the Addon Radiant cell holds 10 GFE and needs 8 netherite blocks, and Astral holds 100 GFE for 88. It also inverts the ladder, because the native Radiant recipe consumes a Nitro cell, so a 10 GFE cell would be built from a 100 GFE one. The recipe change is needed.

## Change

`kubejs/server_scripts/atm10expanded/powah_nitro_cell_cost.js` replaces two recipes by id. No config file, no `config/powah.json5` overlap.

| Recipe | Before | After |
| --- | --- | --- |
| `powahaddon:energy_cell_radiant` | Nitro cell + 8 Radiant crystals + casing | Spirited cell + 8 Radiant crystals + casing |
| `powah:crafting/energy_cell_nitro` | 4 Nitro crystals, 2 Nitro capacitors, 2 Spirited cells | 4 Astral crystals, 2 Nitro capacitors, 2 Radiant cells |

Cost in netherite blocks, counted from the pinned recipes (Radiant crystal 1, Astral crystal 1 plus a Radiant crystal block of 9 = 10): Radiant cell 8, new Nitro cell 56, Astral cell 88. Added energizing is 52 Radiant crystals at 500 MFE and 4 Astral crystals at 2.5 GFE, about 36 GFE. The Nitro cell also takes 4 nether stars, 4 dragon breath and 4 Astral cores. Order stays Spirited (400 MFE) < Radiant (10 GFE) < Nitro (100 GFE, 1 GFE/t) <= Astral (100 GFE, 50 MFE/t) in both crafting chain and capacity, with no recipe cycle. A 1 TFE Nitro bank (10 cells) costs 560 netherite blocks, below a Galaxy cell. Cost per GFE falls with tier.

Parity alternative if Nitro should not undercut Astral per GFE: replace the 2 Radiant cells with Astral cells (216 netherite blocks, above Astral). Cheaper alternative: 4 Radiant crystals instead of Astral (about 24 blocks), which undercuts Astral about four times. The chosen recipe is the middle option.

## Open design risks

- The ATM Star chapter quest "Nitro Energy Cell" (task is the item only) becomes late-game. Its chapter position was not reviewed or edited (quest files are another owner's).
- Powah Addon tiers are already extreme; this follows them and adds no new item.
- Nitro-tier installer recipes are already held by `powah_addon_policy.js`.

## Verify

~~~powershell
py -3.13 -B development/experiments/claude-lead216-nitro-cost/verify.py
~~~

Pins the four Integrated.215 pairs, the Powah 6.2.10 and Addon 1.0.4 jars, the script, the recipe arithmetic, destination freedom, no other overlay touching either recipe, and the plan.

## Unverified

- KubeJS load, that the two ids replace the native recipes, and the crafting grid/JEI display in game.
- Both sides are packaged like the sibling scripts, so the client sees the same recipes by sync.
- Balance of the 56-block cost in play.

## Rollback

Remove the component. Native recipes return. No saved data.
