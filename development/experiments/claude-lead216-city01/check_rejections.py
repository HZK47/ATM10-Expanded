"""Prove the validator refuses unsafe or broken edits to the colony equipment sector plans.

Run from the workspace root:  py -3.13 -B development/experiments/claude-lead216-city01/check_rejections.py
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


CASES = [
    ("chest carries an inventory in the shell", "city01_builder_storage_annex",
     lambda d: set_symbol(d, "S", "minecraft:chest[facing=north,type=single,waterlogged=false]"), validate, "allowlist"),
    ("furnace in the shell", "city01_smelter_hall",
     lambda d: set_symbol(d, "S", "minecraft:furnace[facing=north,lit=false]"), validate, "allowlist"),
    ("iron block is a valuable", "city01_reactor_plant_room",
     lambda d: set_symbol(d, "B", "minecraft:iron_block"), validate, "allowlist"),
    ("water is a fluid", "city01_survey_office",
     lambda d: set_symbol(d, "P", "minecraft:water[level=0]"), validate, "allowlist"),
    ("gravel falls", "city01_survey_office",
     lambda d: set_symbol(d, "W", "minecraft:gravel"), validate, "allowlist"),
    ("waterlogged lantern", "city01_smelter_hall",
     lambda d: set_symbol(d, "h", "minecraft:lantern[hanging=true,waterlogged=true]"), validate, "Property value"),
    ("unsupported hanging lantern", "city01_builder_storage_annex",
     lambda d: put(d, 3, 4, 4, "."), validate, "Hanging lantern"),
    ("material budget exceeded by one block", "city01_survey_office",
     lambda d: d["budget"].update(max_blocks=len(set()) + 309) or d, validate, "Material budget exceeded"),
    ("per-material budget exceeded", "city01_smelter_hall",
     lambda d: d["budget"]["max_per_block"].update({"minecraft:deepslate_tiles": 100}) or d, validate, "Material budget exceeded for"),
    ("budget with an unknown field", "city01_smelter_hall",
     lambda d: d["budget"].update(max_items=5) or d, validate, "Budget shape"),
    ("block on a fitting pad cell", "city01_smelter_hall",
     lambda d: put(d, 2, 1, 2, "S"), validate, "Station cell must be clear"),
    ("fitting pad is the wrong block", "city01_builder_storage_annex",
     lambda d: put(d, 2, 0, 2, "A"), validate, "Station pad"),
    ("fittings no longer adjacent", "city01_smelter_hall",
     lambda d: d["stations"][1].update(adjacent="Anvil") or d, validate, "Adjacency"),
    ("fitting outside the plan", "city01_reactor_plant_room",
     lambda d: d["stations"][0].update(position=[2, 1, 40]) or d, validate, "Station cell must be clear"),
    ("keep volume outside the plan", "city01_survey_office",
     lambda d: d["keep_volumes"][0].update(max=[8, 3, 40]) or d, validate, "Keep volume"),
    ("blocked work lane", "city01_builder_storage_annex",
     lambda d: put(d, 5, 2, 6, "S"), validate, "Clear area"),
    ("wrong lane floor", "city01_smelter_hall",
     lambda d: put(d, 3, 0, 6, "d"), validate, "Floor"),
    ("blocked south approach", "city01_reactor_plant_room",
     lambda d: put(d, 6, 1, 9, "S"), validate, "south approach"),
    ("hole in the floor", "city01_survey_office",
     lambda d: put(d, 3, 0, 3, "."), validate, "full floor"),
    ("oversized footprint", "city01_smelter_hall",
     lambda d: [layer.update(rows=[row + row[-1] * 6 for row in layer["rows"]]) for layer in d["layers"]] and d, validate,
     "Footprint too large"),
    ("unreviewed category", "city01_survey_office",
     lambda d: d.update(category="roads") or d, validate, "Category or stage"),
    ("unreviewed multiblock envelope", "city01_reactor_plant_room",
     lambda d: d.update(envelopes=[{"kind": "mekanism_turbine", "name": "T", "min": [1, 1, 1], "max": [3, 3, 3], "floor": "minecraft:yellow_concrete"}]) or d,
     validate, "Only Mekanism Fission"),
    ("unused palette symbol", "city01_survey_office",
     lambda d: d["palette"].update({"Q": "minecraft:cobblestone"}) or d, validate, "unused palette"),
    ("path-like identifier", "city01_survey_office",
     lambda d: d.update(id="../office") or d, validate, "Plan id"),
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
