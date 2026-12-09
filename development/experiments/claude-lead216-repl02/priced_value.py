"""Priced-item value reachable from one Prismarine, before and after the REPL-02 branch closure."""
import sys, json, copy
from pathlib import Path
from fractions import Fraction
from collections import defaultdict
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import free_closure as fc
ca = fc.ca
def edges(rows):
    e = defaultdict(list)
    for rid, t, ent, outs in rows:
        if len(ent) != 1: continue
        acc, need = ent[0]
        for it in acc:
            per = [(o, Fraction(c) * ch / need) for o, c, ch in outs if o != it]
            if per: e[it].append((rid, per))
    return e
def value(item, e, prices, depth, memo, stack=()):
    k = (item, depth)
    if k in memo: return memo[k]
    if item in stack: return (Fraction(0), [])
    best = (Fraction(ca.paid_fe(prices[item])) if item in prices else Fraction(0), [])
    if depth:
        for rid, per in e.get(item, ()):
            tot, path = Fraction(0), [rid]
            for o, y in per:
                v, p = value(o, e, prices, depth - 1, memo, stack + (item,))
                tot += y * v
                if v and len(path) == 1: path += p
            if tot > best[0]: best = (tot, path)
    memo[k] = best
    return best
def run(recipes, tags, loaded, prices, items=("minecraft:prismarine", "minecraft:prismarine_shard", "minecraft:prismarine_crystals", "minecraft:prismarine_bricks")):
    e = edges(fc.model(recipes, tags, loaded))
    memo = {}
    return {i: value(i, e, prices, 4, memo) for i in items}
def show(res):
    for i, (v, p) in res.items(): print(" ", i, float(v), p)
if __name__ == "__main__":
    recipes, tags, loaded, prices = fc.load()
    print("floors quartz/lapis:", ca.paid_fe(prices["minecraft:quartz"]), ca.paid_fe(prices["minecraft:lapis_lazuli"]), "sand", ca.paid_fe(prices["minecraft:sand"]), "clay_ball", ca.paid_fe(prices["minecraft:clay_ball"]))
    show(run(recipes, tags, loaded, prices))
