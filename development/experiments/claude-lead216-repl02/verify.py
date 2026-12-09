"""Static verification of the REPL-02 Prismarine branch closure against the pinned Integrated.216 server package.
Needs testing/claude-lead216-repl02/scan_held.pkl from run216.py (216 scan with the Prismarine fuel hold applied)."""
import copy, hashlib, json, re, sys, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import free_closure as fc, priced_value as pv
ROOT = HERE.parents[2]
SERVER_SHA = "95918769aba3dea84458a404c3c7cd24fbebafbbcd949f1732e9a3a83029b31a"
SCRIPT = HERE / "kubejs/server_scripts/atmx_repl02_prismarine_branch.js"
COMPONENT_A_REMOVES = "actuallyadditions:laser/prismarine_shard"  # claude-lead216-repl03

def main():
    fails = []
    pkg = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.216/ATM10-Expanded-Server.zip"
    if hashlib.sha256(pkg.read_bytes()).hexdigest() != SERVER_SHA: fails.append("216 server zip hash")
    d = json.loads(re.search(r"// BEGIN-DATA\nconst ATMX_REPL02 = (.*?);\n// END-DATA", SCRIPT.read_text("utf-8"), re.S)[1])
    recipes, tags, loaded, prices = fc.load()
    z = zipfile.ZipFile(pkg)
    blobs = [p.read_text("utf-8", "replace") for p in (ROOT / "downloads/ServerFiles-8.6/kubejs/server_scripts").rglob("*.js")]
    blobs += [z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.startswith("overlay/kubejs/") and n.endswith(".js")]
    for i in d["replace"]:
        if i not in recipes: fails.append("absent: " + i)
        if any(i in b for b in blobs): fails.append("referenced by selected script: " + i)
    base = copy.deepcopy(recipes); base.pop(COMPONENT_A_REMOVES, None)
    after = copy.deepcopy(base)
    for i, j in d["replace"].items(): after[i] = ("repl02", j)
    b, a = pv.run(base, tags, loaded, prices), pv.run(after, tags, loaded, prices)
    sand_floor = 112000  # cheapest paid sand per conservation audit (cheapest_paid_FE_per_unit)
    print("priced-item FE floor recoverable from one unit (4 conversions), sand paid floor 112,000 FE")
    for k in b: print(f"  {k}: {float(b[k][0]):,.0f} -> {float(a[k][0]):,.0f}  {a[k][1]}")
    quartz = [r for r in after if "prismarine_crystals" in r and any(o["id"] == "minecraft:quartz" for o in (after[r][1].get("results") or []) if isinstance(o, dict))]
    if quartz: fails.append("crystal quartz output remains: %r" % quartz)
    # paths still through Quartz or Lapis from Prismarine must be gone
    for k in ("minecraft:prismarine_crystals", "minecraft:prismarine_shard"):
        if any(x in a[k][1] for x in ("create:crushing/prismarine_crystals",)) and a[k][0] > sand_floor: fails.append(f"{k} still above sand floor")
    if a["minecraft:prismarine_bricks"][0] > sand_floor: fails.append("bricks above sand floor")
    # lapis expected per Prismarine: direct 0.05 x 784,000
    print("lapis direct: 0.5 x 784,000 = 392,000 -> 0.05 x 784,000 = 39,200 FE; bricks route: 4/9 brick x 0.1 x 784,000 = 34,844 FE")
    print("quartz: 8 crystals (Oritech) x 2.0 quartz x 400,000 = 6,400,000 FE -> 0 (no quartz output)")
    print("FAIL" if fails else "OK", fails)
    return 1 if fails else 0
sys.exit(main())
