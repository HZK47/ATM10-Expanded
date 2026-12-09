"""Detached verification for the Kanthal Arc Route (PROG-01, RES-02).

Kanthal had exactly one production chain in Integrated.214: Modern Industrialization mixer
dust (stainless steel, chromium and aluminum dust), Electric Blast Furnace hot ingot, then
Vacuum Freezer or Heat Exchanger. Kanthal coils unlock the 128 EU/t Electric Blast Furnace tier.
Stainless steel was screened first and rejected: the NuclearCraft Alloy Smelter already makes it.

The script runs every check twice: on the real component (must pass) and on a mutated
negative fixture (must fail the bonus, threshold, yield and free-loop checks).

Checks: SHA-256 pins; native formats; no ID, destination or namespace collision with the
Integrated.214 ZIPs or pinned jars; no KubeJS removal; full recipe-graph reachability on the
Integrated.214 layer (pinned claude-wave-progression audit plus Immersive Engineering and
NuclearCraft tag-output recipes parsed from the pinned jars); no lost item; gap witness;
independence from every Modern Industrialization blast-furnace and cooling recipe; no soft-lock through kanthal; no
free loop (no recipe decomposes kanthal into its alloying inputs, and the route yields fewer
hot ingots than the native mixer for the same dusts); the plan; and the
packaged Ironwood refits that make the stale PROG-01 text obsolete.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-lead216-progression/verify.py
"""

import copy
from collections import defaultdict
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

COMPONENT = Path(__file__).resolve().parent
ROOT = COMPONENT.parents[2]
OUTPUT_DIR = ROOT / "testing/claude-lead216-progression"
CANDIDATE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
NC_JAR = ROOT / "downloads/candidates/NuclearCraft-1.21.1-1.3.14.jar"
HELPER = ROOT / "development/experiments/claude-lead211-progression-titanium-arc/verify.py"
AUDIT = ROOT / "development/experiments/claude-wave-progression/tools/recipe_audit.py"
MECHANICS = ROOT / "development/experiments/claude-wave-progression/tools/mechanic_sources.json"

PINS = {
    CANDIDATE / "ATM10-Expanded-Server.zip": "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd",
    CANDIDATE / "ATM10-Expanded-Client.zip": "e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b",
    AUDIT: "b1df4fcd38cd7269d9919f7f3027453f823dd5b8e9404e4a19b86d7dbd0a94e2",
    MECHANICS: "01db8f36837766e95cfadf56e02d7aa9600fd572f57d92402bd856d79d7117ed",
    HELPER: "b6a24789792c6c98a01201761deba05e50c87dc91c416d6ddf973ccc7429ecca",
    MODS / "ImmersiveEngineering-1.21.1-12.4.2-194.jar": "45942985a4a4aebf265b8e22a0c54a96208637471f36f2532ff5d4911322debc",
    MODS / "pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar": "03fa26883002b4252ec669a277b6fecf3367284e333a2165178fd236056f0b15",
    MODS / "Modern-Industrialization-2.5.12.jar": "56f59a5a4481c98d44fa1c582e577b7324e43788227cab5ba66b5b17eeab5262",
    MODS / "OpenLoader-neoforge-1.21.1-21.1.5.jar": "c0becabbb2d45c254e959d3a26a0237dacdfccb7cde85de98c4b863057e842ff",
    NC_JAR: "d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f",
}
REQUIRED_PARENT = {
    "version": "0.1.0-preview.20",
    "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
    "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f",
}
COMPONENT_KEY = "kanthal-arc-route"
NAMESPACE = "atmx_kanthal_arc_route"
PACK = COMPONENT / "config/openloader/packs" / NAMESPACE
ARC_FILE = PACK / f"data/{NAMESPACE}/recipe/arc_furnace/kanthal_hot_ingot.json"
COOL_FILE = PACK / f"data/{NAMESPACE}/recipe/heat_frame_cooling/kanthal_hot_ingot.json"
ARC_ID = f"{NAMESPACE}:arc_furnace/kanthal_hot_ingot"
COOL_ID = f"{NAMESPACE}:heat_frame_cooling/kanthal_hot_ingot"

