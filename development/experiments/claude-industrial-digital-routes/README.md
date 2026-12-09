# Industrial and digital overlap routes

The S05-01 early graph reaches Create rotation, industrial FE and digital storage as three separate goals. Nothing consumed `first_mechanical_rotation`, so mechanical production never fed electricity. This component adds that missing connection as graph data only. No recipe, quest or config is changed, because the native recipes already exist.

## The overlap

Rotation (crank or water wheel) → Create press and Create Crafts & Additions Rolling Mill → Copper Spool → Mechanical Crafter → Alternator → FE → Refined Storage Grid and External Storage. The new nodes are `createaddition:alternator`, `rotation_derived_fe` and `rotation_powered_digital_storage`. `rotation_fe_is_industrial_fe` also makes the Alternator a third source for the existing `first_industrial_fe`.

## Exact recipe IDs (Integrated.198)

Jar SHA-256 values in `release-lock.json` of `ATM10-Expanded-Server.zip` match `server/runtime/mods`: Create 6.0.10 `ef87fe57…`, Create Crafts & Additions 1.7.2 `71e9c3ac…`, Refined Storage 2.0.9 `a1947e31…`. The pack's KubeJS (inherited and overlay) does not remove or replace any of these recipes.

- `create:crafting/kinetics/mechanical_press`, `mechanical_crafter`, `shaft`; `create:pressing/iron_ingot`, `pressing/copper_ingot`; `create:item_application/andesite_casing_from_log`, `brass_casing_from_log`; `create:mixing/brass_ingot` (heated); `create:crafting/materials/electron_tube`.
- `createaddition:crafting/rolling_mill`, `crafting/spool`, `crafting/copper_spool`; `createaddition:rolling/iron_ingot` (rod), `rolling/copper_plate` (wire); `createaddition:mechanical_crafting/alternator`.
- Refined Storage `refinedstorage:controller`, `grid`, `external_storage` (already in the early graph as `refined_storage_parts`).

## AND and OR structure

A route's `requires` are joined by AND. Routes with the same `grants` are OR.

- Alternator = Mechanical Crafter AND rotation AND Andesite Alloy AND iron plate AND iron rod AND Copper Spool.
- Brass (for the Brass Casing) = heated Create mixer OR hand-crafted `railcraft:brass_ingot_crafted_with_ingots`. Railcraft brass is in `c:ingots/brass`.
- Overlap = `rotation_derived_fe` AND `refined_storage_parts` AND a Chest.
- Tags such as `c:plates/iron` are also satisfied by AllTheOres, Immersive Engineering, Modern Industrialization, Railcraft and Ad Astra items. Only the Create route is modeled.

## Ways in that remain

`verify.py` asserts these with the existing checker. It also asserts that the early targets reach exactly what the early graph alone reaches.

- FE: Heat Generator, Starter Furnator and Alternator, each still reachable with either other route removed.
- Rotation: crank or water wheel. The overlap survives omitting `water_flow`.
- Digital storage: Integrated Terminal (no FE) or Refined Storage (FE).
- Brass: mixer or hand craft.

## Findings that remain open

- Omitting `nether_access` closes both digital routes (glowstone, quartz). That predates this change.
- The overlap needs Polished Rose Quartz for the Electron Tube. Modern Industrialization also has `compat/create/assembler/electron_tube` and a Rose Quartz polishing reaction, but it takes EU and is not modeled.
- Alternator output rate, stress cost and play time are unwitnessed. No Minecraft runtime test was run.

## Run

```powershell
python -B development/experiments/claude-industrial-digital-routes/verify.py
python -B development/experiments/claude-industrial-digital-routes/compose_routes.py testing/early-and-overlap.json
python -B development/tools/check_progression_routes.py testing/early-and-overlap.json --minimum-depth
```

Rollback: delete this directory.
