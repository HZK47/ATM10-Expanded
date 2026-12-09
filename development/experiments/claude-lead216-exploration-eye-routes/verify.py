"""Static verification of the three new eye routes against the Integrated.214 packages.

Run (after build.py): py -3.13 -B development/experiments/claude-lead216-exploration-eye-routes/verify.py
"""
import json, sys, zipfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "development/tools"), str(HERE)]
from build_candidate import load_plan
from build_release import encode_json

PREV = "aca3caaa7992173c4b346e0f976e982c919ad1f5b3c3704fd8ffd5e9f680fb31"
PINS = {"": ("e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b", "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd"),
        "-mobility.1": ("cb815c7bb2c61ea7815d59abd27d72d6505198b109270c371204d558b970ad17", "6a0e7fa3f4f4b880b1f813ea9645446bb981f071eba6839390bca12f5f5e8d29"),
        "-skyfall.1": ("8a6e569e46e525e77ad8e85ff84f96255cb33e384c9f445e78d7067f55f504ee", "6838960e519c1e06c95d342bc8f9918abd1a01fc428d1088e052f1cee37e1963"),
        "-stellar.1": ("df4bd8dea9b81eaf537efcf19d4e8dfcb715df53c3d8e52e459e8ca6dbcdba41", "2c41b2946d1d5998ba23817869246a3caa534f86b5bb069036b2cf308a57dbdc")}
HASH = {"global_loot_modifiers.json": "d0be9b01b6dcc43f7e8438d984f0c28b1c3cc1f1336234c50df92d07f831589b",
        "aether_dungeon_simple_dungeon_eyes.json": "9b1dd485bb78b5900a79d24cb7c76f88e6007a5be86e28cc540bae04235f9729",
        "twilight_druid_hut_witch_pupil.json": "8092d3382f295ae629e4cd6a6ebc5f494d408ab3942fbc480f4421deac174af1",
        "undergarden_depleted_mine_lost_eye.json": "639aa832a9c9f7ce1519117eb41d262e42fbdcf67b5c1c91a50c0da275dfc357"}
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
JARS = {"aether": MODS / "aether-1.21.1-1.5.10-neoforge.jar", "twilightforest": MODS / "twilightforest-1.21.1-4.8.3345-universal.jar",
        "undergarden": MODS / "The_Undergarden-1.21.1-0.9.6.jar"}
ENDREM = ROOT / "downloads/candidates/endrem-neoforge-1.21.1-6.3.0.jar"
ENDREM_SHA = "666898b9cb494b9806bb05fdd03e948c0bb2e500ea8da3922c2dd8a824d9dafe"
PACK = "overlay/config/openloader/packs/atmx_end_exploration/data/"
fail = []


def check(ok, text):
    print(("PASS " if ok else "FAIL ") + text)
    if not ok:
        fail.append(text)


def sh(b):
    return sha256(b).hexdigest()


ov = ROOT / "testing/claude-lead216-exploration/overlay/config/openloader/packs/atmx_end_exploration/data"
files = {"global_loot_modifiers.json": ov / "neoforge/loot_modifiers/global_loot_modifiers.json"}
for name in list(HASH)[1:]:
    files[name] = ov / "atm10expanded/loot_modifiers/dimensional_eye_routes" / name
check(all(sh(files[n].read_bytes()) == h for n, h in HASH.items()), "generated overlay files match pins")
check(sh(ENDREM.read_bytes()) == ENDREM_SHA, "End Remastered 6.3.0 provider hash")
base = load_plan("integrated-development-candidate-214")["components"]["end-progression"]
check(sh(encode_json(base)) == PREV, "214 end-progression definition hash equals previous_sha256")

er = zipfile.ZipFile(ENDREM)
mods = {n: json.loads(files[n].read_bytes()) for n in HASH if n != "global_loot_modifiers.json"}
expect = {"undergarden_depleted_mine_lost_eye.json": ("endrem:lost_eye", 20), "twilight_druid_hut_witch_pupil.json": ("endrem:witch_pupil", 10),
          "aether_dungeon_simple_dungeon_eyes.json": None}
