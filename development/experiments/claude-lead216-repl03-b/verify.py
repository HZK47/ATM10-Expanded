"""Static verification of part B, and of A+B together, against the pinned Integrated.215 server package."""
import copy, hashlib, json, re, sys, zipfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
A = HERE.parent / "claude-lead216-repl03"
sys.path.insert(0, str(A))
import loops
ROOT = HERE.parents[2]
SERVER_SHA = "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6"

def data(path, name):
    return json.loads(re.search(r"// BEGIN-DATA\nconst %s = (.*?);\n// END-DATA" % name, path.read_text("utf-8"), re.S)[1])

def apply(recipes, d):
    out = copy.deepcopy(recipes)
    for i in d["remove"]: del out[i]
    for i, j in d["replace"].items():
        assert i in out, i
        out[i] = ("repl03", j)
    return out

def main():
    fails = []
    pkg = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.215/ATM10-Expanded-Server.zip"
    if hashlib.sha256(pkg.read_bytes()).hexdigest() != SERVER_SHA: fails.append("215 server zip hash")
    da = data(A / "kubejs/server_scripts/atmx_repl03_recycling.js", "ATMX_REPL03")
    db = data(HERE / "kubejs/server_scripts/atmx_repl03b_recycling.js", "ATMX_REPL03B")
    recipes, tags, loaded, _ = loops.load()
    z = zipfile.ZipFile(pkg)
    blobs = [p.read_text("utf-8", "replace") for p in (ROOT / "downloads/ServerFiles-8.6/kubejs/server_scripts").rglob("*.js")]
    blobs += [z.read(n).decode("utf-8", "replace") for n in z.namelist() if n.startswith("overlay/kubejs/") and n.endswith(".js")]
    for i in db["replace"]:
        # Tag additions (allthemods.add) name items, not recipe ids, and are benign.
        if any(i in line and "allthemods.add(" not in line for b in blobs for line in b.splitlines()): fails.append("referenced by selected script: " + i)
    b0 = loops.search(recipes, tags, loaded)
    ra = apply(recipes, da); ba = loops.search(ra, tags, loaded)
    rab = apply(ra, db); bab = loops.search(rab, tags, loaded)
    print("none:", len(b0[0]), len(b0[1]), "| A:", len(ba[0]), len(ba[1]), "| A+B:", len(bab[0]), len(bab[1]))
    for r in bab[0] + bab[1]: print("remaining", str(r)[:200])
    new = [r for r in bab[0] if r not in b0[0]] + [r for r in bab[1] if r not in b0[1]]
    if new: fails.append("new loops: %r" % new[:3])
    # explicit numbers per cycle
    print("sponge: 1 sponge -> 1 wet sponge (was 1.25) -> 1 sponge by smelting")
    print("blaze: 1 rod -> 4 powder (was 5); assembler 4 powder -> 1 rod")
    print("venus: 4 sand -> 2 sandstone (was 4); 1 sandstone -> 2 sand (mekanism): 4 -> 4 (was 4 -> 8)")
    print("plates: 1 slab -> 3 plates by stonecutting (was 4), 3 slabs -> 9 plates (was 12), 3 plates -> 1 slab: 1 -> 1 (was 1.33)")
    left = [r for r in bab[0] + bab[1] if re.search("sponge|blaze|venus|morered", str(r))]
    if left: fails.append("target loop remains: %r" % left[:3])
    print("FAIL" if fails else "OK", fails)
    return 1 if fails else 0
sys.exit(main())
