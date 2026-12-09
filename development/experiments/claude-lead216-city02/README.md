# City sectors

CITY-02 and ASSET-01. Four more stateful infrastructure plans extend the eight in [claude-wave-construction](../claude-wave-construction/README.md), with the same plan format, generator, both native file formats, previews, exact bills and all eight placement transforms (`SectorReadback.java` is unchanged). Each plan is derived from an existing one and keeps its edge cross-section, so it joins the existing sectors at a 16-block pitch. `build.py` loads the original plans and checks the shared join profiles against them.

| Design | X x Y x Z | Stateful blocks | Joins |
|---|---:|---|---|
| T Junction | 11 x 5 x 11 | slab kerb, stair seats, standing lanterns, log posts | `two_lane_road` north, south, east |
| Bus Stop Carriageway | 11 x 5 x 16 | stair seats, spruce slab roof, hanging and standing lanterns | `two_lane_road` north, south |
| Rail Terminus Buffer | 11 x 5 x 16 | straight rails, andesite slabs, stone-brick buffer stops | `double_track` north |
| Factory Mezzanine Bay | 16 x 8 x 16 | four-step stair run, deck, hanging lanterns | `factory_floor` north, south |

Stateful cell counts are in the build verification report (31, 87, 164 and 17). Origin, orientation, allowlist, placeholder and repair rules are those of the original component. The Factory Mezzanine Bay's keep volume is the whole hall interior, as in the original bay, so its open cells are placeholders.

## Build and verify

    py -3.13 -B development/experiments/claude-lead216-city02/build.py
    py -3.13 -B development/experiments/claude-lead216-city02/build.py --check
    py -3.13 -B development/experiments/claude-lead216-city02/check_rejections.py
    py -3.13 -B development/experiments/claude-lead216-city02/verify.py

Output goes to `testing/claude-lead216-city02/build`. `verify.py` pins the Integrated.215 server ZIP and shared lock, checks overlay collisions, block IDs and that `proposed-plan.json` matches the build. `check_rejections.py` runs 25 refusal cases, including mismatched joins against the original carriageway, double track and factory floor.

## Verified and unverified

Verified, detached and static: geometry, supports, clearances, joins against the existing sectors, byte-identical regeneration, native readback of both formats with all eight transforms, archive pins and overlay uniqueness.

Unverified, with launches paused: Structurize catalog listing and placement, Schematicannon, Builder consumption, Placeholder behaviour during rebuilds, claim enforcement, whether a cart actually stops at the buffers, and stair walkability of the mezzanine run in game.

## Rollback

Remove the overlay paths in `proposed-plan.json` (one pack folder, four schematics, one index, one Field Manual entry) from a stopped copy. No save data, registry entry, recipe, mod or config is added.
