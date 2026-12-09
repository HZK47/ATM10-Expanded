"""Static search for positive-return recycling loops (craft X, then process X back into more input value)."""
from __future__ import annotations
import sys, pickle, json
from pathlib import Path
from fractions import Fraction
from collections import defaultdict
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "experiments/claude-wave-replication"))
import conservation_audit as ca
OUT = HERE.parents[2] / "testing/claude-lead216-repl03"
VERSION = "0.1.0-dev.integrated.215"

def check(ent, back):
    need = defaultdict(int); ok = True
    for acc, cnt in ent:
        cands = [i for i in acc if back.get(i, 0) > 0]
        if not cands: return None
        pick = max(cands, key=lambda i: back[i])
        need[pick] += cnt
    gain = False
    for i, c in need.items():
        if back[i] < c: return None
        if back[i] > c: gain = True
    return {i: (c, float(back[i])) for i, c in need.items()} if gain else None

def load():
    cache = OUT / "scan.pkl"
    if cache.exists():
        return pickle.loads(cache.read_bytes())
    profile = ca.open_profile(VERSION)
    sources, missing = ca.provider_sources(profile)
    loaded = ca.mod_ids(sources)
    scan = ca.scan_profile(profile, sources)
    data = (dict(scan.recipes), {k: set(v) for k, v in scan.tags.items()}, loaded, missing)
    cache.write_bytes(pickle.dumps(data))
    return data

def search(recipes, rawtags, loaded):
    tags = ca.Tags(rawtags)
    crafts = []   # (id, type, {item: count} choice-sets, out item, out count)
    edges = defaultdict(list)  # item -> (id, type, need, outputs [(item, count*chance/need)])
    for rid, (src, r) in recipes.items():
        t = r.get("type")
        if not isinstance(t, str) or t == ca.MATTER or not ca.active(r, loaded) or not ca.fully_modeled(r):
            continue
        ent = ca.consumed(r, tags); outs = ca.products(r)
        if not ent or not outs: continue
        if any(len(a) == 0 or len(a) > 64 for a, _ in ent): continue
        agg = defaultdict(int)
        for a, c in ent: agg[a] += c
        ent = [(a, c) for a, c in agg.items()]
        if len(ent) == 1:
            acc, need = ent[0]
            for it in acc:
                edges[it].append((rid, t, Fraction(need), outs))
        if len(outs) == 1 and outs[0][2] == 1:
            crafts.append((rid, t, ent, outs[0][0], outs[0][1]))
    found = []
    for rid, t, ent, X, n in crafts:
        # ingredients with a single accepted item (or choose one that appears in outputs)
        for rid2, t2, need, outs in edges.get(X, ()):
            if rid2 == rid: continue
            # recover per n crafted: batches = n/need (continuous)
            back = defaultdict(Fraction)
            for it, c, ch in outs:
                back[it] += Fraction(c) * ch * Fraction(n) / need
            res = check(ent, back)
            if res: found.append((rid, t, X, n, rid2, t2, float(need), res))
    # 3-step: craft -> X -> edge -> Y -> edge -> inputs
    found3 = []
    for rid, t, ent, X, n in crafts:
        for rid2, t2, need, outs in edges.get(X, ()):
            for Y, c, ch in outs:
                if len(outs) != 1 or Y == X: continue
                yq = Fraction(c) * ch * n / need
                for rid3, t3, need3, outs3 in edges.get(Y, ()):
                    back = defaultdict(Fraction)
                    for it, c3, ch3 in outs3:
                        back[it] += Fraction(c3) * ch3 * yq / need3
                    res = check(ent, back)
                    if res: found3.append((rid, X, rid2, Y, rid3, res))
    return found, found3

def main():
    recipes, rawtags, loaded, missing = load()
    found, found3 = search(recipes, rawtags, loaded)
    json.dump({"two_step": found, "three_step": found3}, open(OUT / "loops.json", "w"), indent=1, default=str)
    print(len(found), "two-step;", len(found3), "three-step")

if __name__ == "__main__":
    main()