HOT_INGOT = "modern_industrialization:kanthal_hot_ingot"
INGOT = "modern_industrialization:kanthal_ingot"
FAMILY = "kanthal"
# Screened and rejected: stainless steel has a native NuclearCraft Alloy Smelter route.
STAINLESS_INGOT = "modern_industrialization:stainless_steel_ingot"
MI_STAINLESS_CHAIN = {
    "modern_industrialization:alloy/mixer/stainless_steel/dust",
    "modern_industrialization:alloy/mixer/stainless_steel/tiny_dust",
    "modern_industrialization:materials/stainless_steel/blast_furnace/dust",
    "modern_industrialization:materials/stainless_steel/vacuum_freezer/hot_ingot",
    "modern_industrialization:materials/stainless_steel/heat_exchanger/hot_ingot",
}
MI_KANTHAL_CHAIN = {
    "modern_industrialization:alloy/mixer/kanthal/dust",
    "modern_industrialization:alloy/mixer/kanthal/tiny_dust",
    "modern_industrialization:materials/kanthal/blast_furnace/dust",
    "modern_industrialization:materials/kanthal/vacuum_freezer/hot_ingot",
    "modern_industrialization:materials/kanthal/heat_exchanger/hot_ingot",
}
MI_MIXER_DUST_PER_BATCH = 3          # stainless + chromium + aluminum dust -> 3 kanthal dust
CONSTITUENT_WORDS = ("stainless_steel", "chromium", "aluminum")
ROUTE_MACHINES = [
    "immersiveengineering:heavy_engineering", "immersiveengineering:light_engineering",
    "immersiveengineering:rs_engineering", "immersiveengineering:steel_scaffolding_standard",
    "immersiveengineering:sheetmetal_steel", "immersiveengineering:slab_sheetmetal_steel",
    "minecraft:cauldron", "immersiveengineering:graphite_electrode",
    "pneumaticcraft:heat_frame", "minecraft:chest",
]
COLD_SOURCES = ["minecraft:ice", "minecraft:packed_ice", "minecraft:blue_ice", "pneumaticcraft:vortex_tube"]
ROUTE_INPUT_TAGS = ["c:dusts/stainless_steel", "c:dusts/chromium", "c:dusts/aluminum"]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def nc_supplement(tags, removed):
    """NuclearCraft machine recipes with tag outputs, which the audit drops."""
    removed_ids, removed_outputs, removed_patterns = removed
    recipes = {}
    with ZipFile(NC_JAR) as archive:
        for name in archive.namelist():
            match = re.match(r"^data/nuclearcraft/recipe/(.+)\.json$", name)
            if not match:
                continue
            try:
                recipe = json.loads(archive.read(name))
            except ValueError:
                continue
            if not isinstance(recipe, dict) or "item_outputs" not in recipe:
                continue
            # Fluids are not modeled; a fluid-fed recipe (Ingot Former, Crystallizer) would
            # otherwise look free. Excluding them keeps the gap witness conservative.
            if recipe.get("fluid_inputs"):
                continue
            conditions = recipe.get("neoforge:conditions", [])
            if any(c.get("type") in ("neoforge:mod_loaded", "neoforge:item_exists") for c in conditions):
                continue
            identifier = "nuclearcraft:" + match.group(1)
            if identifier in removed_ids or any(p.search(identifier) for p in removed_patterns):
                continue
            slots = []
            for entry in recipe.get("item_inputs", []):
                if isinstance(entry.get("tag"), str):
                    slots.append([("tag", entry["tag"])])
                elif isinstance(entry.get("item"), str):
                    slots.append([("item", entry["item"])])
            outputs = set()
            for entry in recipe["item_outputs"]:
                if isinstance(entry.get("tag"), str):
                    outputs |= set(tags.get(entry["tag"], ()))
                for key in ("item", "id"):
                    if isinstance(entry.get(key), str):
                        outputs.add(entry[key])
            if outputs and not outputs & removed_outputs:
                recipes["supplement:" + identifier] = {"source": "nc-supplement", "slots": slots, "outputs": outputs}
    return recipes


