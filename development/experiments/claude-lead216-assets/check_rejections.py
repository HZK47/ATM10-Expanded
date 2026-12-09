"""Prove the validator refuses unsafe or broken edits to the works sector plans.

Run from the workspace root:  py -3.13 -B development/experiments/claude-lead216-assets/check_rejections.py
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


def edit(data, **changes):
    return data["stations"][0].update(changes) or data


CASES = [
    ("chest carries an inventory", "works_quest_hub_kiosk",
     lambda d: set_symbol(d, "S", "minecraft:chest[facing=north,type=single,waterlogged=false]"), validate, "allowlist"),
    ("iron block is a valuable", "works_vault_depot",
     lambda d: set_symbol(d, "A", "minecraft:iron_block"), validate, "allowlist"),
    ("water is a fluid", "works_train_platform",
     lambda d: set_symbol(d, "P", "minecraft:water[level=0]"), validate, "allowlist"),
    ("gravel falls", "works_ore_processing_bay",
     lambda d: set_symbol(d, "a", "minecraft:gravel"), validate, "allowlist"),
    ("waterlogged lantern", "works_fission_control_room",
     lambda d: set_symbol(d, "h", "minecraft:lantern[hanging=true,waterlogged=true]"), validate, "Property value"),
    ("incomplete state", "works_fission_control_room",
     lambda d: set_symbol(d, "h", "minecraft:lantern[hanging=true]"), validate, "Write every property once"),
    ("unsorted properties", "works_train_platform",
     lambda d: set_symbol(d, "n", "minecraft:stone_brick_stairs[half=bottom,facing=north,shape=straight,waterlogged=false]"),
     validate, "name order"),
    ("curved stair shape", "works_train_platform",
     lambda d: set_symbol(d, "n", "minecraft:stone_brick_stairs[facing=north,half=bottom,shape=inner_left,waterlogged=false]"),
     validate, "Property value"),
    ("hanging lantern loses its chain", "works_ore_processing_bay",
     lambda d: put(d, 2, 4, 5, "."), validate, "Hanging lantern"),
    ("hanging lantern loses its canopy", "works_quest_hub_kiosk",
     lambda d: put(d, 4, 4, 2, "."), validate, "Hanging lantern"),
    ("stair corner", "works_train_platform",
     lambda d: put(d, 1, 1, 1, "n"), validate, "Stairs would change shape"),
    ("blocked platform walk", "works_train_platform",
     lambda d: put(d, 2, 2, 5, "L"), validate, "Clear area"),
    ("blocked walkway", "works_ore_processing_bay",
     lambda d: put(d, 6, 2, 7, "S"), validate, "Clear area"),
    ("wrong walkway floor", "works_ore_processing_bay",
     lambda d: put(d, 3, 0, 7, "A"), validate, "Floor"),
    ("blocked south approach", "works_vault_depot",
     lambda d: put(d, 6, 1, 9, "A"), validate, "south approach"),
    ("hole in the floor", "works_fission_control_room",
     lambda d: put(d, 3, 0, 3, "."), validate, "full floor"),
    ("oversized footprint", "works_ore_processing_bay",
     lambda d: [layer.update(rows=[row + row[-1] * 4 for row in layer["rows"]]) for layer in d["layers"]] and d, validate,
     "Footprint too large"),
    ("station pad is the wrong block", "works_ore_processing_bay",
     lambda d: put(d, 2, 0, 2, "A"), validate, "Station pad"),
    ("block placed on a fitting cell", "works_ore_processing_bay",
     lambda d: put(d, 2, 1, 2, "S"), validate, "Station cell must be clear"),
    ("depot no longer touches its fan", "works_ore_processing_bay",
     lambda d: d["stations"][4].update(adjacent="Millstone") or d, validate, "Adjacency"),
    ("unreviewed multiblock envelope", "works_vault_depot",
     lambda d: d.update(envelopes=[{"kind": "create_vault", "name": "Vault", "min": [1, 1, 1], "max": [3, 3, 3], "floor": "minecraft:yellow_concrete"}]) or d,
     validate, "Only Mekanism"),
    ("keep volume outside the plan", "works_fission_control_room",
     lambda d: d["keep_volumes"][0].update(max=[7, 3, 40]) or d, validate, "Keep volume"),
    ("platform edge that no longer matches", "works_train_platform",
     lambda d: put(d, 5, 0, 0, "A"), case_joins, "Join profile station_bed"),
    ("unreviewed category", "works_quest_hub_kiosk",
     lambda d: d.update(category="roads") or d, validate, "Category or stage"),
    ("unused palette symbol", "works_vault_depot",
     lambda d: d["palette"].update({"Q": "minecraft:glass"}) or d, validate, "unused palette"),
    ("path-like identifier", "works_vault_depot",
     lambda d: d.update(id="../depot") or d, validate, "Plan id"),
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
