"""Static verification of the REPL-03 recycling-loop closures against the pinned Integrated.215 server package."""
import copy, hashlib, json, re, sys
from fractions import Fraction
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loops
ROOT = HERE.parents[2]
SERVER_SHA = "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6"
SCRIPT = HERE / "kubejs/server_scripts/atmx_repl03_recycling.js"

def main():
    fails = []
    pkg = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.215/ATM10-Expanded-Server.zip"
    if hashlib.sha256(pkg.read_bytes()).hexdigest() != SERVER_SHA: fails.append("215 server zip hash")
    text = SCRIPT.read_text(encoding="utf-8")
    data = json.loads(re.search(r"// BEGIN-DATA\nconst ATMX_REPL03 = (.*?);\n// END-DATA", text, re.S)[1])
    recipes, tags, loaded, missing = loops.load()
    # No selected KubeJS (upstream or package overlay) already touches these ids.
    import zipfile
    blobs = [p.read_text("utf-8", "replace") for p in (ROOT / "downloads/ServerFiles-8.6/kubejs/server_scripts").rglob("*.js")]
    z = zipfile.ZipFile(pkg)
    blobs += [z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.startswith("overlay/kubejs/") and n.endswith(".js")]
    ids = data["remove"] + list(data["replace"])
    for i in ids:
        if i not in recipes: fails.append("recipe absent from package: " + i)
        if any(i in b for b in blobs): fails.append("already referenced by a selected script: " + i)
    before, before3 = loops.search(recipes, tags, loaded)
    after_r = copy.deepcopy(recipes)
    for i in data["remove"]: del after_r[i]
    for i, j in data["replace"].items(): after_r[i] = ("repl03", j)
    after, after3 = loops.search(after_r, tags, loaded)
    targets = lambda rows, idx: [r for r in rows if any(x in ids for x in (r[0], r[4], r[2]) if isinstance(x, str))]
    print("two-step loops before/after:", len(before), len(after), "three-step:", len(before3), len(after3))
    closed2 = [r for r in before if r not in after]
    closed3 = [r for r in before3 if r not in after3]
    print("closed two-step:", len(closed2), "closed three-step:", len(closed3))
    new = [r for r in after if r not in before] + [r for r in after3 if r not in before3]
    if new: fails.append("new loops introduced: %r" % new[:3])
    # Remaining loops are untouched families; confirm each target family is gone.
    for fam, pat in (("ice", "utilitarian:utility/"), ("gem", "alltheores:crushing/"), ("quartz", "actuallyadditions:laser/prismarine_shard")):
        left = [r for r in after + after3 if any(pat in str(x) for x in r)]
        if left: fails.append(f"{fam} loop remains: {left[:2]}")
    # Explicit numbers.
    ice = 9
    print("ice: 1 packed ice -> %d ice (utilitarian) -> %d packed ice (1:1 freezing): x%d per cycle" % (ice, ice, ice))
    for g in ("ruby",):
        old = recipes[f"alltheores:crushing/{g}/from_gem"][1]["result"]
        exp = sum(Fraction(str(e.get("chance", 1))) for e in old)
        new_ = sum(Fraction(str(e.get("chance", 1))) for e in data["replace"][f"alltheores:crushing/{g}/from_gem"]["result"])
        print(f"gem {g}: expected dust per gem {exp} -> {new_}; enriching returns 1 gem per dust")
    print("quartz: laser 1 quartz -> 1 shard; AA crush 1 shard -> 1 crystal; Create crush 1 crystal -> 1 + 0.5*2 = 2.0 quartz expected "
          "(Oritech grinder 1 shard -> 2 crystals gives 4.0): x2 to x4 per cycle")
    print("FAIL" if fails else "OK", fails)
    return 1 if fails else 0

sys.exit(main())