class Context:
    """Parsed Integrated.214 layer, shared by the real and negative runs."""

    def __init__(self):
        self.audit = load_module("recipe_audit", AUDIT)
        self.helper = load_module("titanium_helper", HELPER)
        server = CANDIDATE / "ATM10-Expanded-Server.zip"
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        state = self.audit.load_state(server, OUTPUT_DIR / "layers-214.pickle")
        (self.base_recipes, self.expanded, _bt, self.tags, natural, _sp, script, _orem, _sc, package_sha) = state
        self.package_ok = package_sha == PINS[server]
        upstream = {p.relative_to(self.audit.UPSTREAM).as_posix(): p.read_text(encoding="utf-8", errors="replace")
                    for p in (self.audit.UPSTREAM / "kubejs/server_scripts").rglob("*.js")}
        with ZipFile(server) as archive:
            names = archive.namelist()
            overlay = {n: archive.read(n).decode("utf-8", "replace") for n in names
                       if n.startswith("overlay/kubejs/server_scripts/") and n.endswith(".js")}
            self.ironwood = {n: json.loads(archive.read(n)) for n in names
                             if re.search(r"atmx_knightmetal_[a-z]+_refit/data/.+/recipe/refit_ironwood_\w+\.json$", n)}
        ids, outputs, patterns, _ = self.audit.removal_rules({**upstream, **overlay})
        self.removed = (ids, outputs, patterns)
        supplement = {**self.helper.ie_supplement(self.tags, self.removed), **nc_supplement(self.tags, self.removed)}
        self.supplement = {i: r for i, r in supplement.items() if i[len("supplement:"):] not in self.expanded}
        mechanics = json.loads(MECHANICS.read_text(encoding="utf-8"))["sources"]
        self.seeds = natural | {row["item"] for row in mechanics} | script
        self.recipes0 = {**self.expanded, **self.supplement}
        self.alive0 = self.audit.obtainable(self.recipes0, self.tags, self.seeds)


