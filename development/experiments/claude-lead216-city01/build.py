"""Build the original city infrastructure sector plans into native Create and Structurize files.

Run from the workspace root:  py -3.13 -B development/experiments/claude-lead216-city01/build.py
Add --skip-native to stop before the Java readback, or --skip-profile to stop before the archive proof.

The editable source is layouts/<id>.plan.json. Each palette value is a full block state, for example
"minecraft:rail[shape=north_south,waterlogged=false]". Only the allowlisted vanilla blocks below are
accepted. None of them has a block entity, a fluid or gravity, and none is a storage or valuable block,
so a plan can never carry inventories, energy, fluid contents or copied valuables.
"""
import argparse
from collections import Counter
from gzip import compress
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import re
from struct import pack
import subprocess
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from zlib import compress as deflate, crc32

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = ROOT / "testing/claude-lead216-city01/build"
VERSION = "0.1.0"
ARCHIVE = f"atmx-colony-equipment-sectors-{VERSION}.zip"
PACK_NAME = "ATM10 Expanded Colony Equipment Sectors"
PACK = "blueprints/atmx_colony_equipment_sectors"
INDEX = "config/atm10expanded/colony_equipment_sectors.json"
GUIDE = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/colony_equipment_sectors.json"
GUIDE_CATEGORY = "atm10expanded:operations"
COMPONENT = "claude-lead216-city01-equipment-sectors"
PROPOSAL = HERE / "proposed-plan.json"
# Integrated.215's parent package (development_candidate.parent in its shared lock).
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
LAYOUTS = ("city01_builder_storage_annex", "city01_smelter_hall", "city01_reactor_plant_room", "city01_survey_office")
CATEGORIES = {"factories", "reactors", "civic"}
PROGRESSION = {"early", "mid", "late"}
DATA_VERSION = 3955
AIR = "minecraft:air"
# Structurize "Placeholder Block". Under survival (fancy) placement its handler leaves the world cell untouched,
# reports a match and requests no item; MineColonies' clearing stage skips it too (Structurize 1.0.839 and
# MineColonies 1.1.1420 bytecode). MineColonies' own ship.blueprint stores it as a bare Name with empty required_mods.
PLACEHOLDER = "structurize:blocksubstitution"
MAX_PLAN_BYTES = 65_536
MAX_HORIZONTAL = 16   # One chunk per module keeps every sector inside a single claimable chunk span.
MAX_HEIGHT = 16
MAX_VOLUME = 4096
MAX_DECODED = 64 * 1024
MAX_COMPRESSED = 16 * 1024
MAX_RATIO = 48
MAX_PAGE_TEXT = 410

# Exact baseline the sectors were checked against.
BASELINE = "reference/audits/integrated-development-candidate-215.json"
PROVIDERS = {
    "structurize-1.0.839-1.21.1.jar": "9b3e1837e9cf9b13a094fe92d5f26aa61e55e6f55ba67d7e61c1fc9abdcd7e43",
    "blockui-1.0.212-1.21.1-snapshot.jar": "b7bab58b5f3d8eb722609005d628a0094d9220eb3b7edf4e0acd4ee9d592dca4",
    "domum-ornamentum-1.0.237-snapshot-main.jar": "1c420344edbf2c78837dfa3137a29bb65cffe24c01b5c57df9546c33ae24bb77",
    "minecolonies-1.1.1420-1.21.1-snapshot.jar": "93e7b6e9e89d279131bd046a0ef86763a35449639695df12752778358eba7bc1",
    "create-1.21.1-6.0.10.jar": "ef87fe5709f1ba1f5b8bb20a2925b5afb4669e178fd6d8bf10c167759eefe37a",
    "Mekanism-1.21.1-10.7.19.85.jar": "004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43",
    "MekanismGenerators-1.21.1-10.7.19.85.jar": "0e5783b111e756f27b48c62b2f0e02fff750c77f7985ff809bfadc5f444ba4ac",
    "cc-tweaked-1.21.1-forge-1.120.2.jar": "e8651fe24b384e925e563c9ad077644744474e2e7c0adb8e6d5b4757598dce9f",
    "Patchouli-1.21.1-93-NEOFORGE.jar": "959af52ed6640c316c3a8469203420be4aeea11ad6603890ba83bf48f5d9f993",
}
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
FITTING_JARS = {"mekanism": "Mekanism-1.21.1-10.7.19.85.jar",
                "mekanismgenerators": "MekanismGenerators-1.21.1-10.7.19.85.jar",
                "computercraft": "cc-tweaked-1.21.1-forge-1.120.2.jar",
                "create": "create-1.21.1-6.0.10.jar"}

# Detached Java toolchain: the pinned NeoForge 21.1.266 server profile already used by earlier construction fixtures.
JAVA = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/java.exe")
PROFILE = ROOT / "testing/release-server-0.1.0-dev.integrated.21"
LIBS = PROFILE / "libraries"
TOOLCHAIN = {
    LIBS / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar":
        "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    LIBS / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar":
        "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
    LIBS / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-extra.jar":
        "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd",
}
WATER = ("waterlogged", ("false",))
SLAB = {"type": ("bottom", "top"), "waterlogged": ("false",)}
STAIRS = {"facing": ("north", "south", "east", "west"), "half": ("bottom", "top"),
          "shape": ("straight",), "waterlogged": ("false",)}

