"""Forward closure of generator-fed (zero item input) items through fully modeled item recipes; reports priced items reached."""
import sys, pickle, json
from pathlib import Path
from collections import defaultdict
from fractions import Fraction
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "claude-wave-replication"))
import conservation_audit as ca
OUT = HERE.parents[2] / "testing/claude-lead216-repl02"

def load():
    recipes, rawtags, loaded, fuels, prices = pickle.loads((OUT / "scan_held.pkl").read_bytes())
    return recipes, ca.Tags(rawtags), loaded, prices

def model(recipes, tags, loaded, max_alt=64):
    rows = []
    for rid, (src, r) in recipes.items():
        t = r.get("type")
        if not isinstance(t, str) or t == ca.MATTER or not ca.active(r, loaded) or not ca.fully_modeled(r): continue
        ent = ca.consumed(r, tags); outs = ca.products(r)
        if ent is None or not outs: continue
        if any(len(a) == 0 or len(a) > max_alt for a, _ in ent): continue
        rows.append((rid, t, ent, outs))
    return rows

def closure(rows, seed=()):
    free = {}  # item -> (recipe id, deps)
    for s in seed: free[s] = ("seed", [])
    changed = True
    while changed:
        changed = False
        for rid, t, ent, outs in rows:
            pick = []
            ok = True
            for acc, _ in ent:
                c = [i for i in acc if i in free]
                if not c: ok = False; break
                pick.append(c[0])
            if not ok: continue
            for item, cnt, ch in outs:
                if item not in free:
                    free[item] = (rid, pick); changed = True
    return free

def chain(free, item, seen=None):
    seen = seen or set()
    if item in seen or item not in free: return []
    seen.add(item)
    rid, deps = free[item]
    out = []
    for d in deps: out += chain(free, d, seen)
    return out + ([rid] if rid != "seed" else [])

if __name__ == "__main__":
    recipes, tags, loaded, prices = load()
    rows = model(recipes, tags, loaded)
    gens = defaultdict(list)
    for rid, t, ent, outs in rows:
        if not ent:
            for item, c, ch in outs: gens[item].append(rid)
    print("zero-item-input generators:", len(gens))
    for k, v in sorted(gens.items()): print(" ", k, v[:2])
    free = closure(rows)
    hit = {i: chain(free, i) for i in prices if i in free}
    print("priced items reachable from generators only:", len(hit))
    for i, c in sorted(hit.items()): print(i, prices[i], c)
