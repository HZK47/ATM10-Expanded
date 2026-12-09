# Titanium Arc Route

PROG-01, with RES-02 and PHIL-08 and PHIL-09. This component adds an optional second way to make finished titanium. It runs through Immersive Engineering and PneumaticCraft and keeps the melt-then-cool structure of the existing route.

## The gap

Titanium gates the Modern Industrialization highly advanced tier, the Era IV to V step of that mod. Titanium rotors, gears, tanks and casings feed the Plasma Turbine, Large Advanced Pump, Large Diesel Generator, Quantum Tank, the highly advanced hatches and hull, and the Industrialization Overdrive Multi Processing Array. In Integrated.211 every pre-nuclear titanium ingot came from one chain:

- The Modern Industrialization Electric Blast Furnace at 128 EU/t (kanthal coils) makes the hot ingot (`materials/blast_furnace/titanium_from_raw` or `materials/titanium/blast_furnace/dust`).
- A Vacuum Freezer or Heat Exchanger cools it.

The `res02-nuclear-titanium-gate` deliberately removed the NuclearCraft furnace and melter shortcuts, so that every route keeps a hot-ingot stage and a cooling stage. The only other source is the NuclearCraft target chamber, which is Era V. Tungsten, by contrast, already has a native Immersive Engineering Arc Furnace route.

## The route

| Step | Recipe ID (new) | Inputs | Output |
| --- | --- | --- | --- |
| Melt | `atmx_titanium_arc_route:arc_furnace/titanium_hot_ingot_from_raw` | 1 `#c:raw_materials/titanium` and 1 `#c:dusts/coal_coke` additive; 400 ticks, 409,600 RF (1,024 RF/t), electrode wear | 1 `modern_industrialization:titanium_hot_ingot` and `#c:slag` |
| Quench | `atmx_titanium_arc_route:heat_frame_cooling/titanium_hot_ingot` | 1 hot ingot in an inventory with a Heat Frame below 273 K | 1 `modern_industrialization:titanium_ingot`, with no bonus |

These are native recipe types loaded from an OpenLoader data pack, with no script or Java. The stages mix freely. An arc-melted ingot can go into a Vacuum Freezer, and a blast-furnace ingot can go under a Heat Frame. A Field Manual entry (`titanium_arc_route`, category `atm10expanded:operations`) explains both routes.

Balance:
- The Arc Furnace route yields 1 hot ingot per Raw Titanium. The Modern Industrialization acid route yields 4 per 3, so it keeps its bulk advantage (PHIL-09).
- The arc step costs twice the RF per tick of native Arc Furnace steel. It also consumes coke dust and electrode wear.
- The quench needs sustained refrigeration from ice, a Heat Sink or a Vortex Tube, because each ingot adds heat to the frame.
- Raw Titanium can come from mining or from the paid Mystical Agriculture titanium crop, so both routes can be automated once earned.

Native fact checked by `javap` on PneumaticCraft 8.2.24: `HeatFrameEntity` cools only while the frame is below `HeatFrameCoolingRecipeImpl.getMaxThresholdTemp`, the largest threshold of any cooling recipe. Recipe matching ignores each recipe's own threshold. Native ice, obsidian and plastic recipes already set that maximum to 273 K. This recipe uses 273 K, so the global threshold does not change. `bonusMultiplier: 0` makes `calculateOutputQuantity` return exactly 1.

## Inputs (SHA-256)

- Integrated.211 server `5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb`, client `34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba` (read-only).
- Immersive Engineering 1.21.1-12.4.2-194 `45942985…debc`, PneumaticCraft 8.2.24 `03fa2688…0b15`, Modern Industrialization 2.5.12 `56f59a5a…5262`, OpenLoader 21.1.5 `c0becabb…42ff`.
- Recipe-graph tool `claude-wave-progression/tools/recipe_audit.py` `b1df4fcd…94e2` and `mechanic_sources.json` `01db8f36…117ed`, plus `development/tools/check_progression_routes.py` `0833862a…7b48`. All are used read-only.

## Verification (offline, implementation evidence only)

`py -3.13 -B development/experiments/claude-lead211-progression-titanium-arc/verify.py` passes. It writes `testing/claude-lead211-progression/verification.json`. The script checks:

- **Pins:** every input above.
- **Format:** only native Arc Furnace and Heat Frame fields, and the `id` output form already used in the IE jar. The tags `c:raw_materials/titanium`, `c:dusts/coal_coke` and `c:slag` are non-empty. Both MI items are registered. There are no secondaries and no bonus, and the 273 K threshold is unchanged.
- **Collisions:** none for recipe IDs, overlay destinations or the namespace, checked against both 211 ZIPs and the pinned jars. No upstream or overlay KubeJS removal matches the new IDs or outputs.
- **Recipe graph:** the 211 layer has 73,580 recipes. It includes 185 Immersive Engineering machine recipes that the audit cannot parse (tag outputs and fluid-bearing recipes), parsed from the pinned jar. Results:
  - No item is lost: 60,898 obtainable items before and after.
  - Gap witness: with the MI blast and cooling recipes and the NuclearCraft target chamber removed, titanium is unreachable before and reachable after.
  - With every titanium-producing recipe except the new pair stripped, the Arc Furnace parts, graphite electrodes, Heat Frame, a cold source, Raw Titanium and coke dust stay obtainable. The route therefore never needs titanium.
  - The one titanium strongly connected component (MI parts, dust and ingot) is entered from outside.
- **Route model:** `titanium_routes.json` resolves with the MI family omitted, with IE and PNC omitted, and in both mixed orders. It is unreachable only when both furnace families are omitted, as expected.
- **Plan:** `proposed-plan.json` lists exactly the four component files with the required parent.

A negative fixture fails as intended: bonus 0.5, 300 K, 2 hot ingots, and titanium as an arc additive. Its output is in `testing/claude-lead211-progression/fixtures/`.

## Not verified

- No Minecraft launch and no in-game check:
  - OpenLoader load order and the recipe codecs at runtime
  - JEI display
  - the Arc Furnace actually accepting the item output
  - Heat Frame cooling speed and refrigeration demand
  - cold-biome passive cooling
  - Almost Unified behaviour on the new outputs
- Rates, power cost and play time against the MI route are unmeasured.
- No quest was added. The upstream chapters are owned elsewhere, and the Field Manual entry is the player guide.

## Rollback

Remove the `titanium-arc-route` component from the plan and rebuild. On a stopped server, delete `config/openloader/packs/atmx_titanium_arc_route/` and the Field Manual entry `titanium_arc_route.json`. The change has no registry entries, save data or tags. Hot and finished ingots already made are native MI items and stay valid. The MI recipes were never changed.
