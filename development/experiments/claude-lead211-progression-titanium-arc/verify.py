"""Detached verification for the Titanium Arc Route (PROG-01, RES-02).

Reads the exact Integrated.211 packages and pinned jars, then checks:

1. Every external input matches its pinned SHA-256.
2. Both new recipes use only fields of their native formats, existing tags and items,
   and no bonus or secondary output. The Heat Frame threshold does not raise the
   PneumaticCraft global cooling threshold.
3. No recipe ID, overlay destination or namespace collides with Integrated.211, and no
   KubeJS removal in the package withdraws the new recipes.
4. Full recipe-graph reachability on the Integrated.211 layer, built by the pinned
   claude-wave-progression recipe audit and supplemented with the Immersive Engineering
   recipes that audit cannot parse (tag outputs and fluid-bearing machines):
   - adding the two recipes loses no obtainable item;
   - without them, no pre-nuclear route makes finished titanium once the Modern
     Industrialization blast and cooling recipes are taken away (the gap);
   - with them, finished titanium is reachable in that case (the alternative);
   - every input and machine of the new route stays obtainable with every
     titanium-producing recipe removed (no soft-lock or cycle through titanium);
   - every strongly connected component that holds a new output is entered from outside.
5. The route model passes the shared progression checker with each family omitted.
6. proposed-plan.json lists exactly the component files with the required parent.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-lead211-progression-titanium-arc/verify.py
"""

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
OUTPUT_DIR = ROOT / "testing/claude-lead211-progression"
CANDIDATE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.211"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"

PINS = {
    CANDIDATE / "ATM10-Expanded-Server.zip": "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb",
    CANDIDATE / "ATM10-Expanded-Client.zip": "34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba",
    ROOT / "development/experiments/claude-wave-progression/tools/recipe_audit.py": "b1df4fcd38cd7269d9919f7f3027453f823dd5b8e9404e4a19b86d7dbd0a94e2",
    ROOT / "development/experiments/claude-wave-progression/tools/mechanic_sources.json": "01db8f36837766e95cfadf56e02d7aa9600fd572f57d92402bd856d79d7117ed",
    ROOT / "development/tools/check_progression_routes.py": "0833862a192ece1f657a042e6afadfed1fac7123df88f0699e0f329890887b48",
    MODS / "ImmersiveEngineering-1.21.1-12.4.2-194.jar": "45942985a4a4aebf265b8e22a0c54a96208637471f36f2532ff5d4911322debc",
    MODS / "pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar": "03fa26883002b4252ec669a277b6fecf3367284e333a2165178fd236056f0b15",
    MODS / "Modern-Industrialization-2.5.12.jar": "56f59a5a4481c98d44fa1c582e577b7324e43788227cab5ba66b5b17eeab5262",
    MODS / "OpenLoader-neoforge-1.21.1-21.1.5.jar": "c0becabbb2d45c254e959d3a26a0237dacdfccb7cde85de98c4b863057e842ff",
}
REQUIRED_PARENT = {
    "version": "0.1.0-preview.20",
    "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
    "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f",
}

NAMESPACE = "atmx_titanium_arc_route"
PACK = COMPONENT / "config/openloader/packs" / NAMESPACE
ARC_FILE = PACK / f"data/{NAMESPACE}/recipe/arc_furnace/titanium_hot_ingot_from_raw.json"
COOL_FILE = PACK / f"data/{NAMESPACE}/recipe/heat_frame_cooling/titanium_hot_ingot.json"
ARC_ID = f"{NAMESPACE}:arc_furnace/titanium_hot_ingot_from_raw"
COOL_ID = f"{NAMESPACE}:heat_frame_cooling/titanium_hot_ingot"
MANUAL_ENTRY = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/titanium_arc_route.json"

