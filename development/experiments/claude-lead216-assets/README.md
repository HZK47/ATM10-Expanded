# Works sectors

ASSET-01 (wider catalog), with CITY-01 and CITY-02. Five more original, editable sector plans extend the eight in [claude-wave-construction](../claude-wave-construction/README.md). They use the same plan format, generator, native writers, previews and exact block bills. Only vanilla shell blocks from the original 22-block allowlist are used. Create and ComputerCraft machines are owner-supplied fittings on marked pads.

| Design | X x Y x Z | Use | Fittings (owner supplies) |
|---|---:|---|---|
| Ore Processing Bay | 13 x 6 x 12 | Roofed Create milling bay with a clear walkway | Millstone, two Crushing Wheels two cells apart (controller gap), Encased Fan, Depot |
| Fission Control Room | 12 x 6 x 10 | Windowed room with a console desk and monitor wall space | Two Advanced Computers, Speaker, Wired Modem; 4 x 2 monitor in keep space |
| Train Station Platform | 11 x 6 x 16 | Twin raised platforms, ramps and canopy around one track corridor | Create Train Station; track in the keep corridor |
| Quest Hub Kiosk | 9 x 6 x 9 | Open canopy kiosk with a compass floor and central dais | Lectern |
| Vault Depot | 12 x 6 x 10 | Roofed shed with a vault bay, depot bay and loading lane | Item Vault, Depot |

Unrotated origin is the northwest floor corner, approach on the south side, Y0 a full floor. The Train Station Platform joins itself north and south on the `station_bed` profile. The control room is not reactor containment and links to nothing by itself.

## Files

- [layouts](layouts): the editable source plans. Edit these, then rebuild.
- `build.py`: derived from the original generator. It writes a Create schematic and a Structurize decoration per plan, an SVG sheet and PNG thumbnail, the block bill, a Field Manual entry, an index and the pack icon to `testing/claude-lead216-assets/build`. It then checks the Integrated.215 archives and runs `SectorReadback.java` against the pinned NeoForge, Structurize, BlockUI and Domum Ornamentum jars. Outputs are frozen and byte-checked.
- `verify.py`: pins the Integrated.215 server ZIP and shared lock SHA-256, checks that no overlay path collides, that every block ID and fitting item exists in the pinned game data and mod JARs, and that `proposed-plan.json` matches the build.
- `proposed-plan.json`: the lead-owned package plan proposal (component `claude-lead216-assets-works-sectors`, depends on `field-manual`).

## Build and verify

    py -3.13 -B development/experiments/claude-lead216-assets/build.py
    py -3.13 -B development/experiments/claude-lead216-assets/build.py --check
    py -3.13 -B development/experiments/claude-lead216-assets/verify.py

Paths added: one Structurize pack folder (`blueprints/atmx_works_sectors`), five Create schematics `schematics/atmx_works_*.nbt`, `config/atm10expanded/works_sectors.json` and one Field Manual entry `works_sectors.json`. None exists in Integrated.215.

## Verified and unverified

Verified, detached and static: plan geometry, supports, clearances and fitting pads; byte-identical regeneration; native readback of both formats with all eight rotation and mirror transforms; the Integrated.215 archive and lock hashes; overlay path uniqueness; block and fitting IDs.

Unverified, with launches paused: Structurize catalog listing and Build Tool placement, Schematicannon printing, MineColonies Builder requests and consumption, Placeholder behaviour in a real rebuild, FTB claim enforcement, and visual fit of fittings in the placed world. The pad cells mark positions only. `check_rejections.py` runs 26 refusal cases against these plans (PASS). Footprints were read from the pinned Create 6.0.10 bytecode: Crushing Wheels pair at a distance of 2 with the controller between (the original pads were adjacent and were corrected); an Item Vault is at most 3 wide and 9 long, so the 4 x 3 x 4 vault bay fits a 3 x 3 vault; the Train Station is a one-block track piece and the 3-wide corridor is the carriage width. A horizontal wheel rim still overlaps the floor visually. Placeholder and repair behaviour is the same as the original component's README and is equally unproven live.

## Rollback

Remove the overlay paths in `proposed-plan.json` from a stopped copy. Built sectors remain ordinary world blocks. No registry entry, recipe, mod or config is added.