def run_checks(ctx, arc, cool):
    failures, evidence = [], {}

    def check(condition, message):
        if not condition:
            failures.append(message)

    audit, helper, tags = ctx.audit, ctx.helper, ctx.tags
    # --- formats -------------------------------------------------------------------------
    native_arc = helper.native_json("ImmersiveEngineering-1.21.1-12.4.2-194.jar", "data/immersiveengineering/recipe/arcfurnace/")
    native_cool = helper.native_json("pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar", "data/pneumaticcraft/recipe/heat_frame_cooling/")
    arc_keys = set().union(*(r.keys() for r in native_arc.values()))
    cool_keys = set().union(*(r.keys() for r in native_cool.values())) | {"neoforge:conditions"}
    check(arc["type"] == "immersiveengineering:arc_furnace" and set(arc) <= arc_keys, "arc recipe format")
    check(cool["type"] == "pneumaticcraft:heat_frame_cooling" and set(cool) <= cool_keys, "cooling recipe format")
    check(len(arc["additives"]) <= 4, "Arc Furnace has four additive slots")
    check("secondaries" not in arc, "arc recipe must not add secondary output")
    check(cool.get("bonusMultiplier", 0) == 0 and cool.get("bonusLimit", 0) == 0, "cooling bonus must be zero")
    check(cool["output"].get("count", 1) == 1, "cooling must yield one ingot per hot ingot")
    check(cool["temperature"] <= max(r["temperature"] for r in native_cool.values()),
          "cooling temperature must not raise PneumaticCraft's global threshold")
    dust_in = arc["input"].get("count", 1) + len(arc["additives"])
    hot_out = sum(r.get("count", 1) for r in arc["results"] if r.get("id") == HOT_INGOT)
    check(hot_out < MI_MIXER_DUST_PER_BATCH and hot_out < dust_in,
          "free loop / bulk: arc batch must yield fewer hot ingots than the MI mixer batch (3) and than its dust inputs")
    for tag in ROUTE_INPUT_TAGS + ["c:slag"]:
        check(bool(tags.get(tag)), f"tag {tag} empty")
    with ZipFile(MODS / "Modern-Industrialization-2.5.12.jar") as archive:
        lang = json.loads(archive.read("assets/modern_industrialization/lang/en_us.json"))
    for item in (HOT_INGOT, INGOT):
        check(f"item.{item.replace(':', '.')}" in lang, f"{item} not registered")
    evidence["formats"] = {"arc_energy_rf": arc["energy"], "arc_time_ticks": arc["time"],
                           "arc_rf_per_tick": arc["energy"] // arc["time"], "arc_hot_ingots_per_batch": hot_out,
                           "mi_mixer_hot_ingots_per_same_dusts": MI_MIXER_DUST_PER_BATCH,
                           "cooling_threshold_k": cool["temperature"]}

    # --- collisions and removals -------------------------------------------------------
    plan = json.loads((COMPONENT / "proposed-plan.json").read_text(encoding="utf-8"))
    component = plan["components"][COMPONENT_KEY]
    destinations = [o["destination"] for o in component["overlays"]]
    for package in ("ATM10-Expanded-Server.zip", "ATM10-Expanded-Client.zip"):
        with ZipFile(CANDIDATE / package) as archive:
            names = archive.namelist()
        overlay_names = {n[len("overlay/"):] for n in names if n.startswith("overlay/")}
        check(not [d for d in destinations if d in overlay_names or d in names], f"destination collision in {package}")
        check(not any(NAMESPACE in n or "kanthal_arc_route" in n for n in names), f"namespace used in {package}")
    for identifier in (ARC_ID, COOL_ID):
        check(identifier not in ctx.expanded and identifier not in ctx.base_recipes, f"recipe ID collision {identifier}")
        check(identifier not in ctx.removed[0] and not any(p.search(identifier) for p in ctx.removed[2]),
              f"KubeJS removal matches {identifier}")
    check(not {HOT_INGOT, INGOT} & ctx.removed[1], "KubeJS removal withdraws kanthal outputs")
    for jar in [p for p in PINS if p.suffix == ".jar"]:
        with ZipFile(jar) as archive:
            check(not any(n.startswith(f"data/{NAMESPACE}/") for n in archive.namelist()), f"namespace in {jar.name}")

    # --- plan --------------------------------------------------------------------------
    prefix = COMPONENT.relative_to(ROOT).as_posix() + "/"
    files = sorted(p.relative_to(COMPONENT).as_posix() for sub in ("config", "kubejs")
                   for p in (COMPONENT / sub).rglob("*") if p.is_file())
    check(plan["parent"] == REQUIRED_PARENT, "plan parent")
    check(sorted(o["source"] for o in component["overlays"]) == sorted(prefix + f for f in files), "plan overlays")
    check(all(o["destination"] == o["source"][len(prefix):] for o in component["overlays"]), "plan destinations")
    check(component["depends_on"] == ["field-manual"], "depends_on")
    check(component["requires"] == {"immersiveengineering": "12.4.2-194", "pneumaticcraft": "8.2.24",
                                    "modern_industrialization": "2.5.12", "openloader": "21.1.5"}, "requires")

    # --- recipe graph --------------------------------------------------------------------
    arc_slots = [helper.ie_ingredient(arc["input"])] + [helper.ie_ingredient(a) for a in arc["additives"]]
    mine = {ARC_ID: {"source": "component", "slots": arc_slots, "outputs": {r["id"] for r in arc["results"]}},
            COOL_ID: {"source": "component", "slots": [helper.ie_ingredient(cool["input"])],
                      "outputs": {cool["output"]["id"]}}}
    recipes0, alive0 = ctx.recipes0, ctx.alive0
    recipes1 = {**recipes0, **mine}
    alive1 = audit.obtainable(recipes1, tags, ctx.seeds)
    lost = sorted(alive0 - alive1)
    check(not lost, f"route loses items {lost[:5]}")
    check(INGOT in alive1, "kanthal unreachable with route")

    def drop(recipes, predicate):
        return {i: r for i, r in recipes.items() if not predicate(i, r)}

    in_chain = lambda i, r: i in MI_KANTHAL_CHAIN
    stainless_alternative = STAINLESS_INGOT in audit.obtainable(
        drop(recipes0, lambda i, r: i in MI_STAINLESS_CHAIN), tags, ctx.seeds)
    check(stainless_alternative, "screening: stainless steel was expected to have a non-MI route")
    gap_before = INGOT in audit.obtainable(drop(recipes0, in_chain), tags, ctx.seeds)
    gap_after = INGOT in audit.obtainable(drop(recipes1, in_chain), tags, ctx.seeds)
    check(not gap_before, "gap witness: another kanthal chain already exists")
    check(gap_after, "route does not stand without the MI kanthal chain")
    # Kanthal coils serve the MI Electric Blast Furnace, so the route may use MI's cheap mixer
    # and macerator for stainless dust, but must not need any MI blast or cooling machine.
    mi_thermal = lambda i, r: i.startswith("modern_industrialization:") and re.search(
        r"blast_furnace|vacuum_freezer|heat_exchanger", i)
    mi_free = audit.obtainable(drop(recipes1, mi_thermal), tags, ctx.seeds)
    check(INGOT in mi_free, "route needs a Modern Industrialization blast or cooling recipe")

    family_items = {o for r in recipes1.values() for o in r["outputs"] if FAMILY in o}
    stripped = drop(recipes1, lambda i, r: i not in mine and bool(r["outputs"] & family_items))
    stripped_alive = audit.obtainable(stripped, tags, ctx.seeds)
    missing = [m for m in ROUTE_MACHINES if m not in stripped_alive]
    missing += [t for t in ROUTE_INPUT_TAGS if not set(tags.get(t, ())) & stripped_alive]
    check(not missing, f"route needs kanthal or is unreachable: {missing}")
    check(any(c in stripped_alive for c in COLD_SOURCES), "no cold source")
    check(INGOT in stripped_alive, "route needs kanthal to make kanthal")

    def members(slot):
        found = set()
        for kind, value in slot:
            found |= set(tags.get(value, ())) if kind == "tag" else {value}
        return found

    decompose = sorted(i for i, r in recipes1.items()
                       if any(members(s) & family_items for s in r["slots"])
                       and any(w in o and FAMILY not in o for o in r["outputs"] for w in CONSTITUENT_WORDS))
    check(not decompose, f"free loop: recipes decompose kanthal into constituents {decompose[:5]}")

    graph = defaultdict(set)
    for recipe in recipes1.values():
        for output in recipe["outputs"] & family_items:
            for slot in recipe["slots"]:
                graph[output] |= members(slot) & family_items
    components = [c for c in audit.strongly_connected(graph) if c & {HOT_INGOT, INGOT}]
    check(not [c for c in components if c - alive1], "blocking kanthal cycle")

    # --- stale Ironwood text ------------------------------------------------------------
    refits = {}
    for name, recipe in ctx.ironwood.items():
        base, result = recipe["base"]["item"], recipe["result"]["id"]
        slot = base.split("ironwood_")[-1]
        refits[name.split("/")[-1]] = f"{base} -> {result}"
        check(base.startswith("twilightforest:ironwood_") and result == f"twilightforest:knightmetal_{slot}",
              f"Ironwood refit {name} is not same-slot")
    armor = {"helmet", "chestplate", "leggings", "boots"}
    check(armor <= {k[len("refit_ironwood_"):-5] for k in refits}, "packaged Ironwood armor refits incomplete")

    evidence["reachability"] = {
        "recipes_without_route": len(recipes0), "recipes_with_route": len(recipes1),
        "supplement_recipes": len(ctx.supplement),
        "obtainable_without_route": len(alive0), "obtainable_with_route": len(alive1), "lost_items": lost,
        "kanthal_without_mi_chain": {"before": gap_before, "after": gap_after},
        "kanthal_without_mi_blast_or_cooling_recipes": INGOT in mi_free,
        "screened_stainless_has_non_mi_route": stainless_alternative,
        "soft_lock_strip_missing": missing, "decomposition_recipes": decompose,
        "kanthal_cycles": [sorted(c) for c in components if len(c) > 1],
    }
    evidence["ironwood_refits_in_214"] = refits
    return failures, evidence