HOT_INGOT = "modern_industrialization:titanium_hot_ingot"
INGOT = "modern_industrialization:titanium_ingot"
# Pre-existing producers of the hot ingot and of finished titanium from a hot ingot.
MI_TITANIUM_ROUTE = {
    "modern_industrialization:materials/blast_furnace/titanium_from_raw",
    "modern_industrialization:materials/titanium/blast_furnace/dust",
    "modern_industrialization:materials/titanium/vacuum_freezer/hot_ingot",
    "modern_industrialization:materials/titanium/heat_exchanger/hot_ingot",
}
# The NuclearCraft particle-accelerator route is Era V and is reported separately.
NUCLEAR_TITANIUM_ROUTE = {"nuclearcraft:target_chamber/neutron_chromium_alpha_titanium"}
# Items the new route needs besides its recipe inputs: Arc Furnace multiblock parts,
# electrodes, the Heat Frame and a cold source.
ROUTE_MACHINES = [
    "immersiveengineering:heavy_engineering", "immersiveengineering:light_engineering",
    "immersiveengineering:rs_engineering", "immersiveengineering:steel_scaffolding_standard",
    "immersiveengineering:sheetmetal_steel", "immersiveengineering:slab_sheetmetal_steel",
    "minecraft:cauldron", "immersiveengineering:graphite_electrode",
    "pneumaticcraft:heat_frame", "minecraft:chest", "minecraft:furnace",
]
COLD_SOURCES = ["minecraft:ice", "minecraft:packed_ice", "minecraft:blue_ice", "pneumaticcraft:vortex_tube"]
IE_TYPES = {"arc_furnace", "coke_oven", "crusher", "squeezer", "bottling_machine", "metal_press",
            "alloy", "blast_furnace", "sawmill", "blueprint", "fermenter", "mixer", "refinery"}

failures = []
evidence = {}


def check(condition, message):
    if not condition:
        failures.append(message)
    return condition


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_pins():
    rows = {}
    for path, expected in PINS.items():
        actual = digest(path) if path.exists() else None
        rows[path.relative_to(ROOT).as_posix()] = actual
        check(actual == expected, f"pin mismatch {path}: {actual} != {expected}")
    evidence["pins"] = rows
    if failures:
        raise SystemExit("\n".join(failures))


# --- Immersive Engineering supplement -------------------------------------------------

def ie_ingredient(node):
    """Return (kind, value) alternatives of one IE ingredient, unwrapping basePredicate."""
    if isinstance(node, dict) and "basePredicate" in node:
        node = node["basePredicate"]
    if isinstance(node, list):
        return [alt for child in node for alt in ie_ingredient(child)]
    if isinstance(node, dict):
        if isinstance(node.get("tag"), str):
            return [("tag", node["tag"])]
        for key in ("item", "id"):
            if isinstance(node.get(key), str):
                return [("item", node[key])]
    return []


def ie_outputs(node, tags):
    found = set()
    for kind, value in ie_ingredient(node):
        found |= set(tags.get(value, ())) if kind == "tag" else {value}
    return found


def ie_supplement(tags, removed):
    """Parse the pinned IE jar's machine recipes that the audit drops."""
    recipes = {}
    removed_ids, removed_outputs, removed_patterns = removed
    with ZipFile(MODS / "ImmersiveEngineering-1.21.1-12.4.2-194.jar") as archive:
        for name in archive.namelist():
            match = re.match(r"^data/immersiveengineering/recipe/(.+)\.json$", name)
            if not match:
                continue
            recipe = json.loads(archive.read(name))
            kind = str(recipe.get("type", "")).split(":")[-1]
            if kind not in IE_TYPES:
                continue
            identifier = "immersiveengineering:" + match.group(1)
            if identifier in removed_ids or any(p.search(identifier) for p in removed_patterns):
                continue
            slots = []
            for key in ("input", "inputs", "additives"):
                for entry in recipe.get(key, []) if isinstance(recipe.get(key), list) else (
                        [recipe[key]] if key in recipe else []):
                    alternatives = ie_ingredient(entry)
                    if alternatives:
                        slots.append(alternatives)
            outputs = set()
            for key in ("result", "results", "slag"):
                value = recipe.get(key)
                for entry in value if isinstance(value, list) else ([value] if value else []):
                    outputs |= ie_outputs(entry, tags)
            for secondary in recipe.get("secondaries", []):
                outputs |= ie_outputs(secondary.get("output"), tags)
            if outputs and not outputs & removed_outputs:
                recipes["supplement:" + identifier] = {"source": "ie-supplement", "slots": slots, "outputs": outputs}
    return recipes


