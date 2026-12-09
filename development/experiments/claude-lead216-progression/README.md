# Kanthal Arc Route (component `kanthal-arc-route`)

PROG-01, RES-02, PHIL-08 and PHIL-09. This is an optional second production route for Kanthal. It follows the pattern of the accepted Titanium Arc Route, which shipped in Integrated.214.

## Gap selection (Integrated.214)

The recipe-graph layers were rebuilt against the Integrated.214 server ZIP (`a6d52cff…fcfd`, matching `reference/audits/integrated-development-candidate-214.json`). The rebuild adds Immersive Engineering and NuclearCraft recipes with tag outputs, which the shared audit drops. NuclearCraft recipes fed by fluids are excluded, because fluids are not modeled.

| Candidate | Result |
| --- | --- |
| Stainless steel | Rejected. `nuclearcraft:alloy_smelter/stainless_steel` (steel and chromium) already makes it outside Modern Industrialization. The Integrated.211 audit missed this because the output is a tag. `verify.py` re-asserts it. |
| Titanium | Re-checked with the NuclearCraft supplement. Without the MI chain, the NuclearCraft target chamber and the packaged arc route, titanium is still unreachable. The accepted gap holds. |
| Kanthal | Exactly one chain: MI mixer (stainless steel, chromium and aluminum dust), then the Electric Blast Furnace at 32 EU/t, then a Vacuum Freezer or Heat Exchanger. Kanthal coils unlock the 128 EU/t Blast Furnace tier, which gates the MI titanium, tungsten-grade and later recipes. **Chosen.** |

Other cross-mod materials screened, such as platinum, electrum, invar, aluminum, uranium, silicon, steel, plastic, graphite, fluix and certus, each have two or more producer families. Kanthal is still mainly a material inside Modern Industrialization. The route adds a supply path. It does not remove MI from that tier.

## Route

| Step | New recipe ID | Inputs | Output |
| --- | --- | --- | --- |
| Melt | `atmx_kanthal_arc_route:arc_furnace/kanthal_hot_ingot` | 1 `#c:dusts/stainless_steel` plus 1 `#c:dusts/chromium` and 1 `#c:dusts/aluminum` as additives. 400 ticks, 409,600 RF (1,024 RF/t), plus electrode wear. | 2 `modern_industrialization:kanthal_hot_ingot` and `#c:slag` |
| Quench | `atmx_kanthal_arc_route:heat_frame_cooling/kanthal_hot_ingot` | 1 hot ingot under a Heat Frame below 273 K | 1 `modern_industrialization:kanthal_ingot`, with no bonus |

Price: the MI mixer turns the same three dusts into 3 hot ingots, and this route gives 2. MI therefore stays the bulk route. The route needs the IE Arc Furnace (electrodes and power) and PneumaticCraft refrigeration. It uses no MI blast or cooling recipe. A Field Manual entry, `kanthal_arc_route`, is included.

## Verification (offline only)

Run `py -3.13 -B development/experiments/claude-lead216-progression/verify.py`. It passes and writes `testing/claude-lead216-progression/verification.json`. The script checks the following:

- **Pins:**
  - Integrated.214 server and client ZIPs.
  - IE, PneumaticCraft, MI, OpenLoader and NuclearCraft jars.
  - The pinned recipe audit and its mechanics file.
  - The titanium verify helper.
- **Formats:**
  - Only native Arc Furnace and Heat Frame fields are used.
  - The recipe stays within the Arc Furnace's 4 additive slots.
  - There is no bonus output and no secondary output.
  - The 273 K global threshold does not change.
  - The tags and items exist.
- **No collisions:** no recipe ID, overlay destination or namespace clashes with either 214 ZIP or the jars. No KubeJS removal matches the new recipes.
- **Reachability** (73,809 recipes, including 402 supplemented):
  - No item is lost. 61,233 items are obtainable before and after.
  - Gap witness: with the MI Kanthal chain removed, Kanthal is unreachable before the change and reachable after it.
  - Kanthal stays reachable with every MI blast-furnace and cooling recipe removed.
  - With every Kanthal producer stripped, the route's machines and inputs are still obtainable. Nothing needs Kanthal to make Kanthal.
- **No free loop:**
  - No recipe breaks Kanthal back down into stainless steel, chromium or aluminum.
  - The yield of 2 is lower than both the 3 dusts used and the 3 from the MI mixer.
  - The Kanthal cycle among MI parts is entered from outside.
- **Negative fixture (in the same run):** a 12-ingot yield, Kanthal used as an additive, 5 additives, bonus 0.5 and 300 K. It fails all six expected checks: additive slots, bonus, threshold, free loop or bulk yield, gap witness, and the soft-lock check.
- **Plan:** `proposed-plan.json` lists exactly the four overlay files and the required preview.20 parent.

## Stale PROG-01 text

The 214 server ZIP contains six same-slot Ironwood to Knightmetal Smithing refits: helmet, chestplate, leggings, boots, sword and axe (`atmx_knightmetal_armor_refit`, `_sword_refit` and `_axe_refit`). `verify.py` asserts this. The "Add optional same-slot Twilight Forest progression from invested Ironwood armor" clause can therefore be dropped from PROG-01 `remaining`.

## Not verified

No Minecraft launch, so none of these have been checked in game:
- OpenLoader loading the pack.
- The Arc Furnace accepting a 2-count item output with two additives.
- Heat Frame rate and how much refrigeration it needs.
- JEI display.
- Almost Unified behavior.
- Power cost and play time against the MI route.

The model treats fluids as freely available.

## Rollback

Remove `kanthal-arc-route` from the plan and rebuild. On a stopped server, delete `config/openloader/packs/atmx_kanthal_arc_route/` and the `kanthal_arc_route.json` Field Manual entry. The component adds no registry entries, tags or save data. The MI recipes are unchanged.
