# GRID-03 Advanced supercapacitor: Powah Nitro cell unit

Requirement: section 7.3 (GRID-03), Advanced supercapacitor seed 1 TFE at 10 GFE/t, role "short surges, fast charge and discharge". Tests: T-GRID-01, T-GRID-03 (static only here). Follows `claude-lead211-grid-domestic-cell`.

## Finding

The 7.3 seed describes a reference unit or bank, not necessarily one block. No single block can hold 10 GFE/t in standard Forge Energy, because one transaction is a signed-int FE call (2,147,483,647 FE). The class is therefore a bank of at least five independent endpoints. Surveyed storage blocks:

| Block family | Why it cannot be the class |
| --- | --- |
| Flux Storage (Basic, Herculean, Gargantuan) | Capacity and rate are long config values, but the Flux Transfer Limits and Storage Controls companions keep storage inside the integer FE envelope. |
| Ender IO capacitor banks (Basic, Advanced, Vibrant) | `capacity` config is an `IntValue` (max 2.1 GFE). The Ender IO capacitor bank cannot reach TFE. |
| Mekanism Induction Matrix | Ultimate cell 4e12 J (1.6 TFE) is right, but the Ultimate provider is 131,072,000 J (52.4 MFE/t). Raising `tiers.toml` `ultimateOutput` to reach 10 GFE/t would invalidate the pinned Stellar Matrix bank layouts, the Matrix observer and the sink review, which all read that value. The 190-provider layout stays the Matrix answer. |
| Oritech large storage, IE capacitors, AE2 cells, Draconic | Capacity far below TFE, or a long-term core with its own reserve companions. |
| Powah Addon Radiant, Astral, Galaxy | They hold the Industrial and Reserve classes. Galaxy is the 1 TFE Reserve battery at 100 MFE/t and must stay. |
| Powah Nitro cell (native) | Top native cell. Long capacity and rate (`LongRange` 1 to 9e18), the current Nitro value is 2 GFE at 2 MFE/t, and no class owns it. Selected. |

## Change

Full replacement of `config/powah.json5` (the 214 overlay owner is `powah-domestic-cell-rate`). Two values change in `energy_cells`:

| Tier | Capacity before | Capacity after | Rate before | Rate after |
| --- | ---: | ---: | ---: | ---: |
| nitro | 2 GFE | 100 GFE | 2 MFE/t | 1 GFE/t |

Ten Nitro cells give exactly 1 TFE at 10 GFE/t aggregate. Each cell empties in 100 ticks (5 s) at full draw, matching the section 7.3 endurance. The per-cell rate is 1,000,000,000, inside the signed-int FE call. Both native ladders stay strictly increasing (capacity and rate, starter to nitro). Domestic (hardened 10 MFE, 50 kFE/t), the Addon Industrial and Reserve cells, hoppers, rods and transmitters are unchanged. The `powah-cell-transfer-budgets` companion reads the tier's native rate, so each cell's input and output allowance follows. Nothing generates energy. A Nitro cell is also the item of the existing Finite Source Reservoir quest (unchanged id).

Overlay: `testing/claude-lead216-grid-capacitor/overlay/config/powah.json5` sha256 `40e61648f1f98445c9729daa182b3e05f32e46cb9b64091e210ae3cb898b8107`. Base: the Integrated.214 overlay `7d34ba7c...c77a9`. Upstream pin `86ce790b...195dd3`. Regenerate with `build_overlay.py`.

## Collision and replacement

Every 214 variant already carries `config/powah.json5` (owner `powah-domestic-cell-rate`, plan `development/packaging/candidates/powah-domestic-cell-rate.json`, source `testing/claude-lead211-grid/overlay/config/powah.json5`). A second component writing that destination would collide. Use `proposed-plan.json`, which replaces the owner's overlay under the same component key, or edit the owner plan: set `sha256` to `40e61648...b8107` and `source` to the lead216 overlay. Exact diff against the owner overlay, `energy_cells` block only:

~~~text
capacities:     "nitro": 2000000000  ->  "nitro": 100000000000
transfer_rates: "nitro": 2000000     ->  "nitro": 1000000000
~~~

## Verify

~~~powershell
py -3.13 -B development/experiments/claude-lead216-grid-capacitor/build_overlay.py
py -3.13 -B development/experiments/claude-lead216-grid-capacitor/verify.py
~~~

`verify.py` pins all four 214 archive pairs, the upstream and 214 base files, Powah 6.2.10, exactly two changed lines against 214 and four against upstream, ladder monotonicity, the 10-cell bank arithmetic, unchanged sibling sections and Addon ladder, and the plan.

## Unverified

- In-game: Powah reads a 100 GFE Nitro capacity and 1 GFE/t rate at start, displays and saves it, and the cell companion allowance follows (T-GRID-03 live).
- Whether a Nitro cell's other native paths (item chargers, Powah cables, Flux plug adjacency, Mekanism conversion) behave at 1 GFE/t. Cable limits are unchanged and are far lower, so a bank needs direct adjacency or independent lines.
- Balance: Nitro is a mid-late ATM Star-path item. Review its recipe cost against the new 50x capacity before exposing it. Not checked here.
- Existing worlds: placed Nitro cells pick up the config on load, stored energy is preserved.
- Mekanism, Flux and Ender IO routes above are static findings from bytecode and config, not tests.

## Rollback

Restore the 214 overlay (sha `7d34ba7c...c77a9`) or remove the component. No saved data.
