#!/usr/bin/env python3
"""Static verification for the boss swab/spawner guard against Integrated.211 and upstream jars."""
import hashlib, json, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PK = "config/openloader/packs/atmx_boss_masher_guard"
CAND = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.211"
PINS = {
    "SERVER": ("5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb", CAND / "ATM10-Expanded-Server.zip"),
    "CLIENT": ("34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba", CAND / "ATM10-Expanded-Client.zip"),
    "MGU": ("9781e7a5cffc53a9b2879160aef0d39a7e416d7f4b5805240ca03eaff5f4ed06", ROOT / "downloads/ServerFiles-8.6/mods/mob_grinding_utils-1.1.10+mc1.21.1.jar"),
    "CATACLYSM": ("371956d0c2e3b56729ee93b955e936875d210e372fe734cdb74326d89ef79875", ROOT / "downloads/ServerFiles-8.6/mods/L_Ender's Cataclysm 1.21.1-3.33.jar"),
    "BOMD": ("93da8753a00229e41c5ed399e6cf849737e7bd9b4109d5d8e4ad3a20136deb82", ROOT / "downloads/candidates/BOMD-NeoForge-1.21-1.3.3.jar"),
}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
TAGS = ["no_swab", "no_spawn"]


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    f = []
    for k, (h, p) in PINS.items():
        if sha(p) != h: f.append(f"pin mismatch {k}")
    mgu = zipfile.ZipFile(PINS["MGU"][1])
    # upstream tags exist and the mod classes consult them
    for t in TAGS:
        n = f"data/mob_grinding_utils/tags/entity_type/{t}.json"
        up = json.loads(mgu.read(n))
        if "#c:bosses" in up["values"]: f.append(f"upstream {t} already has #c:bosses")
    if b"NO_SWAB" not in mgu.read("mob_grinding_utils/items/ItemMobSwab.class"): f.append("ItemMobSwab does not use NO_SWAB")
    if b"NO_SPAWN" not in mgu.read("mob_grinding_utils/tile/TileEntityMGUSpawner.class"): f.append("spawner does not use NO_SPAWN")
    # c:bosses coverage from installed and project-added mods
    cat = json.loads(zipfile.ZipFile(PINS["CATACLYSM"][1]).read("data/c/tags/entity_type/bosses.json"))["values"]
    bomd = json.loads(zipfile.ZipFile(PINS["BOMD"][1]).read("data/c/tags/entity_type/bosses.json"))["values"]
    if "cataclysm:ignis" not in cat or "bosses_of_mass_destruction:lich" not in bomd: f.append("c:bosses coverage changed")
    # overlay content
    files = {"pack.mcmeta": json.loads((HERE / PK / "pack.mcmeta").read_text())}
    if files["pack.mcmeta"]["pack"]["pack_format"] != 48: f.append("pack_format")
    for t in TAGS:
        d = json.loads((HERE / PK / f"data/mob_grinding_utils/tags/entity_type/{t}.json").read_text())
        if d != {"replace": False, "values": ["#c:bosses"]}: f.append(f"{t} content")
    # plan
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    if plan["parent"] != PARENT: f.append("parent")
    comp = plan["components"]["boss-masher-spawn-guard"]
    if comp["depends_on"] != ["dimensional-bosses"] or comp["requires"] != {"mob_grinding_utils": "1.1.10+mc1.21.1"}: f.append("depends/requires")
    dests = []
    for o in comp["overlays"]:
        dests.append(o["destination"])
        if sha(ROOT / o["source"]) is None or "side" in o or "upstream_sha256" in o: f.append(f"overlay fields {o['destination']}")
    # collisions against shipped 211 archives
    for k in ("SERVER", "CLIENT"):
        names = set(zipfile.ZipFile(PINS[k][1]).namelist())
        for d in dests:
            if any(n.endswith(d) for n in names): f.append(f"{k} already ships {d}")
        if any("mob_grinding_utils/tags" in n or "atmx_boss_masher_guard" in n for n in names): f.append(f"{k} has MGU tag or guard pack")
    # 211 selection and no plan collision
    rc = json.loads((ROOT / "reference/audits/integrated-development-candidate-211.json").read_text())
    if "dimensional-bosses" not in rc["components"] or "boss-masher-spawn-guard" in rc["components"]: f.append("211 selection")
    for p in (ROOT / "development/packaging/candidates").glob("*.json"):
        t = p.read_text(encoding="utf-8")
        if "atmx_boss_masher_guard" in t or "mob_grinding_utils/tags" in t: f.append(f"plan collision {p.name}")
    print(json.dumps({"failures": f, "destinations": dests}, indent=1))
    return 1 if f else 0


sys.exit(main())
