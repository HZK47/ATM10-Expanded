#!/usr/bin/env python3
"""Static verification for the gem and star fuel hold against Integrated.211 and pinned providers."""
import glob, hashlib, json, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
CAND = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.211"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
SCRIPT = "kubejs/server_scripts/atm10expanded/iron_furnaces_gem_fuel_hold.js"
AMETHYST_SCRIPT = "kubejs/server_scripts/atm10expanded/iron_furnaces_amethyst_fuel_hold.js"
IDS = ["diamond", "emerald", "netherite_ingot", "nether_star"]
FUEL = {"diamond": (500000, "minecraft:diamond"), "emerald": (125000, "minecraft:emerald"),
        "netherite_ingot": (750000, "minecraft:netherite_ingot"), "nether_star": (1000000, "minecraft:nether_star")}
PINS = {
    "SERVER": ("5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb", CAND / "ATM10-Expanded-Server.zip"),
    "CLIENT": ("34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba", CAND / "ATM10-Expanded-Client.zip"),
    "IRONFURNACES": ("97c0d7c323fda4aa852fdce69bf1250a40323bb9d34ef6c87790e07334d1c2de", MODS / "ironfurnaces-neoforge-1.21.1-4.3.2.jar"),
    "MA": (None, next(iter(glob.glob(str(MODS / "MysticalAgriculture-*.jar"))), None)),
    "MAA": (None, next(iter(glob.glob(str(MODS / "MysticalAgradditions-*.jar"))), None)),
}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
MA_SHA = "15c2cbde18f25d228b8da26d8c6a040f217f24cc73084b8176d3e18e7140971e"
MAA_SHA = "8876b360dedf006cd3bff26719fccc4b148d626fb8be1e7f5e427107826fb01e"
EXPECT = "ServerEvents.recipes(event => {\n" + "".join(
    f"  event.remove({{ id: 'ironfurnaces:generator_blasting/{i}' }})\n" for i in IDS) + "})\n"


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    f = []
    for k, (h, p) in PINS.items():
        want = h or {"MA": MA_SHA, "MAA": MAA_SHA}[k]
        if sha(p) != want: f.append(f"pin mismatch {k}")
    iz = zipfile.ZipFile(PINS["IRONFURNACES"][1])
    for i, (fe, item) in FUEL.items():
        r = json.loads(iz.read(f"data/ironfurnaces/recipe/generator_blasting/{i}.json"))
        if r != {"type": "ironfurnaces:generator_blasting", "energy": fe, "ingredient": {"item": item}}: f.append(f"upstream {i} recipe changed")
    names = [n for n in iz.namelist() if n.startswith("data/ironfurnaces/recipe/generator_blasting/") and n.endswith(".json")]
    if len(names) != 12: f.append(f"expected 12 generator_blasting recipes, found {len(names)}")
    if any("block" in n for n in names): f.append("a block fuel recipe exists")
    ma = zipfile.ZipFile(PINS["MA"][1])
    for item, count in (("diamond", 9), ("emerald", 9)):
        r = json.loads(ma.read(f"data/mysticalagriculture/recipe/essence/minecraft/{item}.json"))
        if r["pattern"] != ["EEE", "EEE", "EEE"] or r["result"]["id"] != f"minecraft:{item}": f.append(f"MA {item} essence recipe")
    r = json.loads(ma.read("data/mysticalagriculture/recipe/essence/minecraft/netherite_ingot.json"))
    if r["pattern"] != ["EEE", "E E", "EEE"]: f.append("MA netherite recipe")
    r = json.loads(zipfile.ZipFile(PINS["MAA"][1]).read("data/mysticalagradditions/recipe/essence/nether_star_shard.json"))
    if r["pattern"] != ["EEE", "EEE", "EEE"]: f.append("MAA shard recipe")
    if (HERE / SCRIPT).read_text() != EXPECT: f.append("script content")
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    if plan["parent"] != PARENT: f.append("parent")
    comp = plan["components"]["iron-furnaces-gem-fuel-hold"]
    if comp["depends_on"] != ["iron-furnaces-generator-conservation"] or comp["requires"] != {"ironfurnaces": "4.3.2", "kubejs": "2101.7.2-build.381"}: f.append("depends/requires")
    if [o["destination"] for o in comp["overlays"]] != [SCRIPT] or "side" in comp["overlays"][0]: f.append("overlay")
    if SCRIPT == AMETHYST_SCRIPT: f.append("same file as amethyst hold")
    for k in ("SERVER", "CLIENT"):
        z = zipfile.ZipFile(PINS[k][1])
        for n in z.namelist():
            if n.endswith(SCRIPT): f.append(f"{k} already ships script")
            if any(n.endswith(f"generator_blasting/{i}.json") for i in IDS): f.append(f"{k} overrides recipe {n}")
            if n.endswith((".js", ".zs")) and any(f"generator_blasting/{i}" in z.read(n).decode("utf8", "ignore") for i in IDS): f.append(f"{k} script mentions fuel {n}")
    rc = json.loads((ROOT / "reference/audits/integrated-development-candidate-211.json").read_text())
    for need in ("iron-furnaces-generator-conservation", "iron-furnaces-prismarine-fuel-hold"):
        if need not in rc["components"]: f.append(f"211 lacks {need}")
    if "iron-furnaces-gem-fuel-hold" in rc["components"]: f.append("already selected")
    for p in (ROOT / "development/packaging/candidates").glob("*.json"):
        if "gem_fuel_hold" in p.read_text(encoding="utf-8"): f.append(f"plan collision {p.name}")
    print(json.dumps({"failures": f, "script_sha256": sha(HERE / SCRIPT)}, indent=1))
    return 1 if f else 0


sys.exit(main())
