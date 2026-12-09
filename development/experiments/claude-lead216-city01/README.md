# Colony equipment sectors

CITY-01 and ASSET-01. Four material-budgeted, MineColonies-compatible sectors with placeholders that reserve private owner equipment and fittings. They use the same plan format, generator, native writers, readback fixture and exact bills as [claude-wave-construction](../claude-wave-construction/README.md). The new part is a `budget` object in every plan (`max_blocks` and optional `max_per_block`). `build.py` refuses a plan whose exact bill exceeds it.

| Design | X x Y x Z | Blocks (budget) | Reserved placeholders | Fittings the owner supplies |
|---|---:|---:|---:|---|
| Builder Storage Annex | 11 x 6 x 10 | 367 (380) | 81 | two Chests, Barrel, storage volume |
| Smelter Hall | 12 x 6 x 10 | 395 (400) | 120 | two Blast Furnaces, Smoker, Anvil, flue volume |
| Reactor Plant Room | 12 x 7 x 10 | 435 (440) | 120 | Mekanism Energy Cube, Fluid Tank, Chemical Tank, cable chase |
| Survey Office | 10 x 6 x 9 | 310 (320) | 72 | CC:Tweaked Advanced Computer and Printer, Lectern, desk volume |

Every fitting pad, reserved volume and station cell is a Structurize Placeholder in the Structurize file. A MineColonies Builder neither clears nor charges for those cells and builds the shell at the normal block price. The Create file stores no placeholder. Fittings never enter the Builder bill. The rules for origin, allowlist (22 vanilla blocks), supports and repair are those of the original component. The plant room is not reactor containment.

## Build and verify

    py -3.13 -B development/experiments/claude-lead216-city01/build.py
    py -3.13 -B development/experiments/claude-lead216-city01/build.py --check
    py -3.13 -B development/experiments/claude-lead216-city01/check_rejections.py
    py -3.13 -B development/experiments/claude-lead216-city01/verify.py

`check_rejections.py` runs 24 refusals, including total and per-block budget overruns. `verify.py` pins the Integrated.215 server ZIP and shared lock, overlay uniqueness, vanilla block IDs, and the Create, Mekanism and CC:Tweaked fitting assets in their pinned jars. Output goes to `testing/claude-lead216-city01/build`.

## Verified and unverified

Verified, detached and static: geometry, supports, budgets, placeholders, byte-identical regeneration, native readback of both formats with all eight transforms, and archive and asset pins.

Unverified, launches paused: Structurize listing and placement, Builder requests, consumption and placeholder handling in a real build, Schematicannon, claim enforcement, and whether each fitting fits its pad in game. Fitting footprints beyond one cell were not read from the jars for these plans.

## Rollback

Remove the overlay paths in `proposed-plan.json` (one pack folder, four schematics, one index, one Field Manual entry) from a stopped copy. No save data, registry entry, recipe, mod or config is added.
