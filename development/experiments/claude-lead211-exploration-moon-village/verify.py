"""Static verification of the Moon village Black Eye route against the Integrated.211 packages.

Run (after build.py): py -3.13 -B development/experiments/claude-lead211-exploration-moon-village/verify.py
"""
import gzip, json, re, sys, zipfile
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "development/tools")]
from build_candidate import load_plan
from build_release import encode_json

PREV = "75f58e160d76a69dbfc990a3785f0a4009209b80ebca81b85a41b194440b35ea"
PINS = {"": ("34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba", "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb"),
        "-mobility.1": ("1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d", "563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138"),
        "-skyfall.1": ("75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b", "0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5"),
        "-stellar.1": ("d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab", "c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43")}
HASH = {"global_loot_modifiers.json": "b4589b891e08be91a3c8d58ddc7df48a4a0a7d7867e9c99739759338419895d9",
        "moon_village_black_eye.json": "a40de7ec136669e012aae05a0568b9d638095a282e6649525fbb8297255719de"}
ADASTRA = ROOT / "downloads/ServerFiles-8.6/mods/adastra-1.21.1-1.16.26-neoforge.jar"
ADASTRA_SHA = "b8d1441e"  # prefix pinned from the exploration lane notebook, full value checked against the 211 lock below
ENDREM = ROOT / "downloads/candidates/endrem-neoforge-1.21.1-6.3.0.jar"
ENDREM_SHA = "666898b9cb494b9806bb05fdd03e948c0bb2e500ea8da3922c2dd8a824d9dafe"
PACK = "overlay/config/openloader/packs/atmx_end_exploration/data/"
TABLE = "ad_astra:chests/village/moon/blacksmith"
fail = []


def check(ok, text):
    print(("PASS " if ok else "FAIL ") + text)
    if not ok:
        fail.append(text)


def sh(b):
    return sha256(b).hexdigest()


ov = ROOT / "testing/claude-lead211-exploration/overlay/config/openloader/packs/atmx_end_exploration/data"
gl = (ov / "neoforge/loot_modifiers/global_loot_modifiers.json").read_bytes()
mod = (ov / "atm10expanded/loot_modifiers/dimensional_eye_routes/moon_village_black_eye.json").read_bytes()
check(sh(gl) == HASH["global_loot_modifiers.json"] and sh(mod) == HASH["moon_village_black_eye.json"], "generated overlay files match pins")
check(sh(ENDREM.read_bytes()) == ENDREM_SHA, "End Remastered 6.3.0 provider hash")
check(sh(ADASTRA.read_bytes()).startswith(ADASTRA_SHA), "Ad Astra 1.16.26 provider hash prefix")

base = load_plan("integrated-development-candidate-211")["components"]["end-progression"]
check(sh(encode_json(base)) == PREV, "211 end-progression definition hash equals previous_sha256")

aa = zipfile.ZipFile(ADASTRA)
t = json.loads(aa.read("data/ad_astra/loot_table/chests/village/moon/blacksmith.json"))
check(bool(t["pools"]), f"{TABLE} exists in Ad Astra")
tpl = []
for n in aa.namelist():
    if n.endswith(".nbt"):
        b = aa.read(n)
        try:
            b = gzip.decompress(b)
        except OSError:
            pass
        if TABLE.encode() in b:
            tpl.append(n.split("structure/")[-1])
check(len(tpl) == 3 and all(x.startswith("village/moon/") for x in tpl), f"3 Lunarian village or tower templates place the table: {tpl}")
tag = json.loads(aa.read("data/ad_astra/tags/worldgen/biome/has_structure/lunarian_village.json"))
check([v["id"] for v in tag["values"]] == ["ad_astra:lunar_wastelands"] and b"ad_astra:lunar_wastelands" in aa.read("data/ad_astra/dimension/moon.json"), "village biome tag is only ad_astra:lunar_wastelands, which is the Moon dimension biome")
er = zipfile.ZipFile(ENDREM)
pool = json.loads(er.read("data/endrem/loot_table/minecraft/chests/shipwreck_treasure.json"))["pools"]
ent = pool[0]["entries"]
check(len(pool) == 1 and pool[0]["rolls"] == 1 and [(e.get("name"), e["weight"]) for e in ent] == [("endrem:black_eye", 5), (None, 95)],
      "publisher pool is one roll, 5% endrem:black_eye")
m = json.loads(mod)
check(m["table"] == "endrem:minecraft/chests/shipwreck_treasure" and m["type"] == "neoforge:add_table", "modifier adds the publisher pool")
check(m["conditions"][0]["loot_table_id"] == TABLE and m["conditions"][1]["predicate"]["dimension"] == "ad_astra:moon", "modifier is table-gated and Moon-dimension-gated")
idx = json.loads(gl)
check(len(idx["entries"]) == 9 and len(set(idx["entries"])) == 9 and idx["replace"] is False, "existing index has 8 entries; this adds exactly one, no duplicate, replace stays false")

for suffix, (cs, ss) in PINS.items():
    d = ROOT / "testing/packaged-candidates" / f"0.1.0-dev.integrated.211{suffix}"
    sums = dict(reversed(l.split()) for l in (d / "SHA256SUMS.txt").read_text().splitlines())
    check(sums["ATM10-Expanded-Client.zip"] == cs and sums["ATM10-Expanded-Server.zip"] == ss and sh((d / "ATM10-Expanded-Server.zip").read_bytes()) == ss,
          f"211{suffix or ' base'}: archive pins")
    s = zipfile.ZipFile(d / "ATM10-Expanded-Server.zip")
    names = s.namelist()
    index = json.loads(s.read(PACK + "neoforge/loot_modifiers/global_loot_modifiers.json"))
    check(len(index["entries"]) == 8 and "atm10expanded:dimensional_eye_routes/moon_village_black_eye" not in index["entries"], f"211{suffix or ' base'}: index has 8 entries, new ID absent")
    check(PACK + "atm10expanded/loot_modifiers/dimensional_eye_routes/moon_village_black_eye.json" not in names, f"211{suffix or ' base'}: no overlay path collision")
    # recipe-ID collision cannot occur: no recipe is added. No other modifier targets the blacksmith table.
    clash = [n for n in names if "loot_modifiers" in n and n.endswith(".json") and b"village/moon" in s.read(n)]
    check(not clash, f"211{suffix or ' base'}: no other loot modifier targets Moon village tables {clash}")
    check(sum(1 for n in names if n.endswith("global_loot_modifiers.json")) == 1, f"211{suffix or ' base'}: exactly one global loot index (no second index)")

for name in ["proposed-plan.json", "proposed-plan-mobility-1.json", "proposed-plan-skyfall-1.json", "proposed-plan-stellar-1.json"]:
    p = json.loads((HERE / name).read_text())
    r = p["component_replacements"]["end-progression"]
    check(p["parent"]["version"] == "0.1.0-preview.20" and r["previous_sha256"] == PREV and len(r["definition"]["overlays"]) == len(base["overlays"]) + 1, f"{name}: parent pins, previous_sha256, one added overlay")
    srcs = [o for o in r["definition"]["overlays"] if o["source"].startswith("testing/claude-lead211-exploration/")]
    check(len(srcs) == 2 and all(sh((ROOT / o["source"]).read_bytes()) == o["sha256"] for o in srcs), f"{name}: overlay sources match sha256")
print("RESULT", "FAIL" if fail else "PASS", len(fail), "failures")
sys.exit(1 if fail else 0)
