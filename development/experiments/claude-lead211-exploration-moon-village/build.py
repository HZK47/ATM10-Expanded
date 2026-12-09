"""Generate the Moon village Black Eye route and the end-progression replacement proposals for Integrated.211.

Run: py -3.13 -B development/experiments/claude-lead211-exploration-moon-village/build.py
Writes overlay files to testing/claude-lead211-exploration/overlay and four proposal plans next to this script.
Only the existing end-progression component is replaced; its existing global loot index gains one entry.
"""
import json, sys
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "development/tools")]
from build_candidate import load_plan
from build_release import encode_json

PREV = "75f58e160d76a69dbfc990a3785f0a4009209b80ebca81b85a41b194440b35ea"  # sha256(encode_json(211 end-progression)), same in all variants
PACK = "config/openloader/packs/atmx_end_exploration"
GLM = f"{PACK}/data/neoforge/loot_modifiers/global_loot_modifiers.json"
ENTRY = "atm10expanded:dimensional_eye_routes/moon_village_black_eye"
NEWFILE = f"{PACK}/data/atm10expanded/loot_modifiers/dimensional_eye_routes/moon_village_black_eye.json"
OUT = ROOT / "testing/claude-lead211-exploration/overlay"
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
VARIANTS = {"": "proposed-plan.json", "-mobility-1": "proposed-plan-mobility-1.json",
            "-skyfall-1": "proposed-plan-skyfall-1.json", "-stellar-1": "proposed-plan-stellar-1.json"}

modifier = {
    "neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "ad_astra"},
                            {"type": "neoforge:mod_loaded", "modid": "endrem"}],
    "type": "neoforge:add_table",
    "conditions": [
        {"condition": "neoforge:loot_table_id", "loot_table_id": "ad_astra:chests/village/moon/blacksmith"},
        {"condition": "minecraft:location_check", "predicate": {"dimension": "ad_astra:moon"}},
    ],
    "table": "endrem:minecraft/chests/shipwreck_treasure",
}


def main():
    old = load_plan("integrated-development-candidate-211")["components"]["end-progression"]
    assert sha256(encode_json(old)).hexdigest() == PREV, "211 end-progression changed"
    index_entry = next(o for o in old["overlays"] if o["destination"] == GLM)
    index = json.loads((ROOT / index_entry["source"]).read_bytes())
    assert ENTRY not in index["entries"]
    index["entries"].append(ENTRY)
    files = {GLM: encode_json(index), NEWFILE: encode_json(modifier)}
    for rel, data in files.items():
        path = OUT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    new = deepcopy(old)
    for o in new["overlays"]:
        if o["destination"] == GLM:
            o["source"] = f"testing/claude-lead211-exploration/overlay/{GLM}"
            o["sha256"] = sha256(files[GLM]).hexdigest()
    new["overlays"].append({"source": f"testing/claude-lead211-exploration/overlay/{NEWFILE}", "destination": NEWFILE,
                            "sha256": sha256(files[NEWFILE]).hexdigest()})
    for suffix, name in VARIANTS.items():
        plan = {"name": f"ATM10 Expanded Moon village Black Eye route (proposed, 211{suffix or ' base'})",
                "parent": PARENT, "plans": ["integrated-development-candidate-211" + suffix],
                "component_replacements": {"end-progression": {"previous_sha256": PREV, "definition": new}}}
        (HERE / name).write_bytes(encode_json(plan))
    for rel, data in files.items():
        print(rel.rsplit("/", 1)[-1], sha256(data).hexdigest())


main()
