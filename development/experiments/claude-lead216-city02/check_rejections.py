"""Prove the validator refuses unsafe or broken edits to the city sector plans.

Run from the workspace root:  py -3.13 -B development/experiments/claude-lead216-city02/check_rejections.py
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
    originals = [BUILD["decode_original"](name) for name in BUILD["ORIGINALS"]]
    BUILD["check_joins"]([validate(data), *others, *originals])


CASES = [
    ("chest carries an inventory", "city_road_bus_stop",
     lambda d: set_symbol(d, "S", "minecraft:chest[facing=north,type=single,waterlogged=false]"), validate, "allowlist"),
    ("gravel falls", "city_road_t_junction",
     lambda d: set_symbol(d, "C", "minecraft:gravel"), validate, "allowlist"),
    ("water is a fluid", "city_rail_terminus_buffer",
     lambda d: set_symbol(d, "a", "minecraft:water[level=0]"), validate, "allowlist"),
    ("waterlogged rail", "city_rail_terminus_buffer",
     lambda d: set_symbol(d, "R", "minecraft:rail[shape=north_south,waterlogged=true]"), validate, "Property value"),
    ("ascending rail shape", "city_rail_terminus_buffer",
     lambda d: set_symbol(d, "R", "minecraft:rail[shape=ascending_north,waterlogged=false]"), validate, "Property value"),
    ("incomplete stair state", "city_factory_mezzanine_bay",
     lambda d: set_symbol(d, "n", "minecraft:stone_brick_stairs[facing=north,half=bottom]"), validate, "Write every property once"),
    ("curved stair shape", "city_factory_mezzanine_bay",
     lambda d: set_symbol(d, "n", "minecraft:stone_brick_stairs[facing=north,half=bottom,shape=outer_left,waterlogged=false]"), validate, "Property value"),
    ("unsorted properties", "city_road_bus_stop",
     lambda d: set_symbol(d, "w", "minecraft:stone_brick_stairs[half=bottom,facing=west,shape=straight,waterlogged=false]"), validate, "name order"),
    ("double slab doubles the bill", "city_road_bus_stop",
     lambda d: set_symbol(d, "~", "minecraft:spruce_slab[type=double,waterlogged=false]"), validate, "Property value"),
    ("rail over a slab", "city_rail_terminus_buffer",
     lambda d: put(d, 2, 2, 5, "R"), validate, "Rail needs a full block"),
    ("unsupported hanging lantern", "city_road_bus_stop",
     lambda d: put(d, 9, 4, 7, "."), validate, "Hanging lantern"),
    ("floating standing lantern", "city_road_t_junction",
     lambda d: put(d, 1, 3, 1, "."), validate, "Standing lantern"),
    ("stair corner", "city_factory_mezzanine_bay",
     lambda d: put(d, 5, 1, 12, "n"), validate, "Stairs would change shape"),
    ("blocked track gauge", "city_rail_terminus_buffer",
     lambda d: put(d, 3, 2, 5, "S"), validate, "Clear area"),
    ("blocked aisle", "city_factory_mezzanine_bay",
     lambda d: put(d, 7, 2, 7, "S"), validate, "Clear area"),
    ("blocked junction box", "city_road_t_junction",
     lambda d: put(d, 5, 1, 5, "S"), validate, "Clear area"),
    ("blocked south approach", "city_factory_mezzanine_bay",
     lambda d: put(d, 8, 1, 15, "S"), validate, "south approach"),
    ("hole in the floor", "city_road_bus_stop",
     lambda d: put(d, 3, 0, 3, "."), validate, "full floor"),
    ("oversized footprint", "city_factory_mezzanine_bay",
     lambda d: [layer.update(rows=[row + row[-1] for row in layer["rows"]]) for layer in d["layers"]] and d, validate,
     "Footprint too large"),
    ("road edge that no longer matches the original carriageway", "city_road_bus_stop",
     lambda d: put(d, 5, 0, 0, "Y"), case_joins, "Join profile two_lane_road"),
    ("rail edge that no longer matches the original track", "city_rail_terminus_buffer",
     lambda d: put(d, 3, 1, 0, "-"), case_joins, "Join profile double_track"),
    ("factory floor that no longer matches", "city_factory_mezzanine_bay",
     lambda d: put(d, 0, 0, 0, "A"), case_joins, "Join profile factory_floor"),
    ("unreviewed category", "city_road_bus_stop",
     lambda d: d.update(category="civic") or d, validate, "Category or stage"),
    ("unused palette symbol", "city_road_t_junction",
     lambda d: d["palette"].update({"Q": "minecraft:glass"}) or d, validate, "unused palette"),
    ("path-like identifier", "city_road_t_junction",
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