# id -> (kind, allowed properties, preview colour). Every property must be written out in full.
BLOCKS = {
    "minecraft:stone_bricks": ("full", {}, "#8b8792"),
    "minecraft:smooth_stone": ("full", {}, "#bebbc4"),
    "minecraft:polished_andesite": ("full", {}, "#a6aba5"),
    "minecraft:andesite": ("full", {}, "#888d88"),
    "minecraft:cobblestone": ("full", {}, "#747777"),
    "minecraft:deepslate_tiles": ("full", {}, "#403842"),
    "minecraft:polished_deepslate": ("full", {}, "#56535a"),
    "minecraft:spruce_planks": ("full", {}, "#8b623e"),
    "minecraft:glass": ("full", {}, "#a7dbe1"),
    "minecraft:tinted_glass": ("full", {}, "#4d3f58"),
    "minecraft:yellow_concrete": ("full", {}, "#e7b83d"),
    "minecraft:white_concrete": ("full", {}, "#e9ecec"),
    "minecraft:gray_concrete": ("full", {}, "#4f5458"),
    "minecraft:blue_concrete": ("full", {}, "#4774b0"),
    "minecraft:stripped_spruce_log": ("full", {"axis": ("x", "y", "z")}, "#73593a"),
    "minecraft:smooth_stone_slab": ("slab", SLAB, "#cfccd3"),
    "minecraft:polished_andesite_slab": ("slab", SLAB, "#b4b9b3"),
    "minecraft:spruce_slab": ("slab", SLAB, "#9c7149"),
    "minecraft:stone_brick_stairs": ("stairs", STAIRS, "#7a7682"),
    "minecraft:rail": ("rail", {"shape": ("north_south", "east_west"), "waterlogged": ("false",)}, "#6f5a3c"),
    "minecraft:lantern": ("lantern", {"hanging": ("false", "true"), "waterlogged": ("false",)}, "#f2b450"),
    "minecraft:chain": ("chain", {"axis": ("y",), "waterlogged": ("false",)}, "#3d4352"),
}
STATE = re.compile(r"(?P<id>[a-z0-9_]+:[a-z0-9_]+)(?:\[(?P<props>[a-z_]+=[a-z0-9_]+(?:,[a-z_]+=[a-z0-9_]+)*)\])?")
ASSET_ID = re.compile(r"[a-z][a-z0-9_]{0,62}")
EDGES = ("north", "south", "east", "west")


def require(test, detail):
    if not test:
        raise ValueError(detail)


def digest(data):
    return sha256(data).hexdigest()


def file_hash(path):
    return digest(path.read_bytes())


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=True) + "\n").encode("ascii")


# ---------------------------------------------------------------- plan reading and validation

def parse_state(text):
    """Return (block id, sorted property tuple) for a complete allowlisted state."""
    match = STATE.fullmatch(text)
    require(match, f"Malformed block state {text!r}")
    block = match["id"]
    require(block in BLOCKS, f"Block outside the reviewed allowlist: {block}")
    _, allowed, _ = BLOCKS[block]
    pairs = [pair.split("=") for pair in match["props"].split(",")] if match["props"] else []
    props = dict(pairs)
    require(len(props) == len(pairs) and set(props) == set(allowed), f"Write every property once: {text}")
    require(all(props[key] in allowed[key] for key in props), f"Property value outside the reviewed set: {text}")
    require(list(props) == sorted(props), f"Write properties in name order: {text}")
    return block, tuple(sorted(props.items()))


def read_plan(identifier):
    path = HERE / "layouts" / f"{identifier}.plan.json"
    require(path.resolve(strict=True) == path, f"Use the exact local editable plan: {identifier}")
    raw = path.read_bytes()
    require(len(raw) <= MAX_PLAN_BYTES and raw.isascii(), f"Plan too large or not ASCII: {identifier}")
    plan = json.loads(raw)
    require(plan["id"] == identifier, f"Plan id mismatch: {identifier}")
    return (plan, *decode_plan(plan))


def decode_plan(plan):
    """Return ((width, height, depth), {(x, y, z): state}) for one editable plan."""
    identifier = plan["id"]
    require(isinstance(identifier, str) and ASSET_ID.fullmatch(identifier), f"Plan id: {identifier!r}")
    palette = plan["palette"]
    require(palette and all(len(key) == 1 and key != "." for key in palette), "One non-dot symbol per state")
    require(len(set(palette.values())) == len(palette), "Map each state to one symbol")
    for state in palette.values():
        parse_state(state)
    layers = [layer["rows"] for layer in plan["layers"]]
    require([layer["y"] for layer in plan["layers"]] == list(range(len(layers))), "Number layers from Y0 upward")
    width, height, depth = len(layers[0][0]), len(layers), len(layers[0])
    require(width <= MAX_HORIZONTAL and depth <= MAX_HORIZONTAL and height <= MAX_HEIGHT, f"Footprint too large: {identifier}")
    require(width * height * depth <= MAX_VOLUME, f"Volume too large: {identifier}")
    require(all(len(layer) == depth and all(len(row) == width for row in layer) for layer in layers), "Ragged layer")
    cells = {}
    for (y, layer) in enumerate(layers):
        for z, row in enumerate(layer):
            for x, symbol in enumerate(row):
                if symbol != ".":
                    require(symbol in palette, f"Unknown symbol {symbol!r} at {(x, y, z)} in {identifier}")
                    cells[(x, y, z)] = palette[symbol]
    used = set(cells.values())
    require(used == set(palette.values()), f"Remove unused palette symbols: {identifier}")
    return (width, height, depth), cells


def kind(cells, position):
    state = cells.get(position)
    return BLOCKS[parse_state(state)[0]][0] if state else None


def props(cells, position):
    return dict(parse_state(cells[position])[1])


def supports_center_below(cells, above):
    """True when the cell under a hanging lantern offers a sturdy centre on its bottom face."""
    below_kind = kind(cells, above)
    if below_kind == "full":
        return True
    if below_kind == "slab":
        return props(cells, above)["type"] == "bottom"
    return below_kind == "chain"


