"""Generate three more dimension-scoped End Remastered eye routes and the end-progression replacement proposals on Integrated.214.

Run: py -3.13 -B development/experiments/claude-lead216-exploration-eye-routes/build.py
Only the existing end-progression component is replaced; its single global loot index gains three entries.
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

PREV = "aca3caaa7992173c4b346e0f976e982c919ad1f5b3c3704fd8ffd5e9f680fb31"  # sha256(encode_json(214 end-progression)), same in all four variants
PACK = "config/openloader/packs/atmx_end_exploration"
GLM = f"{PACK}/data/neoforge/loot_modifiers/global_loot_modifiers.json"
MOD = f"{PACK}/data/atm10expanded/loot_modifiers/dimensional_eye_routes/"
OUT = ROOT / "testing/claude-lead216-exploration/overlay"
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
VARIANTS = {"": "proposed-plan.json", "-mobility-1": "proposed-plan-mobility-1.json",
            "-skyfall-1": "proposed-plan-skyfall-1.json", "-stellar-1": "proposed-plan-stellar-1.json"}
ROUTES = [
    {"id": "undergarden_depleted_mine_lost_eye", "mods": ["endrem", "undergarden"],
     "tables": ["undergarden:chests/depleted_mine/normal", "undergarden:chests/depleted_mine/mound"],
     "dimension": "undergarden:undergarden", "pool": "endrem:minecraft/chests/abandoned_mineshaft"},
    {"id": "twilight_druid_hut_witch_pupil", "mods": ["endrem", "twilightforest"],
     "tables": ["twilightforest:chests/basement"],
     "dimension": "twilightforest:twilight_forest", "pool": "endrem:minecraft/entities/witch"},
    {"id": "aether_dungeon_simple_dungeon_eyes", "mods": ["endrem", "aether"],
     "tables": ["aether:chests/dungeon/bronze/bronze_dungeon", "aether:chests/dungeon/silver/silver_dungeon"],
     "dimension": "aether:the_aether", "pool": "endrem:minecraft/chests/simple_dungeon"},
]


def modifier(r):
    ids = [{"condition": "neoforge:loot_table_id", "loot_table_id": t} for t in r["tables"]]
    return {
        "neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": m} for m in r["mods"]],
        "type": "neoforge:add_table",
        "conditions": [ids[0] if len(ids) == 1 else {"condition": "minecraft:any_of", "terms": ids},
                       {"condition": "minecraft:location_check", "predicate": {"dimension": r["dimension"]}}],
        "table": r["pool"],
    }


def main():
    old = load_plan("integrated-development-candidate-214")["components"]["end-progression"]
    assert sha256(encode_json(old)).hexdigest() == PREV, "214 end-progression changed"
    index_entry = next(o for o in old["overlays"] if o["destination"] == GLM)
    index = json.loads((ROOT / index_entry["source"]).read_bytes())
    files = {}
    for r in ROUTES:
        entry = f"atm10expanded:dimensional_eye_routes/{r['id']}"
        assert entry not in index["entries"]
        index["entries"].append(entry)
        files[f"{MOD}{r['id']}.json"] = encode_json(modifier(r))
    files[GLM] = encode_json(index)
    for rel, data in files.items():
        path = OUT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    new = deepcopy(old)
    for o in new["overlays"]:
        if o["destination"] == GLM:
            o["source"] = f"testing/claude-lead216-exploration/overlay/{GLM}"
            o["sha256"] = sha256(files[GLM]).hexdigest()
    for rel, data in files.items():
        if rel != GLM:
            assert all(o["destination"] != rel for o in new["overlays"])
            new["overlays"].append({"source": f"testing/claude-lead216-exploration/overlay/{rel}", "destination": rel,
                                    "sha256": sha256(data).hexdigest()})
    for suffix, name in VARIANTS.items():
        plan = {"name": f"ATM10 Expanded three more dimensional eye routes (proposed, 214{suffix or ' base'})",
                "parent": PARENT, "plans": ["integrated-development-candidate-214" + suffix],
                "component_replacements": {"end-progression": {"previous_sha256": PREV, "definition": new}}}
        (HERE / name).write_bytes(encode_json(plan))
    for rel, data in sorted(files.items()):
        print(rel.rsplit("/", 1)[-1], sha256(data).hexdigest())


main()
