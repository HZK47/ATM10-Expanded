"""Verify the native Ars Nouveau Atomic Alloy Apparatus recipe against its exact providers.

Run with: python -B development/experiments/claude-native-magic-workshop/build.py
Writes evidence.json beside this file. No Minecraft instance is launched.
"""

from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
BASE = run_path(str(ROOT / "development/experiments/paid-water-separator/build.py"))
require, invoke = BASE["require"], BASE["invoke"]
PACK = "config/openloader/packs/atmx_claude_native_magic_workshop"
RECIPE = PACK + "/data/atmx_magic_workshop/recipe/atomic_alloy_apparatus.json"
MCMETA = PACK + "/pack.mcmeta"
MALUM_ROUTE = ROOT / ("development/experiments/end-progression/expedition-eye-workshops/config/openloader/packs/"
                      "atmx_expedition_eye_workshops/data/atmx_expedition_eyes/recipe/magical_eye_infusion.json")
MODS = ROOT / "server/runtime/mods"
PINS = {
    "ars_nouveau-1.21.1-5.13.5.jar": "f2cf7ea99cf4cb3db1aa4e02c9ef3cdc8aff6ee65eb992f7b560e99741c0b904",
    "Mekanism-1.21.1-10.7.19.85.jar": "004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43",
}
INDUSTRIAL = "data/mekanism/recipe/metallurgic_infusing/alloy/atomic.json"
STOCK_CONTROL = "data/ars_nouveau/recipe/warp_scroll_copy.json"
MARKER = "PASS native Ars Nouveau Enchanting Apparatus codec, required fields, round trip and Malum contrast"


def digest(raw):
    return sha256(raw).hexdigest()


def expected_recipe():
    return {
        "neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "ars_nouveau"},
                                {"type": "neoforge:mod_loaded", "modid": "mekanism"}],
        "type": "ars_nouveau:enchanting_apparatus",
        "reagent": {"tag": "mekanism:alloys/reinforced"},
        "pedestalItems": [{"item": "ars_nouveau:manipulation_essence"}, {"item": "ars_nouveau:earth_essence"},
                          {"item": "ars_nouveau:abjuration_essence"}, {"item": "ars_nouveau:source_gem"}],
        "result": {"id": "mekanism:alloy_atomic", "count": 1},
        "sourceCost": 3000,
        "keepNbtOfReagent": False,
    }


def static_checks():
    """Compare the recipe with the pinned providers and prove the industrial option is unchanged."""
    for name, pin in PINS.items():
        require(digest((MODS / name).read_bytes()) == pin, f"Provider bytes differ: {name}")
    recipe = json.loads((SOURCE / RECIPE).read_bytes())
    require(recipe == expected_recipe(), "The recipe differs from the reviewed bill")
    require(json.loads((SOURCE / MCMETA).read_bytes())["pack"]["pack_format"] == 48, "Use the selected datapack format")
    facts = {}
    with ZipFile(MODS / "Mekanism-1.21.1-10.7.19.85.jar") as mekanism:
        raw = mekanism.read(INDUSTRIAL)
        facts[INDUSTRIAL] = digest(raw)
        industrial = json.loads(raw)
        require(industrial["type"] == "mekanism:metallurgic_infusing"
                and industrial["item_input"] == {"count": 1, "tag": "mekanism:alloys/reinforced"}
                and industrial["chemical_input"] == {"amount": 40, "tag": "mekanism:refined_obsidian"}
                and industrial["output"] == {"count": 1, "id": "mekanism:alloy_atomic"},
                "Industrial Atomic Alloy recipe changed")
        require(industrial["item_input"]["tag"] == recipe["reagent"]["tag"], "Earned reagent must match the industrial input")
        require(industrial["output"]["id"] == recipe["result"]["id"], "Both routes must make the same item")
        tag = mekanism.read("data/mekanism/tags/item/alloys/reinforced.json")
        facts["data/mekanism/tags/item/alloys/reinforced.json"] = digest(tag)
    with ZipFile(MODS / "ars_nouveau-1.21.1-5.13.5.jar") as ars:
        names = set(ars.namelist())
        for entry in recipe["pedestalItems"]:
            model = "assets/ars_nouveau/models/item/" + entry["item"].split(":")[1] + ".json"
            require(entry["item"].startswith("ars_nouveau:") and model in names, f"Unknown Ars item {entry['item']}")
        stock = ars.read(STOCK_CONTROL)
        facts[STOCK_CONTROL] = digest(stock)
        costs = [json.loads(ars.read(n))["sourceCost"] for n in names
                 if n.startswith("data/ars_nouveau/recipe/") and n.endswith(".json")
                 and json.loads(ars.read(n)).get("type") == "ars_nouveau:enchanting_apparatus"]
        require(max(costs) == 1000 and recipe["sourceCost"] == 3 * max(costs), "Repeat cost is three times the stock maximum")
    # The pack's own scripts must neither remove nor replace the industrial recipe.
    scripts = ROOT / "server/runtime/kubejs"
    for script in scripts.rglob("*.js"):
        text = script.read_text(encoding="utf-8", errors="replace")
        require("metallurgic_infusing/alloy/atomic" not in text, f"Pack script touches the industrial recipe: {script.name}")
    malum = json.loads(MALUM_ROUTE.read_bytes())
    require(malum["type"] == "malum:spirit_infusion" and malum["type"] != recipe["type"], "Malum contrast recipe changed")
    return facts, stock, malum