for name, m in mods.items():
    ns, path = m["table"].split(":")
    pool = json.loads(er.read(f"data/{ns}/loot_table/{path}.json"))["pools"]
    items = [(e.get("name"), e["weight"]) for e in pool[0]["entries"] if e.get("name")]
    check(len(pool) == 1 and pool[0]["rolls"] == 1, f"{name}: publisher pool {m['table']} is one roll: {items}")
    if expect[name]:
        check(items == [expect[name]], f"{name}: pool item and rate {expect[name]}")
    else:
        check(items == [("endrem:old_eye", 2.5), ("endrem:lost_eye", 2.5)], f"{name}: simple_dungeon pool 2.5% Old or Lost Eye")
    conds = m["conditions"]
    dim = conds[1]["predicate"]["dimension"]
    table_ids = [conds[0]["loot_table_id"]] if conds[0]["condition"] == "neoforge:loot_table_id" else [t["loot_table_id"] for t in conds[0]["terms"]]
    mod = [c["modid"] for c in m["neoforge:conditions"]]
    z = zipfile.ZipFile(JARS[mod[1]])
    check(all(f"data/{t.split(':')[0]}/loot_table/{t.split(':')[1]}.json" in z.namelist() for t in table_ids), f"{name}: tables exist in {mod[1]}: {table_ids}")
    check(f"data/{dim.split(':')[0]}/dimension/{dim.split(':')[1]}.json" in z.namelist(), f"{name}: dimension {dim} exists in {mod[1]}")
check(len({json.loads(files[n].read_bytes())['table'] for n in mods}) == 3, "three distinct publisher pools")

idx = json.loads(files["global_loot_modifiers.json"].read_bytes())
check(len(idx["entries"]) == 12 and len(set(idx["entries"])) == 12 and idx["replace"] is False, "index grows 9 to 12, no duplicate, replace false")

targets = {t for m in mods.values() for t in ([m["conditions"][0]["loot_table_id"]] if m["conditions"][0]["condition"] == "neoforge:loot_table_id" else [x["loot_table_id"] for x in m["conditions"][0]["terms"]])}
for suffix, (cs, ss) in PINS.items():
    d = ROOT / "testing/packaged-candidates" / f"0.1.0-dev.integrated.214{suffix}"
    sums = dict(reversed(l.split()) for l in (d / "SHA256SUMS.txt").read_text().splitlines())
    label = f"214{suffix or ' base'}"
    check(sums["ATM10-Expanded-Client.zip"] == cs and sums["ATM10-Expanded-Server.zip"] == ss and sh((d / "ATM10-Expanded-Server.zip").read_bytes()) == ss, f"{label}: archive pins")
    s = zipfile.ZipFile(d / "ATM10-Expanded-Server.zip")
    names = s.namelist()
    index = json.loads(s.read(PACK + "neoforge/loot_modifiers/global_loot_modifiers.json"))
    check(len(index["entries"]) == 9 and not any(r["id"] in str(index["entries"]) for r in []), f"{label}: index has 9 entries")
    check(not [n for n in names if "dimensional_eye_routes/" in n and any(k[:-5] in n for k in mods)], f"{label}: no overlay path collision")
    mods_in_pkg = [n for n in names if "loot_modifiers" in n and n.endswith(".json")]
    clash = [n for n in mods_in_pkg if any(t.encode() in s.read(n) for t in targets)]
    check(not clash, f"{label}: no existing loot modifier targets the new tables {clash}")
    check(sum(1 for n in names if n.endswith("global_loot_modifiers.json")) == 1, f"{label}: exactly one global loot index")

for name in VARIANTS if False else ["proposed-plan.json", "proposed-plan-mobility-1.json", "proposed-plan-skyfall-1.json", "proposed-plan-stellar-1.json"]:
    p = json.loads((HERE / name).read_text())
    r = p["component_replacements"]["end-progression"]
    check(p["parent"]["version"] == "0.1.0-preview.20" and r["previous_sha256"] == PREV and len(r["definition"]["overlays"]) == len(base["overlays"]) + 3, f"{name}: parent pins, previous_sha256, three added overlays")
    srcs = [o for o in r["definition"]["overlays"] if o["source"].startswith("testing/claude-lead216-exploration/")]
    check(len(srcs) == 4 and all(sh((ROOT / o["source"]).read_bytes()) == o["sha256"] for o in srcs), f"{name}: overlay sources match sha256")
print("RESULT", "FAIL" if fail else "PASS", len(fail), "failures")
sys.exit(1 if fail else 0)
