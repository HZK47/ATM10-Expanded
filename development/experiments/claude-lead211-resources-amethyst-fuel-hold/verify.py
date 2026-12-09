#!/usr/bin/env python3
"""Static verification for the Amethyst fuel hold against Integrated.211 and pinned providers."""
import hashlib, json, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CAND = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.211"
SCRIPT = "kubejs/server_scripts/atm10expanded/iron_furnaces_amethyst_fuel_hold.js"
PINS = {
    "SERVER": ("5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb", CAND / "ATM10-Expanded-Server.zip"),
    "CLIENT": ("34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba", CAND / "ATM10-Expanded-Client.zip"),
    "IRONFURNACES": ("97c0d7c323fda4aa852fdce69bf1250a40323bb9d34ef6c87790e07334d1c2de", ROOT / "downloads/ServerFiles-8.6/mods/ironfurnaces-neoforge-1.21.1-4.3.2.jar"),
    "ARS": ("f2cf7ea99cf4cb3db1aa4e02c9ef3cdc8aff6ee65eb992f7b560e99741c0b904", ROOT / "downloads/ServerFiles-8.6/mods/ars_nouveau-1.21.1-5.13.5.jar"),
}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
EXPECT = "ServerEvents.recipes(event => {\n  event.remove({ id: 'ironfurnaces:generator_blasting/amethyst' })\n})\n"


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    f = []
    for k, (h, p) in PINS.items():
        if sha(p) != h: f.append(f"pin mismatch {k}")
    iz = zipfile.ZipFile(PINS["IRONFURNACES"][1])
    rid = "data/ironfurnaces/recipe/generator_blasting/amethyst.json"
    r = json.loads(iz.read(rid))
    if r != {"type": "ironfurnaces:generator_blasting", "energy": 40000, "ingredient": {"item": "minecraft:amethyst_shard"}}: f.append("upstream amethyst recipe changed")
    siblings = [n for n in iz.namelist() if n.startswith("data/ironfurnaces/recipe/generator_blasting/") and n.endswith(".json")]
    if len(siblings) != 12: f.append(f"expected 12 generator_blasting recipes, found {len(siblings)}")
    az = zipfile.ZipFile(PINS["ARS"][1])
    b = json.loads(az.read("data/ars_nouveau/recipe/budding_conversion/budding_amethyst.json"))
    if b["input"] != "minecraft:amethyst_block" or b["result"] != "minecraft:budding_amethyst": f.append("budding conversion changed")
    for c in ("com/hollingsworth/arsnouveau/common/entity/goal/amethyst_golem/ConvertBuddingGoal.class",):
        if c not in az.namelist(): f.append("missing " + c)
    if (HERE / SCRIPT).read_text() != EXPECT: f.append("script content")
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    if plan["parent"] != PARENT: f.append("parent")
    comp = plan["components"]["iron-furnaces-amethyst-fuel-hold"]
    if comp["depends_on"] != ["iron-furnaces-generator-conservation"] or comp["requires"] != {"ironfurnaces": "4.3.2", "kubejs": "2101.7.2-build.381"}: f.append("depends/requires")
    if [o["destination"] for o in comp["overlays"]] != [SCRIPT] or "side" in comp["overlays"][0]: f.append("overlay")
    dest = "overlay/" + SCRIPT
    for k in ("SERVER", "CLIENT"):
        zn = zipfile.ZipFile(PINS[k][1]).namelist()
        if any(n.endswith(SCRIPT) for n in zn): f.append(f"{k} already ships script")
        z = zipfile.ZipFile(PINS[k][1])
        for n in zn:
            if n.endswith(("generator_blasting/amethyst.json",)): f.append(f"{k} overrides amethyst recipe {n}")
            if n.endswith((".js", ".zs")) and b"generator_blasting/amethyst" in z.read(n): f.append(f"{k} script mentions amethyst fuel {n}")
    rc = json.loads((ROOT / "reference/audits/integrated-development-candidate-211.json").read_text())
    for need in ("iron-furnaces-generator-conservation", "iron-furnaces-prismarine-fuel-hold"):
        if need not in rc["components"]: f.append(f"211 lacks {need}")
    if "iron-furnaces-amethyst-fuel-hold" in rc["components"]: f.append("already selected")
    for p in (ROOT / "development/packaging/candidates").glob("*.json"):
        if "amethyst_fuel_hold" in p.read_text(encoding="utf-8"): f.append(f"plan collision {p.name}")
    print(json.dumps({"failures": f, "script_sha256": sha(HERE / SCRIPT)}, indent=1))
    return 1 if f else 0


sys.exit(main())
