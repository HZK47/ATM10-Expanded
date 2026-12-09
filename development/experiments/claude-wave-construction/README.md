# Infrastructure sectors

CITY-01, CITY-02, ASSET-01 and QUEST-04. These eight original modules give the catalog its first road, rail, port, factory and reactor sectors. Each one fits inside one chunk span, so a player can place, claim and repair one module at a time. Modules with matching edges join at a 16-block pitch. Each design ships as a Create schematic and a Structurize decoration, with an SVG sheet showing every layer, a floor-plan thumbnail, an exact block bill and a Field Manual entry.

| Design | X × Y × Z | Use | Joins |
|---|---:|---|---|
| Carriageway Segment | 11 × 5 × 16 | Two-lane road with slab footways and lantern posts | `two_lane_road` north and south |
| Crossroads Junction | 11 × 5 × 11 | Four-way junction with marked crossings | `two_lane_road` on all four edges |
| Double Track Segment | 11 × 5 × 16 | Twin minecart line on an andesite bed with walkways | `double_track` north and south |
| Halt Platform | 11 × 6 × 16 | Side platforms, stair ramps, canopies, two cargo Barrel fittings | `double_track` north and south |
| Quay Berth | 16 × 6 × 12 | Shore quay, timber deck, bollards, covered cargo shelter | `quay_edge` east and west |
| Factory Bay Module | 16 × 8 × 16 | Repeatable hall bay: two 4-wide machine bays and a 4-wide aisle | `factory_floor` north and south |
| Factory Gable End | 16 × 8 × 5 | Closes a bay run with a 4 × 4 loading door and an apron | `factory_floor` north |
| Fission Reactor Hall | 16 × 9 × 16 | Hall around an exact 5 × 5 × 5 Mekanism Fission Reactor envelope | none |

The unrotated origin is the northwest floor corner. X runs east, Y up and Z south. Every plan has its approach on the south side. Y0 is a complete floor. The Quay Berth's Y0 sits on the water surface. It replaces only surface cells and holds no water.

## Plan format

The editable source is [layouts](layouts). Each palette value is a full block state written in property-name order, for example `minecraft:rail[shape=north_south,waterlogged=false]`. `build.py` accepts only 22 allowlisted vanilla blocks and their listed property values. None of those blocks has a block entity, a fluid or gravity. None is a storage or valuable block, and `waterlogged` is always false. Rails, standing lanterns, hanging lanterns and chains need the correct support below or above them. Stairs must be straight and have no stair directly in front or behind. Plans can't express double slabs, ascending rails, fences, walls or panes.

Besides blocks, a plan can declare:

- `stations`: fittings the owner supplies. Each sits on an exact pad block, or on a face of an envelope away from its frame edges. A station can also require adjacency to another station.
- `envelopes`: a multiblock volume the owner builds. Only `mekanism_fission` is reviewed. Each span must be 3 to 18 blocks, the `CuboidStructureValidator` default inherited by `FissionReactorValidator` in MekanismGenerators 10.7.19.85.
- `clear_areas`: cells that must stay open (walkways, track gauges, aisles), optionally with a required floor block.
- `keep_volumes`: owner equipment space.
- `joins`: an edge, a profile name and a layer count. Every edge sharing a profile name must present the same cross-section.

## Placeholders and repair

In the Structurize file, every station cell, every envelope cell and every open cell inside a keep volume is `structurize:blocksubstitution` (the Structurize Placeholder Block). The Create file stores no air and no placeholders, so the Schematicannon never removes anything.

Static evidence from the pinned JARs:

- Structurize 1.0.839 `PlacementHandlers$SubstitutionPlacementHandler`. Under survival ("fancy") placement, `handle` passes without changing the world, `doesWorldStateMatchBlueprintState` returns true and `getRequiredItems` returns an empty list. The operator instant paste writes the visible Placeholder block.
- MineColonies 1.1.1420 `AbstractEntityAIStructure.skipRemoval`. The clearing stage skips cells whose blueprint state is air or any of the three substitution blocks.
- MineColonies 1.1.1420 ships `blueprints/minecolonies/warped/decorations/supplies/ship.blueprint`. It stores the placeholder as a bare `Name` with empty `required_mods`, which is the same encoding used here.
- The earlier [Brickworks repair review](../construction-brickworks-repair/README.md) applies unchanged. A decoration whose primary block is not a Decoration Controller gets a native `BUILD` instead of a `REPAIR`. That build can remove blocks in blueprint-air cells and reset changed cells.

