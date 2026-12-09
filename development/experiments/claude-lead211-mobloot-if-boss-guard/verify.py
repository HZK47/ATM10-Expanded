#!/usr/bin/env python3
"""Static verification for the Industrial Foregoing boss guard against Integrated.211 and the pinned IF jar."""
import hashlib, json, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PK = "config/openloader/packs/atmx_if_boss_guard"
CAND = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.211"
PINS = {
    "SERVER": ("5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb", CAND / "ATM10-Expanded-Server.zip"),
    "CLIENT": ("34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba", CAND / "ATM10-Expanded-Client.zip"),
    "IF": ("abeb644675398e7729eb5f3637e1dfbe080e0dbdfcced1b19bd4ab595ccdd4bb", ROOT / "downloads/ServerFiles-8.6/mods/industrialforegoing-1.21-3.6.39.jar"),
    "BOMD": ("93da8753a00229e41c5ed399e6cf849737e7bd9b4109d5d8e4ad3a20136deb82", ROOT / "downloads/candidates/BOMD-NeoForge-1.21-1.3.3.jar"),
}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
TAGS = ["mob_duplicator_blacklist", "mob_imprisonment_tool_blacklist"]


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    f = []
    for k, (h, p) in PINS.items():
        if sha(p) != h: f.append(f"pin mismatch {k}")
    jf = zipfile.ZipFile(PINS["IF"][1])
    for t in TAGS:
        up = json.loads(jf.read(f"data/industrialforegoing/tags/entity_type/{t}.json"))
        if "#c:bosses" in up["values"]: f.append(f"upstream {t} already has #c:bosses")
    names = jf.namelist()
    tool = jf.read("com/buuz135/industrial/item/MobImprisonmentToolItem.class")
    for c in (b"MOB_DUPLICATOR_BLACKLIST", b"MOB_IMPRISONMENT_TOOL_BLACKLIST", b"BOSSES"):
        if c not in tool: f.append(f"tool lacks {c!r}")
    if b"getEntityFromStack" not in jf.read("com/buuz135/industrial/block/agriculturehusbandry/tile/MobDuplicatorTile.class"): f.append("duplicator tile does not call getEntityFromStack")
    tags = jf.read("com/buuz135/industrial/utils/IndustrialTags$EntityTypes.class")
    for c in (b"industrialforegoing:mob_duplicator_blacklist", b"industrialforegoing:mob_imprisonment_tool_blacklist"):
        if c not in tags: f.append(f"tag key missing {c!r}")
    if "bosses_of_mass_destruction:lich" not in json.loads(zipfile.ZipFile(PINS["BOMD"][1]).read("data/c/tags/entity_type/bosses.json"))["values"]: f.append("c:bosses coverage changed")
    if json.loads((HERE / PK / "pack.mcmeta").read_text())["pack"]["pack_format"] != 48: f.append("pack_format")
    for t in TAGS:
        d = json.loads((HERE / PK / f"data/industrialforegoing/tags/entity_type/{t}.json").read_text())
        if d != {"replace": False, "values": ["#c:bosses"]}: f.append(f"{t} content")
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    if plan["parent"] != PARENT: f.append("parent")
    comp = plan["components"]["if-boss-guard"]
    if comp["depends_on"] != ["dimensional-bosses"] or comp["requires"] != {"industrialforegoing": "1.21-3.6.39"}: f.append("depends/requires")
    dests = []
    for o in comp["overlays"]:
        dests.append(o["destination"])
        sha(ROOT / o["source"])
        if "side" in o or "upstream_sha256" in o: f.append(f"overlay fields {o['destination']}")
    for k in ("SERVER", "CLIENT"):
        zn = set(zipfile.ZipFile(PINS[k][1]).namelist())
        for d in dests:
            if any(n.endswith(d) for n in zn): f.append(f"{k} already ships {d}")
        if any("industrialforegoing/tags" in n or "atmx_if_boss_guard" in n for n in zn): f.append(f"{k} has IF tag path or pack")
    rc = json.loads((ROOT / "reference/audits/integrated-development-candidate-211.json").read_text())
    if "dimensional-bosses" not in rc["components"] or "if-boss-guard" in rc["components"]: f.append("211 selection")
    for p in (ROOT / "development/packaging/candidates").glob("*.json"):
        t = p.read_text(encoding="utf-8")
        if "atmx_if_boss_guard" in t or "industrialforegoing/tags" in t: f.append(f"plan collision {p.name}")
    print(json.dumps({"failures": f, "destinations": dests}, indent=1))
    return 1 if f else 0


sys.exit(main())