# --- Component recipes ------------------------------------------------------------------

def component_recipes():
    arc = json.loads(ARC_FILE.read_text(encoding="utf-8"))
    cool = json.loads(COOL_FILE.read_text(encoding="utf-8"))
    arc_slots = [ie_ingredient(arc["input"])] + [ie_ingredient(a) for a in arc["additives"]]
    return arc, cool, {
        ARC_ID: {"source": "component", "slots": arc_slots,
                 "outputs": {r["id"] for r in arc["results"]}},
        COOL_ID: {"source": "component", "slots": [[("item", cool["input"]["item"])]],
                  "outputs": {cool["output"]["id"]}},
    }


def native_json(jar, prefix):
    with ZipFile(MODS / jar) as archive:
        return {n: json.loads(archive.read(n)) for n in archive.namelist()
                if n.startswith(prefix) and n.endswith(".json")}


def check_formats(arc, cool, tags):
    native_arc = native_json("ImmersiveEngineering-1.21.1-12.4.2-194.jar", "data/immersiveengineering/recipe/arcfurnace/")
    native_cool = native_json("pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar", "data/pneumaticcraft/recipe/heat_frame_cooling/")
    arc_keys = set().union(*(r.keys() for r in native_arc.values()))
    cool_keys = set().union(*(r.keys() for r in native_cool.values())) | {"neoforge:conditions"}
    check(arc["type"] == "immersiveengineering:arc_furnace", "arc recipe type")
    check(set(arc) <= arc_keys, f"arc recipe has non-native keys {set(arc) - arc_keys}")
    check(cool["type"] == "pneumaticcraft:heat_frame_cooling", "cooling recipe type")
    check(set(cool) <= cool_keys, f"cooling recipe has non-native keys {set(cool) - cool_keys}")
    check("secondaries" not in arc, "arc recipe must not add secondary output")
    check([r.get("count", 1) for r in arc["results"]] == [1], "arc recipe yields exactly one hot ingot")
    check(cool["output"].get("count", 1) == 1, "cooling recipe yields exactly one ingot")
    check(cool.get("bonusMultiplier", 0) == 0 and cool.get("bonusLimit", 0) == 0, "cooling bonus must be zero")
    thresholds = [r.get("temperature") for r in native_cool.values()]
    check(cool["temperature"] <= max(thresholds),
          "cooling temperature must not raise PneumaticCraft's global threshold")
    # Native item-output form in the same jar (insulating_glass, netherite_scrap use id/count).
    check(any("id" in r for recipe in native_arc.values() for r in recipe.get("results", [])),
          "native arc recipes use id outputs")
    for tag in ("c:raw_materials/titanium", "c:dusts/coal_coke", "c:slag"):
        check(bool(tags.get(tag)), f"tag {tag} is empty in Integrated.211")
    with ZipFile(MODS / "Modern-Industrialization-2.5.12.jar") as archive:
        lang = json.loads(archive.read("assets/modern_industrialization/lang/en_us.json"))
    for item in (HOT_INGOT, INGOT):
        check(f"item.{item.replace(':', '.')}" in lang, f"{item} is not registered by the pinned jar")
    for jar, mod_id in (("ImmersiveEngineering-1.21.1-12.4.2-194.jar", "immersiveengineering"),
                        ("pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar", "pneumaticcraft"),
                        ("Modern-Industrialization-2.5.12.jar", "modern_industrialization")):
        with ZipFile(MODS / jar) as archive:
            toml = archive.read("META-INF/neoforge.mods.toml").decode("utf-8", "replace")
        check(f'modId="{mod_id}"' in toml.replace(" ", ""), f"{jar} does not declare {mod_id}")
    for recipe in (arc, cool):
        for condition in recipe["neoforge:conditions"]:
            check(condition["type"] == "neoforge:mod_loaded" and condition["modid"] in
                  {"immersiveengineering", "pneumaticcraft", "modern_industrialization"}, "unexpected condition")
    evidence["formats"] = {"pnc_global_threshold_k": max(thresholds), "component_threshold_k": cool["temperature"],
                           "arc_energy_rf": arc["energy"], "arc_time_ticks": arc["time"],
                           "arc_rf_per_tick": arc["energy"] // arc["time"]}


def check_collisions(state_recipes, base_recipes, supplement):
    destinations = [o["destination"] for o in plan_component()["overlays"]]
    for package in ("ATM10-Expanded-Server.zip", "ATM10-Expanded-Client.zip"):
        with ZipFile(CANDIDATE / package) as archive:
            names = archive.namelist()
        overlay_names = {n[len("overlay/"):] for n in names if n.startswith("overlay/")}
        clashes = [d for d in destinations if d in overlay_names or d in names]
        check(not clashes, f"overlay destination collision in {package}: {clashes}")
        check(not any(NAMESPACE in n or "titanium_arc_route" in n for n in names),
              f"namespace already used in {package}")
    for identifier in (ARC_ID, COOL_ID):
        check(identifier not in state_recipes and identifier not in base_recipes and
              "supplement:" + identifier not in supplement, f"recipe ID collision {identifier}")
    for jar in PINS:
        if jar.suffix == ".jar":
            with ZipFile(jar) as archive:
                check(not any(n.startswith(f"data/{NAMESPACE}/") for n in archive.namelist()),
                      f"namespace present in {jar.name}")


def check_removals(removed, outputs):
    removed_ids, removed_outputs, removed_patterns = removed
    for identifier in (ARC_ID, COOL_ID):
        check(identifier not in removed_ids and not any(p.search(identifier) for p in removed_patterns),
              f"a KubeJS removal matches {identifier}")
    check(not outputs & removed_outputs, f"a KubeJS removal withdraws {outputs & removed_outputs}")


# --- Reachability -----------------------------------------------------------------------

def graph_checks(audit, recipes0, mine, tags, seeds):
    alive0 = audit.obtainable(recipes0, tags, seeds)
    recipes1 = {**recipes0, **mine}
    alive1 = audit.obtainable(recipes1, tags, seeds)
    lost = sorted(alive0 - alive1)
    check(not lost, f"adding the route loses items: {lost[:10]}")
    check(HOT_INGOT in alive1 and INGOT in alive1, "titanium unreachable with the route")

    def without(recipes, removed_ids):
        return {i: r for i, r in recipes.items() if i not in removed_ids}

    pre_nuclear_removed = MI_TITANIUM_ROUTE | NUCLEAR_TITANIUM_ROUTE
    gap_alive = audit.obtainable(without(recipes0, pre_nuclear_removed), tags, seeds)
    alt_alive = audit.obtainable(without(recipes1, pre_nuclear_removed), tags, seeds)
    mi_only_alive = audit.obtainable(without(recipes0, NUCLEAR_TITANIUM_ROUTE), tags, seeds)
    check(INGOT not in gap_alive, "gap witness: another pre-nuclear titanium route already exists")
    check(INGOT in alt_alive and HOT_INGOT in alt_alive, "route does not stand without Modern Industrialization recipes")
    check(INGOT in mi_only_alive, "native Modern Industrialization route must remain")

    # Soft-lock check: strip every titanium-producing recipe except the new pair.
    titanium_items = {o for r in recipes1.values() for o in r["outputs"] if "titanium" in o}
    stripped = {i: r for i, r in recipes1.items() if i in mine or not r["outputs"] & titanium_items}
    stripped_alive = audit.obtainable(stripped, tags, seeds)
    raw = sorted(tags.get("c:raw_materials/titanium", ()))
    coke = sorted(tags.get("c:dusts/coal_coke", ()))
    check(any(item in stripped_alive for item in raw), "raw titanium needs titanium")
    check(any(item in stripped_alive for item in coke), "coke dust needs titanium")
    missing_machines = [m for m in ROUTE_MACHINES if m not in stripped_alive]
    check(not missing_machines, f"route machines need titanium or are unreachable: {missing_machines}")
    check(any(c in stripped_alive for c in COLD_SOURCES), "no cold source without titanium")
    check(INGOT in stripped_alive, "route needs titanium to make titanium")

    # Strongly connected components through the new outputs must be entered from outside.
    graph = defaultdict(set)
    for recipe in recipes1.values():
        if not recipe["outputs"] & titanium_items:
            continue
        inputs = set()
        for slot in recipe["slots"]:
            for kind, value in slot:
                inputs |= set(tags.get(value, ())) if kind == "tag" else {value}
        for output in recipe["outputs"] & titanium_items:
            graph[output] |= inputs & titanium_items
    components = [c for c in audit.strongly_connected(graph) if c & {HOT_INGOT, INGOT}]
    blocking = [sorted(c) for c in components if c - alive1]
    check(not blocking, f"blocking cycle through titanium: {blocking}")

    evidence["reachability"] = {
        "recipes_without_route": len(recipes0),
        "recipes_with_route": len(recipes1),
        "obtainable_without_route": len(alive0),
        "obtainable_with_route": len(alive1),
        "lost_items": lost,
        "gained_items": sorted(alive1 - alive0),
        "titanium_ingot_without_mi_and_nuclear_routes": {"before": INGOT in gap_alive, "after": INGOT in alt_alive},
        "titanium_ingot_with_only_mi_route": INGOT in mi_only_alive,
        "soft_lock_strip": {"removed_titanium_recipes": len(recipes1) - len(stripped),
                            "route_machines_obtainable": [m for m in ROUTE_MACHINES if m in stripped_alive],
                            "cold_sources_obtainable": [c for c in COLD_SOURCES if c in stripped_alive],
                            "titanium_ingot_obtainable": INGOT in stripped_alive},
        "titanium_cycles": [sorted(c) for c in components if len(c) > 1],
    }


def route_model_checks():
    checker = load_module("check_progression_routes", ROOT / "development/tools/check_progression_routes.py")
    scenario = json.loads((COMPONENT / "titanium_routes.json").read_text(encoding="utf-8"))["scenarios"][0]
    expectations = {
        "all": (set(), True),
        "no_mi_blast_or_cooling": ({"mi_kanthal_blast_furnace", "mi_hot_ingot_cooling", "manganese_sulfuric_solution"}, True),
        "arc_then_mi_freezer": ({"mi_kanthal_blast_furnace", "pnc_compressed_iron"}, True),
        "mi_blast_then_heat_frame": ({"ie_steel_works", "mi_hot_ingot_cooling"}, True),
        "mi_only": ({"ie_steel_works", "pnc_compressed_iron", "cold_source"}, True),
        "no_furnace_family": ({"ie_steel_works", "mi_kanthal_blast_furnace"}, False),
    }
    rows = {}
    for name, (omitted, expected) in expectations.items():
        result = checker.resolve(scenario, omitted, include_depth=True)
        reached = all(t["reachable"] for t in result["targets"].values())
        check(reached == expected, f"route model case {name}: reachable={reached}, expected {expected}")
        rows[name] = {"omitted": sorted(omitted), "all_targets_reachable": reached,
                      "titanium_first_route": result["targets"][INGOT]["first_route"]}
    evidence["route_model"] = rows


# --- Plan -------------------------------------------------------------------------------

def plan_component():
    plan = json.loads((COMPONENT / "proposed-plan.json").read_text(encoding="utf-8"))
    return plan["components"]["titanium-arc-route"]


def check_plan():
    plan = json.loads((COMPONENT / "proposed-plan.json").read_text(encoding="utf-8"))
    check(plan["parent"] == REQUIRED_PARENT, "plan parent differs from the required preview.20 parent")
    component = plan["components"]["titanium-arc-route"]
    prefix = COMPONENT.relative_to(ROOT).as_posix() + "/"
    files = sorted(p.relative_to(COMPONENT).as_posix() for p in (COMPONENT / "config").rglob("*") if p.is_file())
    files += sorted(p.relative_to(COMPONENT).as_posix() for p in (COMPONENT / "kubejs").rglob("*") if p.is_file())
    sources = [o["source"] for o in component["overlays"]]
    check(sorted(sources) == sorted(prefix + f for f in files), "plan overlays must list exactly the component files")
    for overlay in component["overlays"]:
        check(overlay["destination"] == overlay["source"][len(prefix):], f"destination mismatch {overlay}")
    destinations = [o["destination"] for o in component["overlays"]]
    check(len(set(destinations)) == len(destinations), "duplicate destinations")
    check(component["requires"] == {"immersiveengineering": "12.4.2-194", "pneumaticcraft": "8.2.24",
                                    "modern_industrialization": "2.5.12", "openloader": "21.1.5"},
          "requires pins differ")
    check(component["depends_on"] == ["field-manual"], "depends_on differs")
    evidence["component_files"] = {f: digest(COMPONENT / f) for f in files}


def main():
    check_pins()
    audit = load_module("recipe_audit", ROOT / "development/experiments/claude-wave-progression/tools/recipe_audit.py")
    server = CANDIDATE / "ATM10-Expanded-Server.zip"
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    state = audit.load_state(server, OUTPUT_DIR / "layers-211.pickle")
    (base_recipes, expanded_recipes, _base_tags, tags, natural, _script, expanded_script,
     _overlay_removals, _sources, package_sha) = state
    check(package_sha == PINS[server], "cached state belongs to another package")

    upstream_scripts = {p.relative_to(audit.UPSTREAM).as_posix(): p.read_text(encoding="utf-8", errors="replace")
                        for p in (audit.UPSTREAM / "kubejs/server_scripts").rglob("*.js")}
    with ZipFile(server) as archive:
        overlay_scripts = {n: archive.read(n).decode("utf-8", "replace") for n in archive.namelist()
                           if n.startswith("overlay/kubejs/server_scripts/") and n.endswith(".js")}
    ids, outputs, patterns, _ = audit.removal_rules({**upstream_scripts, **overlay_scripts})
    removed = (ids, outputs, patterns)

    supplement = {i: r for i, r in ie_supplement(tags, removed).items()
                  if i[len("supplement:"):] not in expanded_recipes}
    arc, cool, mine = component_recipes()
    check_formats(arc, cool, tags)
    check_plan()
    check_collisions(expanded_recipes, base_recipes, supplement)
    check_removals(removed, {HOT_INGOT, INGOT})

    mechanics = json.loads((ROOT / "development/experiments/claude-wave-progression/tools/mechanic_sources.json")
                           .read_text(encoding="utf-8"))["sources"]
    seeds = natural | {row["item"] for row in mechanics} | expanded_script
    recipes0 = {**expanded_recipes, **supplement}
    evidence["ie_supplement_recipes"] = len(supplement)
    graph_checks(audit, recipes0, mine, tags, seeds)
    route_model_checks()

    evidence["result"] = "FAIL" if failures else "PASS"
    evidence["failures"] = failures
    (OUTPUT_DIR / "verification.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: evidence[k] for k in ("result", "failures", "formats", "route_model")}, indent=2))
    print(json.dumps({k: v for k, v in evidence["reachability"].items() if k != "gained_items"}, indent=2))
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