def check_support(identifier, cells):
    for (x, y, z), state in cells.items():
        block_kind = kind(cells, (x, y, z))
        values = props(cells, (x, y, z))
        if block_kind == "rail":
            require(kind(cells, (x, y - 1, z)) == "full", f"Rail needs a full block below: {identifier} {(x, y, z)}")
        elif block_kind == "lantern" and values["hanging"] == "false":
            require(kind(cells, (x, y - 1, z)) == "full", f"Standing lantern needs a full block: {identifier} {(x, y, z)}")
        elif block_kind == "lantern":
            require(supports_center_below(cells, (x, y + 1, z)), f"Hanging lantern lacks support: {identifier} {(x, y, z)}")
        elif block_kind == "chain":
            require(supports_center_below(cells, (x, y + 1, z)), f"Chain lacks support: {identifier} {(x, y, z)}")
        elif block_kind == "stairs":
            # Straight stairs only, and no neighbour stair that would turn the shape into a corner.
            facing = values["facing"]
            front = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[facing]
            for dx, dz in (front, (-front[0], -front[1])):
                neighbour = (x + dx, y, z + dz)
                require(kind(cells, neighbour) != "stairs", f"Stairs would change shape: {identifier} {(x, y, z)}")


def edge_cells(size, edge, layers):
    width, _, depth = size
    if edge in ("north", "south"):
        z = 0 if edge == "north" else depth - 1
        return [(x, y, z) for y in range(layers) for x in range(width)]
    x = 0 if edge == "west" else width - 1
    return [(x, y, z) for y in range(layers) for z in range(depth)]


def box(zone):
    return tuple(product(*(range(lower, upper + 1) for lower, upper in zip(zone["min"], zone["max"], strict=True))))


def inside(size, cell):
    return all(0 <= value < limit for value, limit in zip(cell, size, strict=True))


