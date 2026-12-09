#!/usr/bin/env python3
"""Static verification: IF Nether Star generator numbers, recipe id, script bytes, plan, no collisions in 214."""
import hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]; HERE = Path(__file__).resolve().parent
SERVER = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214/ATM10-Expanded-Server.zip"
SERVER_SHA = "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd"
IF_JAR = ROOT / "testing/baseline-8.6/mods/industrialforegoing-1.21-3.6.39.jar"
IF_SHA = "abeb644675398e7729eb5f3637e1dfbe080e0dbdfcced1b19bd4ab595ccdd4bb"
RID = "industrialforegoing:mycelial_netherstar"
SCRIPT = "kubejs/server_scripts/atm10expanded/industrial_foregoing_netherstar_generator_hold.js"
EXPECT = "ServerEvents.recipes(event => {\n  event.remove({ id: '%s' })\n})\n" % RID
def sha(b): return hashlib.sha256(b).hexdigest()
def main():
    f = []
    if sha(SERVER.read_bytes()) != SERVER_SHA: f.append("214 server zip hash")
    if sha(IF_JAR.read_bytes()) != IF_SHA: f.append("IF jar hash")
    jz = zipfile.ZipFile(IF_JAR)
    rec = json.loads(jz.read("data/industrialforegoing/recipe/mycelial_netherstar.json"))
    if rec["result"]["id"] != RID or rec["key"]["C"] != {"item": "minecraft:nether_star"}: f.append("recipe shape")
    cls = jz.read("com/buuz135/industrial/block/generator/mycelial/NetherStarGeneratorType.class")
    # calculate(): sipush 2400 (time), sipush 4000 (power/tick) -> Pair.of(time, power); 0x11 = sipush
    if bytes([0x11, 0x09, 0x60]) not in cls or bytes([0x11, 0x0F, 0xA0]) not in cls: f.append("2400/4000 constants")
    fe = 2400 * 4000
    if fe < 100000: f.append("below threshold")
    ours = (HERE / SCRIPT).read_text(encoding="utf-8")
    if ours != EXPECT: f.append("script bytes")
    sz = zipfile.ZipFile(SERVER); names = sz.namelist()
    if any(n.endswith("industrial_foregoing_netherstar_generator_hold.js") for n in names): f.append("script already shipped")
    for n in names:
        if n.endswith((".js", ".json", ".zs")) and "kubejs" in n and "ftbquests" not in n:
            b = sz.read(n)
            if b"mycelial_netherstar" in b and "patchouli" not in n: f.append("214 already references recipe in " + n)
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    c = plan["components"]["industrial-foregoing-netherstar-generator-hold"]
    ov = c["overlays"]
    if len(ov) != 1 or ov[0]["destination"] != SCRIPT or "side" in ov[0]: f.append("plan overlay")
    if c["requires"] != {"industrialforegoing": "1.21-3.6.39", "kubejs": "2101.7.2-build.381"}: f.append("requires")
    for p in (ROOT / "development/packaging/candidates").glob("*.json"):
        if "industrial_foregoing_netherstar" in p.read_text(encoding="utf-8"): f.append("plan collision " + p.name)
    print(json.dumps({"fe_per_nether_star": fe, "script_sha256": sha(ours.encode()), "failures": f}, indent=1))
    return 1 if f else 0
sys.exit(main())