def negative_fixture(arc, cool):
    arc, cool = copy.deepcopy(arc), copy.deepcopy(cool)
    arc["results"][0]["count"] = 12
    arc["additives"] += [{"tag": "c:dusts/kanthal"}, {"tag": "c:dusts/coal_coke"}, {"tag": "c:dusts/iron"}]
    cool["bonusMultiplier"], cool["bonusLimit"], cool["temperature"] = 0.5, 1.0, 300
    return arc, cool


def main():
    pins = {p.relative_to(ROOT).as_posix(): digest(p) for p in PINS}
    bad = [p for p, h in PINS.items() if pins[p.relative_to(ROOT).as_posix()] != h]
    if bad:
        raise SystemExit(f"pin mismatch: {bad}")
    ctx = Context()
    arc = json.loads(ARC_FILE.read_text(encoding="utf-8"))
    cool = json.loads(COOL_FILE.read_text(encoding="utf-8"))
    failures, evidence = run_checks(ctx, arc, cool)
    if not ctx.package_ok:
        failures.append("cached layer belongs to another package")
    neg_failures, _ = run_checks(ctx, *negative_fixture(arc, cool))
    expected_negative = ["Arc Furnace has four additive slots", "cooling bonus must be zero",
                         "cooling temperature must not raise PneumaticCraft's global threshold"]
    loop_flag = any(f.startswith("free loop") for f in neg_failures)
    negative_ok = all(e in neg_failures for e in expected_negative) and loop_flag
    if not negative_ok:
        failures.append(f"negative fixture did not fail as expected: {neg_failures}")
    evidence.update({"pins": pins, "negative_fixture_failures": neg_failures,
                     "component_files": {p.relative_to(COMPONENT).as_posix(): digest(p)
                                         for p in sorted(COMPONENT.rglob("*")) if p.is_file()},
                     "result": "FAIL" if failures else "PASS", "failures": failures})
    (OUTPUT_DIR / "verification.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    summary = {k: evidence[k] for k in ("result", "failures", "formats", "reachability", "negative_fixture_failures")}
    print(json.dumps(summary, indent=2))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