def check_plan(plan, size, cells):
    identifier = plan["id"]
    width, height, depth = size
    require(plan["category"] in CATEGORIES and plan["progression"] in PROGRESSION, f"Category or stage: {identifier}")
    require(plan["approach"] == "south", f"Author every plan with its approach on the south side: {identifier}")
    require(len(plan["setup"]) < 510 and len(plan["detail"]) < 160 and plan["title"].isascii(), f"Text length: {identifier}")
    require(all((x, 0, z) in cells for x, z in product(range(width), range(depth))), f"Y0 must be a full floor: {identifier}")
    require(all((width // 2, y, depth - 1) not in cells for y in (1, 2)), f"Keep the south approach open: {identifier}")
    check_support(identifier, cells)
    budget = plan["budget"]
    bill = Counter(parse_state(state)[0] for state in cells.values())
    require(set(budget) <= {"max_blocks", "max_per_block"} and isinstance(budget["max_blocks"], int), f"Budget shape: {identifier}")
    require(len(cells) <= budget["max_blocks"], f"Material budget exceeded: {identifier} {len(cells)} > {budget['max_blocks']}")
    for block, limit in budget.get("max_per_block", {}).items():
        require(bill[block] <= limit, f"Material budget exceeded for {block}: {identifier}")

    envelopes = {}
    for envelope in plan.get("envelopes", []):
        require(envelope["kind"] == "mekanism_fission", "Only Mekanism Fission envelopes are reviewed")
        spans = [upper - lower + 1 for lower, upper in zip(envelope["min"], envelope["max"], strict=True)]
        # FissionReactorValidator extends CuboidStructureValidator: 3x3x3 to 18x18x18 (Mekanism 10.7.19.85 bytecode).
        require(all(3 <= span <= 18 for span in spans), f"Fission bounds: {identifier}")
        cells_in = box(envelope)
        require(all(inside(size, cell) and cell not in cells for cell in cells_in), f"Envelope must be clear: {identifier}")
        floor_y = envelope["min"][1] - 1
        require(all(cells.get((x, floor_y, z)) == envelope["floor"] for x, _, z in cells_in), f"Envelope pad: {identifier}")
        envelopes[envelope["name"]] = envelope

    stations = {station["name"]: tuple(station["position"]) for station in plan["stations"]}
    require(len(stations) == len(plan["stations"]) and len(set(stations.values())) == len(stations), f"Stations: {identifier}")
    for station in plan["stations"]:
        cell = tuple(station["position"])
        x, y, z = cell
        require(inside(size, cell) and cell not in cells, f"Station cell must be clear: {identifier} {station['name']}")
        require(re.fullmatch(r"[a-z0-9_]+:[a-z0-9_]+", station["item"]), "Station item id")
        if "envelope" in station:
            envelope = envelopes[station["envelope"]]
            low, high = envelope["min"], envelope["max"]
            on_face = [value in (lower, upper) for value, lower, upper in zip(cell, low, high, strict=True)]
            # Ports and adapters belong on a face, never on the casing frame edges or corners.
            require(sum(on_face) == 1, f"Fitting must be on a face and off the frame: {identifier} {station['name']}")
        else:
            require(cells.get((x, y - 1, z)) == station["pad"], f"Station pad: {identifier} {station['name']}")
        if "adjacent" in station:
            other = stations[station["adjacent"]]
            require(sum(abs(a - b) for a, b in zip(cell, other, strict=True)) == 1, f"Adjacency: {identifier}")

    for zone in plan["clear_areas"]:
        zone_cells = box(zone)
        require(all(inside(size, cell) and cell not in cells for cell in zone_cells), f"Clear area: {identifier} {zone['name']}")
        floors = [zone["floor"]] if "floor" in zone else zone.get("floor_any")
        if floors:
            require(all(cells.get((x, zone["min"][1] - 1, z)) in floors for x, _, z in zone_cells), f"Floor: {zone['name']}")

    for volume in plan["keep_volumes"]:
        require(all(inside(size, cell) for cell in box(volume)), f"Keep volume: {identifier} {volume['name']}")

    for join in plan["joins"]:
        require(join["edge"] in EDGES and 1 <= join["layers"] <= height, f"Join: {identifier}")


def placeholder_cells(plan, cells):
    """Air cells a Builder must never clear or rebuild: fittings, multiblock envelopes and owner equipment space."""
    zones = [*plan.get("envelopes", []), *plan["keep_volumes"], *(zone for zone in plan["clear_areas"] if zone.get("keep"))]
    kept = {cell for zone in zones for cell in box(zone)} | {tuple(station["position"]) for station in plan["stations"]}
    return {cell for cell in kept if cell not in cells}


def check_joins(plans):
    """Every edge with the same profile name must present the same cross-section along its axis."""
    profiles = {}
    for plan, size, cells in plans:
        for join in plan["joins"]:
            section = [cells.get(cell, AIR) for cell in edge_cells(size, join["edge"], join["layers"])]
            profiles.setdefault((join["profile"], join["layers"]), []).append((plan["id"], join["edge"], section))
    report = {}
    for (name, layers), rows in sorted(profiles.items()):
        first = rows[0][2]
        for identifier, edge, section in rows:
            require(section == first, f"Join profile {name} differs at {identifier} {edge}")
        report[name] = {"layers": layers, "edges": [f"{identifier}:{edge}" for identifier, edge, _ in rows],
                        "cells": len(first)}
    return report


# ---------------------------------------------------------------- native writers

def nbt_string(value):
    encoded = value.encode("ascii")
    return pack(">H", len(encoded)) + encoded


def named(tag_type, name, payload):
    return bytes((tag_type,)) + nbt_string(name) + payload


def compound(*entries):
    return b"".join(entries) + b"\x00"


def list_of(item_type, items):
    return pack(">Bi", item_type, len(items)) + b"".join(items)


def int_list(name, values):
    return named(9, name, list_of(3, [pack(">i", value) for value in values]))


def state_tag(state):
    block, properties = parse_state(state) if state not in (AIR, PLACEHOLDER) else (state, ())
    entries = [named(8, "Name", nbt_string(block))]
    if properties:
        entries.append(named(10, "Properties", compound(*(named(8, key, nbt_string(value)) for key, value in properties))))
    return compound(*entries)


def create_schematic(size, cells):
    """Vanilla StructureTemplate NBT, as read by the Create Schematic Table and Schematicannon."""
    palette = sorted(set(cells.values()))
    index = {state: number for number, state in enumerate(palette)}
    ordered = sorted(cells, key=lambda cell: (cell[1], cell[2], cell[0]))
    root = (int_list("size", size)
            + named(9, "palette", list_of(10, [state_tag(state) for state in palette]))
            + named(9, "blocks", list_of(10, [int_list("pos", cell) + named(3, "state", pack(">i", index[cells[cell]])) + b"\x00"
                                              for cell in ordered]))
            + named(9, "entities", list_of(0, []))
            + named(3, "DataVersion", pack(">i", DATA_VERSION)) + b"\x00")
    raw = named(10, "", root)
    return raw, compress(raw, compresslevel=9, mtime=0)


def structurize_blueprint(identifier, size, cells, kept):
    """Structurize v1 blueprint with block-state palette entries and no saved block entities or entities."""
    width, height, depth = size
    native = {**cells, **{cell: PLACEHOLDER for cell in kept}}
    palette = [AIR, *sorted(set(native.values()))]
    index = {state: number for number, state in enumerate(palette)}
    ordered = [index[native.get((x, y, z), AIR)] for y in range(height) for z in range(depth) for x in range(width)]
    # Structurize packs two shorts per big-endian int; an odd volume pads the final low half with zero.
    if len(ordered) % 2:
        ordered.append(0)
    packed = [high << 16 | low for high, low in zip(ordered[::2], ordered[1::2], strict=True)]
    anchor = compound(*(named(3, axis, pack(">i", 0)) for axis in "xyz"))
    optional = compound(named(10, "structurize", compound(named(10, "primary_offset", anchor))))
    body = compound(
        named(1, "version", pack(">b", 1)),
        *(named(2, "size_" + axis, pack(">h", span)) for axis, span in zip("xyz", size, strict=True)),
        named(9, "palette", list_of(10, [state_tag(state) for state in palette])),
        named(11, "blocks", pack(">i", len(packed)) + pack(f">{len(packed)}i", *packed)),
        *(named(9, key, list_of(0, [])) for key in ("tile_entities", "entities", "required_mods")),
        named(8, "name", nbt_string(identifier)),
        named(9, "architects", list_of(8, [nbt_string("ATM10 Expanded")])),
        named(3, "mcversion", pack(">i", DATA_VERSION)),
        named(10, "optional_data", optional),
    )
    raw = named(10, "", body)
    return raw, compress(raw, compresslevel=9, mtime=0)


# ---------------------------------------------------------------- previews and original assets

CELL, MARGIN = 14, 20
EMPTY_TINT, CLEAR_TINT, KEEP_TINT, ENVELOPE_TINT = "#eeeaf0", "#dcefdc", "#d9e3f3", "#f7e7b4"


def colour(state):
    return BLOCKS[parse_state(state)[0]][2]


def glyph(root, state, left, top):
    """Small overlays that make block states readable in the plan sheet."""
    block, properties = parse_state(state)
    values = dict(properties)
    block_kind = BLOCKS[block][0]
    mid = CELL // 2
    attrs = {"stroke": "#1f1d24", "stroke-width": "1.5", "fill": "none"}
    if block_kind == "rail":
        if values["shape"] == "north_south":
            lines = [(left + 4, top + 1, left + 4, top + CELL - 2), (left + CELL - 5, top + 1, left + CELL - 5, top + CELL - 2)]
        else:
            lines = [(left + 1, top + 4, left + CELL - 2, top + 4), (left + 1, top + CELL - 5, left + CELL - 2, top + CELL - 5)]
        for x1, y1, x2, y2 in lines:
            ElementTree.SubElement(root, "line", {"x1": str(x1), "y1": str(y1), "x2": str(x2), "y2": str(y2), **attrs})
    elif block_kind == "stairs":
        dx, dy = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}[values["facing"]]
        tip = (left + mid + dx * 4, top + mid + dy * 4)
        tail = (left + mid - dx * 4, top + mid - dy * 4)
        ElementTree.SubElement(root, "line", {"x1": str(tail[0]), "y1": str(tail[1]), "x2": str(tip[0]), "y2": str(tip[1]), **attrs})
        ElementTree.SubElement(root, "circle", {"cx": str(tip[0]), "cy": str(tip[1]), "r": "1.6", "fill": "#1f1d24"})
    elif block_kind == "slab":
        offset = CELL // 2 if values["type"] == "bottom" else 0
        ElementTree.SubElement(root, "rect", {"x": str(left), "y": str(top + offset), "width": str(CELL - 1),
                                              "height": str(CELL // 2 - 1), "fill": "#ffffff", "fill-opacity": "0.35"})
    elif block_kind in ("lantern", "chain"):
        ElementTree.SubElement(root, "circle", {"cx": str(left + mid), "cy": str(top + mid), "r": "3" if block_kind == "lantern" else "1.5",
                                                "fill": "#fff3c4" if block_kind == "lantern" else "#c7cad3"})
    elif "axis" in values:
        ElementTree.SubElement(root, "circle", {"cx": str(left + mid), "cy": str(top + mid), "r": "3.5", **attrs})


def preview_svg(plan, size, cells, bill, kept):
    width, height, depth = size
    columns = min(height, 3)
    rows = (height + columns - 1) // columns
    panel_w, panel_h = width * CELL + MARGIN * 2, depth * CELL + 46
    elevation_top = 70 + rows * panel_h
    legend_top = elevation_top + height * CELL + 54
    used = sorted(set(cells.values()))
    sheet_w = max(460, columns * panel_w)
    sheet_h = legend_top + len(used) * 20 + 68 + MARGIN + 20 * (1 + len(plan["stations"]))
    root = ElementTree.Element("svg", {"xmlns": "http://www.w3.org/2000/svg", "viewBox": f"0 0 {sheet_w} {sheet_h}", "role": "img"})
    ElementTree.SubElement(root, "title").text = plan["title"]
    ElementTree.SubElement(root, "desc").text = ("One plan per height with north up, a south elevation and the exact block bill. "
                                                "Hatched cells are fitting positions.")
    ElementTree.SubElement(root, "rect", {"width": "100%", "height": "100%", "fill": "#fcfaf7"})

    def text(x, y, value, font=12):
        node = ElementTree.SubElement(root, "text", {"x": str(x), "y": str(y), "fill": "#282531",
                                                    "font-family": "sans-serif", "font-size": str(font)})
        node.text = value

    def square(x, y, fill, w=CELL - 1, h=CELL - 1):
        ElementTree.SubElement(root, "rect", {"x": str(x), "y": str(y), "width": str(w), "height": str(h), "fill": fill})

    text(MARGIN, 30, f"{plan['title']}  {width}x{height}x{depth}", 20)
    text(MARGIN, 50, f"North up. South approach. Category {plan['category']}, {plan['progression']} progression.")
    fittings = {tuple(station["position"]): station for station in plan["stations"]}
    envelope_cells = {cell for envelope in plan.get("envelopes", []) for cell in box(envelope)}
    clear_cells = {cell for zone in plan["clear_areas"] for cell in box(zone)}
    for y in range(height):
        left = MARGIN + y % columns * panel_w
        top = 64 + y // columns * panel_h
        text(left, top + 14, f"Layer Y{y}")
        for z, x in product(range(depth), range(width)):
            state = cells.get((x, y, z))
            cx, cy = left + x * CELL, top + 22 + z * CELL
            empty = (ENVELOPE_TINT if (x, y, z) in envelope_cells else KEEP_TINT if (x, y, z) in kept
                     else CLEAR_TINT if (x, y, z) in clear_cells else EMPTY_TINT)
            square(cx, cy, colour(state) if state else empty)
            if state:
                glyph(root, state, cx, cy)
            elif (x, y, z) in fittings:
                ElementTree.SubElement(root, "rect", {"x": str(cx + 2), "y": str(cy + 2), "width": str(CELL - 5),
                                                      "height": str(CELL - 5), "fill": "none", "stroke": "#c0392b",
                                                      "stroke-width": "2"})
    text(MARGIN, elevation_top + 14, "South elevation (nearest block seen from the south)")
    for y, x in product(range(height), range(width)):
        nearest = next((cells[(x, y, z)] for z in reversed(range(depth)) if (x, y, z) in cells), None)
        square(MARGIN + x * CELL, elevation_top + 22 + (height - 1 - y) * CELL, colour(nearest) if nearest else "#eeeaf0")
    for number, state in enumerate(used):
        top = legend_top + number * 20
        square(MARGIN, top, colour(state), 14, 14)
        text(MARGIN + 22, top + 12, f"{bill_count(cells, state)} x {state.split(':', 1)[1]}")
    top = legend_top + len(used) * 20
    for number, (tint, label) in enumerate(((CLEAR_TINT, "cleared walkway or gauge"),
                                            (KEEP_TINT, "placeholder: never cleared or rebuilt"),
                                            (ENVELOPE_TINT, "owner-built multiblock envelope (placeholder)"))):
        square(MARGIN, top + number * 18, tint, 14, 14)
        text(MARGIN + 22, top + 12 + number * 18, label, 11)
    top += 68
    text(MARGIN, top, "Fittings (supplied and validated by the owner):" if plan["stations"] else "No fittings.")
    for number, station in enumerate(plan["stations"], 1):
        text(MARGIN, top + number * 20, f"{station['name']}: {station['item']} at {tuple(station['position'])}")
    ElementTree.indent(root, space="  ")
    return ElementTree.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"


def bill_count(cells, state):
    return sum(1 for value in cells.values() if value == state)


def png(width, height, pixel):
    def chunk(kind_bytes, value):
        return pack(">I", len(value)) + kind_bytes + value + pack(">I", crc32(kind_bytes + value))
    data = b"".join(b"\x00" + b"".join(bytes(pixel(x, y)) for x in range(width)) for y in range(height))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">2I5B", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", deflate(data, 9)) + chunk(b"IEND", b""))


def rgb(hex_colour):
    return tuple(int(hex_colour[index:index + 2], 16) for index in (1, 3, 5))


THUMBNAIL_CUT = 2   # Architectural floor-plan cut: walls, pads, tracks and posts show; roofs are removed.


def thumbnail_png(size, cells):
    """Floor plan cut at Y2, 4 pixels per block: highest block at or below the cut, lighter when higher."""
    width, height, depth = size
    scale = 4
    cut = min(THUMBNAIL_CUT, height - 1)

    def pixel(px, py):
        x, z = px // scale, py // scale
        top = next(((y, cells[(x, y, z)]) for y in reversed(range(cut + 1)) if (x, y, z) in cells), None)
        if top is None:
            return (238, 234, 240)
        y, state = top
        shade = 0.7 + 0.3 * y / max(cut, 1)
        return tuple(int(channel * shade) for channel in rgb(colour(state)))
    return png(width * scale, depth * scale, pixel)


def icon_png():
    """Original 32x32 pack icon: a gear-toothed ring, a platform stripe and a lantern on a deep blue field."""
    def pixel(x, y):
        if not (2 <= x < 30 and 2 <= y < 30):
            return (24, 30, 44)
        d2 = (x - 15.5) ** 2 + (y - 13.5) ** 2
        if 20 <= d2 <= 52:
            return (231, 184, 61) if (x + y) % 5 else (111, 90, 60)
        if d2 < 20:
            return (242, 180, 80) if d2 < 7 else (64, 56, 66)
        if y >= 23:
            return (79, 84, 88) if (x // 3) % 2 else (190, 187, 196)
        return (47, 62, 86)
    return png(32, 32, pixel)


# ---------------------------------------------------------------- catalog assembly

def envelope_summary(envelope, stations):
    spans = [upper - lower + 1 for lower, upper in zip(envelope["min"], envelope["max"], strict=True)]
    interior = 1
    for span in spans:
        interior *= span - 2
    volume = spans[0] * spans[1] * spans[2]
    fitted = sum(1 for station in stations if station.get("envelope") == envelope["name"])
    return {**envelope, "size_xyz": spans, "shell_positions": volume - interior, "interior_positions": interior,
            "marked_shell_fittings": fitted, "remaining_shell_positions": volume - interior - fitted}


def generate():
    plans, files, records = [], {}, []
    meta = {"name": PACK_NAME, "icon": "icon.png", "authors": ["ATM10 Expanded"],
            "desc": "Original storage annex, smelter hall, reactor plant room and survey office sectors with reserved owner equipment space.",
            "mods": ["structurize", "minecolonies"], "version": 1, "pack-format": 1}
    files[f"{PACK}/pack.json"] = json_bytes(meta)
    files[f"{PACK}/icon.png"] = icon_png()
    pages = [{"type": "patchouli:text", "title": "Colony Equipment Sectors", "text":
              "Original storage annex, smelter hall, reactor plant room and survey office modules with reserved owner equipment space. Choose one in the Create Schematic Table or the "
              "Structurize Build Tool under ATM10 Expanded Colony Equipment Sectors. Each module fits in one chunk span with a fixed material budget. "
              "Builders consume the listed ordinary blocks."},
             {"type": "patchouli:text", "title": "Placeholders and Repair", "text":
              "Fittings, reactor envelopes and equipment space are Placeholders that a Builder never clears, rebuilds "
              "or charges for. Placing the same design at the same anchor and rotation restores the shell at the "
              "normal block price. It also clears other open cells and resets changed shell blocks, so keep additions "
              "in placeholder space. Plans hold no items, energy or fluids."}]
    for identifier in LAYOUTS:
        plan, size, cells = read_plan(identifier)
        check_plan(plan, size, cells)
        plans.append((plan, size, cells))
        bill = Counter(parse_state(state)[0] for state in cells.values())
        width, height, depth = size
        decoded, create = create_schematic(size, cells)
        kept = placeholder_cells(plan, cells)
        native_raw, native = structurize_blueprint(identifier, size, cells, kept)
        for raw, packed in ((decoded, create), (native_raw, native)):
            require(len(raw) <= MAX_DECODED and len(packed) <= MAX_COMPRESSED and len(raw) <= len(packed) * MAX_RATIO,
                    f"Native file outside the reviewed envelope: {identifier}")
        paths = {"create": f"schematics/atmx_{identifier}.nbt",
                 "structurize": f"{PACK}/decorations/{plan['category']}/{identifier}.blueprint",
                 "preview": f"previews/{identifier}.svg", "thumbnail": f"previews/{identifier}.png"}
        files[paths["create"]] = create
        files[paths["structurize"]] = native
        files[paths["preview"]] = preview_svg(plan, size, cells, bill, kept)
        files[paths["thumbnail"]] = thumbnail_png(size, cells)
        stateful = sum(1 for state in cells.values() if "[" in state)
        records.append({
            "id": identifier, "title": plan["title"], "category": plan["category"], "progression": plan["progression"],
            "size_xyz": list(size), "primary_offset_xyz": [0, 0, 0], "approach": plan["approach"],
            "source": f"development/experiments/claude-lead216-city01/layouts/{identifier}.plan.json",
            "materials": dict(sorted(bill.items())), "block_count": len(cells), "budget": plan["budget"], "stateful_blocks": stateful,
            "air_cells": width * height * depth - len(cells) - len(kept), "placeholder_cells": len(kept),
            "block_entities": 0, "entities": 0, "fluids": 0, "keep_volumes": plan["keep_volumes"],
            "joins": plan["joins"], "envelopes": [envelope_summary(envelope, plan["stations"]) for envelope in plan.get("envelopes", [])],
            "stations": plan["stations"],
            "clear_areas": plan["clear_areas"], "detail": plan["detail"], "setup": plan["setup"],
            "construction": ["Create Schematicannon", "Structurize Build Tool decoration", "MineColonies Builder", "manual"],
            "tested": {"detached_native_readback": True, "live_placement": False, "live_builder_consumption": False},
            "decoded_bytes": {"create": len(decoded), "structurize": len(native_raw)}, **paths,
        })
        fittings = "$(br)".join(f"{station['name']}: {station['item'].split(':', 1)[1].replace('_', ' ')} "
                                f"({', '.join(map(str, station['position']))})" for station in plan["stations"])
        materials = ", ".join(f"{count} {name.split(':', 1)[1].replace('_', ' ')}" for name, count in sorted(bill.items()))
        pages.append({"type": "patchouli:text", "title": plan["title"], "text":
                      f"{width}x{height}x{depth}, {plan['progression']} stage.$(br2){plan['setup']}"})
        pages.append({"type": "patchouli:text", "title": "Block Bill", "text": f"{materials}."})
        if plan["stations"]:
            pages.append({"type": "patchouli:text", "title": "Fittings", "text": fittings})
    # Field Manual text pages in this book stay readable up to about 400 characters (workshop guide precedent).
    require(all(len(page["text"]) <= MAX_PAGE_TEXT for page in pages), "Split an overlong Field Manual page")
    originals = [decode_original(name) for name in ORIGINALS]
    joins = check_joins([*plans, *originals])
    files[GUIDE] = json_bytes({"name": "Colony Equipment Sectors", "icon": "minecraft:smooth_stone_slab", "category": GUIDE_CATEGORY,
                               "pages": pages})
    released = {path: raw for path, raw in files.items() if not path.startswith("previews/")}
    files[INDEX] = json_bytes({"catalog": PACK_NAME, "format": 1, "minecraft": "1.21.1", "layout_count": len(records),
                               "assets": records, "join_profiles": joins,
                               "file_sha256": {path: digest(raw) for path, raw in sorted(released.items())}})
    for key in ("create", "structurize"):
        require(len({digest(files[record[key]]) for record in records}) == len(records), "Duplicate native output")
    return files, plans, records, joins


# ---------------------------------------------------------------- exact baseline and fittings

ORIGINALS = ("road_carriageway_segment", "road_crossroads_junction", "rail_double_track_segment", "rail_halt_platform",
             "port_quay_berth", "factory_bay_module", "factory_gable_end")


def decode_original(identifier):
    """Read an existing Integrated.215 infrastructure plan so shared join profiles are checked against it."""
    path = ROOT / "development/experiments/claude-wave-construction/layouts" / f"{identifier}.plan.json"
    plan = json.loads(path.read_bytes())
    return (plan, *decode_plan(plan))


def jar(name):
    path = MODS / name
    require(file_hash(path) == PROVIDERS[name], f"Pinned provider changed: {name}")
    return path


def fitting_assets(records):
    found = {}
    for record in records:
        for station in record["stations"]:
            namespace, name = station["item"].split(":", 1)
            if namespace == "minecraft":
                continue
            with ZipFile(jar(FITTING_JARS[namespace])) as archive:
                for member in (f"assets/{namespace}/blockstates/{name}.json", f"assets/{namespace}/models/item/{name}.json"):
                    found[station["item"] + " " + member.split("/")[2]] = digest(archive.read(member))
    return found


def profile_proof(files):
    receipt = json.loads((ROOT / BASELINE).read_bytes())
    directory = ROOT / receipt["archive_directory"]
    for name, pin in receipt["archive_sha256"].items():
        require(file_hash(directory / name) == pin, f"Integrated.215 archive changed: {name}")
    with ZipFile(directory / "ATM10-Expanded-Server.zip") as server, ZipFile(directory / "ATM10-Expanded-Client.zip") as client:
        raw = server.read("release-lock.json")
        require(raw == client.read("overrides/atm10-expanded/release-lock.json") and digest(raw) == receipt["shared_lock_sha256"],
                "Shared lock differs between sides")
        lock = json.loads(raw)
    jars = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    jars.update({row["filename"]: row["sha256"] for row in lock["additions"] if row.get("filename")})
    for name, pin in PROVIDERS.items():
        require(jars.get(name) == pin, f"Integrated.215 does not lock {name} at the reviewed hash")
    taken = lock["overlay_sha256"].keys() | lock["server_overlay_sha256"].keys()
    collisions = sorted(path for path in files if path in taken or path.startswith(PACK + "/") and
                        any(other.startswith(PACK + "/") for other in taken))
    require(not collisions, f"Overlay paths already used in Integrated.215: {collisions}")
    category = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/categories/operations.json"
    require(category in lock["overlay_sha256"], "Field Manual operations category missing from Integrated.215")
    require(lock["development_candidate"]["parent"] == PARENT, "Integrated.215 parent changed")
    require("field-manual" in lock["development_candidate"]["components"], "Field Manual component missing")
    return {"version": receipt["version"], "archive_sha256": receipt["archive_sha256"],
            "shared_lock_sha256": receipt["shared_lock_sha256"], "providers_locked": sorted(PROVIDERS),
            "overlay_collisions": collisions}


# ---------------------------------------------------------------- detached native readback

def classpath(work):
    for path, pin in TOOLCHAIN.items():
        require(file_hash(path) == pin, f"Toolchain changed: {path.name}")
    loader = LIBS / "net/neoforged/neoforge/21.1.266"
    prefix = "-DlegacyClassPath="
    line = next(row for row in (loader / "win_args.txt").read_text(encoding="utf-8").splitlines() if row.startswith(prefix))
    entries = [(PROFILE / entry).resolve(strict=True) for entry in line.removeprefix(prefix).split(os.pathsep)]
    require(all(entry.is_relative_to(LIBS) and entry.suffix == ".jar" for entry in entries), "Use workspace-local libraries")
    providers = [jar(name) for name in ("structurize-1.0.839-1.21.1.jar", "blockui-1.0.212-1.21.1-snapshot.jar",
                                        "domum-ornamentum-1.0.237-snapshot-main.jar")]
    return os.pathsep.join(map(str, (work, *TOOLCHAIN, *providers, *entries)))


def run_java(tool, options, work):
    executable = JAVA if tool == "java" else JAVA.with_name(tool + ".exe")
    arguments = work / (tool + ".args")
    arguments.write_text("".join(f'"{str(option).replace(os.sep, "/")}"\n' for option in options), encoding="utf-8")
    run = subprocess.run([executable, "@" + str(arguments)], cwd=work, capture_output=True, text=True, timeout=120)
    require(run.returncode == 0, run.stdout + run.stderr)
    return run.stdout


def native_readback(work, files, plans):
    cp = classpath(work)
    run_java("javac", ["--release", "21", "-proc:none", "-encoding", "UTF-8", "-d", work, "-classpath", cp,
                       HERE / "SectorReadback.java"], work)
    for path, raw in files.items():
        target = work / "tree" / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    arguments = [work / "tree" / PACK / "pack.json", PACK_NAME]
    for plan, size, cells in plans:
        expected = work / f"{plan['id']}.tsv"
        lines = ["\t".join(map(str, size))]
        kept = placeholder_cells(plan, cells)
        lines += ["\t".join((*map(str, cell), PLACEHOLDER if cell in kept else cells.get(cell, AIR)))
                  for cell in product(*(range(span) for span in size))]
        expected.write_text("\n".join(lines) + "\n", encoding="ascii")
        record = f"{PACK}/decorations/{plan['category']}/{plan['id']}.blueprint"
        arguments += [work / "tree" / record, work / "tree" / f"schematics/atmx_{plan['id']}.nbt", expected]
    output = run_java("java", ["-Xmx512m", "-classpath", cp, "SectorReadback", *arguments], work)
    # NeoForge's logger wraps standard output, so keep only the text from "PASS " onward.
    passes = ["PASS " + line.split("PASS ", 1)[1] for line in output.splitlines() if "PASS " in line]
    require(len(passes) == len(plans) + 1, output)
    return passes


# ---------------------------------------------------------------- output

def freeze(path, raw, check):
    require(path.is_relative_to(OUTPUT), "Write only inside the lane output")
    if path.exists():
        require(path.read_bytes() == raw, f"Deterministic output changed: {path.relative_to(OUTPUT)}")
    else:
        require(not check, f"Missing frozen output: {path.relative_to(OUTPUT)}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)


def zip_bytes(work, files):
    path = work / ARCHIVE
    with ZipFile(path, "x") as archive:
        for name, raw in sorted(files.items()):
            item = ZipInfo(name)
            item.compress_type = ZIP_DEFLATED
            archive.writestr(item, raw)
    with ZipFile(path) as archive:
        require(archive.testzip() is None and {name: archive.read(name) for name in archive.namelist()} == files, "Zip readback")
    return path.read_bytes()


def proposal(released):
    """Lead-owned package plan, kept here as a proposal. Sources are the frozen lane build outputs."""
    overlays = [{"source": (OUTPUT / path).relative_to(ROOT).as_posix(), "destination": path, "sha256": digest(raw)}
                for path, raw in sorted(released.items())]
    return {"name": "ATM10 Expanded Colony Equipment Sectors (proposed by claude-lead216-city01)", "parent": PARENT,
            "components": {COMPONENT: {
                "depends_on": ["field-manual"],
                "requires": {"create": "6.0.10", "structurize": "1.0.839-1.21.1",
                             "minecolonies": "1.1.1420-1.21.1-snapshot", "patchouli": "1.21.1-93-NEOFORGE"},
                "overlays": overlays}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="Fail instead of writing when any output is missing")
    parser.add_argument("--skip-native", action="store_true", help="Skip the detached Java readback")
    parser.add_argument("--skip-profile", action="store_true", help="Skip the Integrated.215 archive proof")
    options = parser.parse_args()

    files, plans, records, joins = generate()
    released = {path: raw for path, raw in files.items() if not path.startswith("previews/")}
    baseline = None if options.skip_profile else profile_proof(released)
    fittings = fitting_assets(records)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="sectors-", dir=OUTPUT.parent) as folder:
        work = Path(folder)
        readback = [] if options.skip_native else native_readback(work, files, plans)
        archive = zip_bytes(work, released)
    for path, raw in files.items():
        freeze(OUTPUT / path, raw, options.check)
    freeze(OUTPUT / ARCHIVE, archive, options.check)
    sources = ["build.py", "SectorReadback.java", *(f"layouts/{key}.plan.json" for key in LAYOUTS)]
    report = {
        "requirements": ["CITY-01", "ASSET-01"],
        "baseline": baseline, "native_providers": PROVIDERS,
        "toolchain_sha256": {path.name: pin for path, pin in TOOLCHAIN.items()},
        "fitting_assets_sha256": fittings, "join_profiles": joins,
        "source_sha256": {name: file_hash(HERE / name) for name in sources},
        "overlay_sha256": {name: digest(raw) for name, raw in sorted(released.items())},
        "preview_sha256": {name: digest(raw) for name, raw in sorted(files.items()) if name.startswith("previews/")},
        "bills": {record["id"]: record["materials"] for record in records},
        "native_readback": readback, "minecraft_launched": False,
        "artifact": ARCHIVE, "artifact_sha256": digest(archive),
    }
    if not (options.skip_native or options.skip_profile):
        freeze(OUTPUT / "verification.json", json_bytes(report), options.check)
        plan_bytes = json_bytes(proposal(released))
        if PROPOSAL.exists():
            require(PROPOSAL.read_bytes() == plan_bytes, "The proposed package plan is stale; delete it to regenerate")
        else:
            PROPOSAL.parent.mkdir(exist_ok=True)
            PROPOSAL.write_bytes(plan_bytes)
    print(f"{len(records)} sectors, {len(joins)} join profiles, {len(readback)} native PASS lines")
    print(ARCHIVE, report["artifact_sha256"])


if __name__ == "__main__":
    main()
