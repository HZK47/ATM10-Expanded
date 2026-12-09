"""Prove the plan validator refuses unsafe or broken sector edits.

Run from the workspace root:  py -3.13 -B development/experiments/claude-wave-construction/check_rejections.py
Each case changes one valid plan in memory and must fail with the named reason. Nothing is written.
"""
from copy import deepcopy
import json
from pathlib import Path
from runpy import run_path

HERE = Path(__file__).resolve().parent
BUILD = run_path(str(HERE / "build.py"))


def plan(identifier):
    return json.loads((HERE / "layouts" / f"{identifier}.plan.json").read_bytes())


def set_symbol(data, symbol, state):
    data["palette"][symbol] = state
    return data


def put(data, x, y, z, symbol):
    row = data["layers"][y]["rows"][z]
    data["layers"][y]["rows"][z] = row[:x] + symbol + row[x + 1:]
    return data


def validate(data):
    size, cells = BUILD["decode_plan"](data)
    BUILD["check_plan"](data, size, cells)
    return data, size, cells


def case_joins(data):
    others = [validate(plan(name)) for name in BUILD["LAYOUTS"] if name != data["id"]]
    BUILD["check_joins"]([validate(data), *others])


CASES = [
    ("chest carries an inventory", "road_carriageway_segment",
     lambda d: set_symbol(d, "S", "minecraft:chest[facing=north,type=single,waterlogged=false]"), validate, "allowlist"),
    ("barrel carries an inventory", "road_carriageway_segment",
     lambda d: set_symbol(d, "S", "minecraft:barrel[facing=up,open=false]"), validate, "allowlist"),
    ("iron block is a valuable", "factory_bay_module",
     lambda d: set_symbol(d, "A", "minecraft:iron_block"), validate, "allowlist"),
    ("water is a fluid", "port_quay_berth",
     lambda d: set_symbol(d, "P", "minecraft:water[level=0]"), validate, "allowlist"),
    ("gravel falls", "rail_double_track_segment",
     lambda d: set_symbol(d, "a", "minecraft:gravel"), validate, "allowlist"),
    ("waterlogged rail", "rail_double_track_segment",
     lambda d: set_symbol(d, "R", "minecraft:rail[shape=north_south,waterlogged=true]"), validate, "Property value"),
    ("ascending rail shape", "rail_double_track_segment",
     lambda d: set_symbol(d, "R", "minecraft:rail[shape=ascending_north,waterlogged=false]"), validate, "Property value"),
    ("incomplete state", "rail_double_track_segment",
     lambda d: set_symbol(d, "R", "minecraft:rail[shape=north_south]"), validate, "Write every property once"),
    ("unsorted properties", "rail_double_track_segment",
     lambda d: set_symbol(d, "R", "minecraft:rail[waterlogged=false,shape=north_south]"), validate, "name order"),
    ("double slab doubles the bill", "road_carriageway_segment",
     lambda d: set_symbol(d, "_", "minecraft:smooth_stone_slab[type=double,waterlogged=false]"), validate, "Property value"),
    ("rail over a slab", "rail_double_track_segment",
     lambda d: put(d, 2, 2, 5, "R"), validate, "Rail needs a full block"),
    ("rail over air", "rail_double_track_segment",
     lambda d: put(d, 5, 2, 5, "R"), validate, "Rail needs a full block"),
    ("unsupported hanging lantern", "fission_containment_hall",
     lambda d: put(d, 3, 7, 3, "."), validate, "Hanging lantern"),
    ("floating standing lantern", "road_carriageway_segment",
     lambda d: put(d, 0, 3, 4, "."), validate, "Standing lantern"),
    ("stair corner", "rail_halt_platform",
     lambda d: put(d, 0, 1, 2, "u"), validate, "Stairs would change shape"),
    ("blocked platform walk", "rail_halt_platform",
     lambda d: put(d, 1, 2, 7, "S"), validate, "Clear area"),
    ("blocked south approach", "factory_bay_module",
     lambda d: put(d, 8, 1, 15, "A"), validate, "south approach"),
    ("hole in the floor", "factory_bay_module",
     lambda d: put(d, 3, 0, 3, "."), validate, "full floor"),
    ("oversized footprint", "factory_bay_module",
     lambda d: [layer.update(rows=[row + row[-1] for row in layer["rows"]]) for layer in d["layers"]] and d, validate,
     "Footprint too large"),
    ("reactor envelope below the native minimum", "fission_containment_hall",
     lambda d: d["envelopes"][0].update(max=[6, 5, 8]) or d, validate, "Fission bounds"),
    ("port on the casing frame edge", "fission_containment_hall",
     lambda d: d["stations"][0].update(position=[5, 1, 6]) or d, validate, "on a face"),
    ("block inside the reactor envelope", "fission_containment_hall",
     lambda d: put(d, 7, 2, 6, "d"), validate, "Envelope must be clear"),
    ("observer not touching its port", "fission_containment_hall",
     lambda d: d["stations"][4].update(adjacent="West coolant Port") or d, validate, "Adjacency"),
    ("road edge that no longer matches", "road_crossroads_junction",
     lambda d: put(d, 5, 0, 0, "W"), case_joins, "Join profile two_lane_road"),
    ("unused palette symbol", "road_carriageway_segment",
     lambda d: d["palette"].update({"Q": "minecraft:glass"}) or d, validate, "unused palette"),
    ("path-like identifier", "road_carriageway_segment",
     lambda d: d.update(id="../road") or d, validate, "Plan id"),
]


def main():
    results = []
    for name, identifier, mutate, check, reason in CASES:
        data = mutate(deepcopy(plan(identifier)))
        try:
            check(data)
            outcome = "accepted"
        except (ValueError, KeyError) as error:
            outcome = str(error)
        assert reason in outcome, f"{name}: expected {reason!r}, got {outcome!r}"
        results.append((name, "rejected: " + outcome))
    for name, outcome in results:
        print(f"{name}: {outcome}")
    print(f"PASS {sum(1 for _, outcome in results if outcome.startswith('rejected'))} rejections")


if __name__ == "__main__":
    main()