So rebuilding a damaged sector means placing the same design at the same anchor and rotation. The Builder restores shell blocks at the normal block price. Placeholder cells (fitted machines, the reactor, factory equipment and coolant penetrations) are left alone and cost nothing. Other open cells are cleared. No plan holds items, energy, fluids, entities or block-entity data, so a rebuild can't restore a lost inventory or valuable.

## Reactor hall

The yellow pad marks the exact 5 × 5 × 5 envelope at X5–9, Y1–5, Z4–8. That gives 98 shell positions and 27 interior positions. The plan marks three Fission Reactor Ports at the centres of the west, east and south faces, a Logic Adapter above the south port, a CC: Tweaked Computer on a plinth touching the south port (for the existing `fission-local-observer` route), and a Radioactive Waste Barrel pad. The west and east walls each have a one-block coolant penetration at Y3, kept as placeholders. Use the existing Reactor Workshop quests for fuel, cooling, waste and shutdown.

The hall is not proven containment. Upstream `config/Mekanism/generators.toml` keeps `fission_reactor.meltdowns.enabled = true` with `radius = 8.0`, and Integrated.205 doesn't replace that file. The fitting item and blockstate assets exist in the pinned Mekanism 10.7.19.85, MekanismGenerators 10.7.19.85 and CC: Tweaked 1.120.2 JARs. Their hashes are in the verification report.

## Build and verify

From the workspace root:

    py -3.13 -B development/experiments/claude-wave-construction/build.py
    py -3.13 -B development/experiments/claude-wave-construction/build.py --check
    py -3.13 -B development/experiments/claude-wave-construction/check_rejections.py

`build.py` validates every plan and the shared join profiles, then writes both native formats, previews, thumbnails, the original pack icon, the Field Manual entry and the index to `testing/claude-wave-construction/build`. It checks the exact Integrated.205 archives, their shared lock, the pinned providers and the absence of overlay collisions. It then compiles [SectorReadback.java](SectorReadback.java) against the pinned NeoForge 21.1.266 profile and Structurize, BlockUI and Domum Ornamentum. The fixture parses every expected state with the vanilla command parser and requires a complete, canonical, entity-free, fluid-free and non-falling state. It reads each blueprint through `BlueprintUtil` and checks the raw placeholder cells. It round-trips the blueprint and applies all eight Structurize `RotationMirror` transforms through the native `Blueprint.setRotationMirror`. Each placed state must equal vanilla mirror-then-rotate. The Create file must load through `StructureTemplate`, round-trip and contain no placeholder. Outputs are frozen: a changed byte fails the run. `--check` fails on any missing output. `proposed/infrastructure-sectors.candidate.json` is regenerated only when deleted.

`check_rejections.py` changes valid plans in memory. It confirms 26 refusals, including inventories, valuables, fluids, falling blocks, waterlogged or incomplete states, unsupported rails and lanterns, stair corners, blocked clearances, floor holes, oversized footprints, undersized or obstructed reactor envelopes, ports on frame edges, a detached observer, mismatched joins and path-like identifiers.

## Verified and unverified

Verified (detached and static): exact plan geometry, bills, joins, fitting pads and envelope rules; byte-identical regeneration; native readback of both formats through the pinned vanilla and Structurize code, including all eight transforms; the Integrated.205 archive, lock, provider pins and overlay paths; and the fitting assets in the pinned JARs.

Unverified, pending live acceptance with launches paused: Structurize catalog listing and Build Tool placement; Builder material requests and consumption; Placeholder behavior during a real rebuild; Schematicannon printing; FTB claim enforcement at placement; and fission multiblock formation in the marked envelope.

The SectorReadback fixture also passes Structurize an unconstructed `ServerLevel` carrying only the matching registry access, because `setRotationMirrorRelative` needs it. That stand-in is valid only because these blueprints have no block entities or entities.

## Rollback

Remove the overlay paths listed in the proposed candidate plan (one Structurize pack folder, eight Create schematics, one index and one Field Manual entry) from a stopped copy. The designs leave future selection. Already built sectors remain ordinary world blocks. A visible Placeholder block exists only where an operator used instant paste. No save data, registry entry, recipe, mod or config is added.