def native_fixture(scratch):
    classpath = os.pathsep.join((BASE["classpath"](scratch), *((MODS / name).as_posix() for name in PINS)))
    stock = scratch / "stock_control.json"
    with ZipFile(MODS / "ars_nouveau-1.21.1-5.13.5.jar") as ars:
        stock.write_bytes(ars.read(STOCK_CONTROL))
    args = scratch / "fixture.args"
    args.write_text(f'-Xmx256m\n--class-path "{classpath}"\n"{(SOURCE / "AtomicAlloyApparatusFixture.java").as_posix()}"\n'
                    f'"{(SOURCE / RECIPE).as_posix()}"\n"{stock.as_posix()}"\n"{MALUM_ROUTE.as_posix()}"\n', encoding="utf-8")
    text = invoke("java", "@" + str(args), cwd=scratch)
    require(MARKER in text, text)
    return MARKER


def main():
    facts, _, malum = static_checks()
    print("PASS pinned providers, unchanged industrial Atomic Alloy recipe, stock cost ceiling", flush=True)
    with TemporaryDirectory(prefix="magic-workshop-") as folder:
        witnessed = native_fixture(Path(folder))
    contrast = {
        "this_route": {"type": "ars_nouveau:enchanting_apparatus", "provider": "Ars Nouveau 5.13.5",
                       "station": "Enchanting Apparatus with four pedestals", "cost_currency": "Source (3,000, finite in this pack)",
                       "makes": "mekanism:alloy_atomic", "replaces_stage": "Metallurgic Infuser alloy step"},
        "existing_route": {"type": malum["type"], "provider": "Malum 1.8.2", "station": "Spirit Altar",
                           "cost_currency": "Eldritch and Wicked spirits plus Hex Ash", "makes": malum["result"]["id"],
                           "replaces_stage": "none; the End Remastered eye has no industrial recipe"},
    }
    proof = {"requirements": ["MAGIC-01", "COMP-01"], "recipe": RECIPE, "side": "both", "native_provider_sha256": PINS,
             "native_resources_sha256": facts, "fixture": witnessed, "contrast": contrast,
             "source_sha256": {name: digest((SOURCE / name).read_bytes())
                               for name in ("AtomicAlloyApparatusFixture.java", "build.py", RECIPE, MCMETA)},
             "minecraft_launched": False, "runtime_tests": "NOT RUN"}
    (SOURCE / "evidence.json").write_bytes((json.dumps(proof, indent=2, sort_keys=True) + "\n").encode())
    print(witnessed)


if __name__ == "__main__":
    main()
