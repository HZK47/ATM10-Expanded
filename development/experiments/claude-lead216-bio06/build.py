"""Build and statically verify the aquatic HNN cohort (BIO-06 themed aquatic challenge route).

Generates five ordinary Hostile Neural Networks 6.6.0 data models, English trivia and one entity-tag
script from cohort.json, then checks them against the exact Integrated.215 server archive and the
upstream closure: provider hashes, the HNN model codec and fee calls, the packaged wildlife
attunement guard, a positive natural spawn source, a direct unconditional single-roll loot branch for
every Fabricator output, and the absence of any existing model for the same entity or model ID.
No Mimic index is touched (the original 47 and the 20 Relics stay as shipped). Minecraft is not launched.

Usage: py -3.13 -B development/experiments/claude-lead216-bio06/build.py
Outputs: the committed kubejs/ overlay beside this file (created, or byte-checked if present),
         testing/claude-lead216-bio06/ (overlay ZIP and audit JSON).
"""
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
sys.path[:0] = [str(SOURCE.parent / "claude-wave-hnn"), str(ROOT / "development/tools")]
import coverage_audit  # noqa: E402  (read-only lane module, run as a script per project convention)
from build_release import write_zip  # noqa: E402

VERSION = "0.1.0"
BUILD = ROOT / "testing/claude-lead216-bio06"
OVERLAY_ZIP = BUILD / f"atmx-hnn-aquatic-routes-{VERSION}-overlay.zip"
AUDIT = BUILD / f"atmx-hnn-aquatic-routes-{VERSION}-audit.json"
PACKAGE_DIR = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.215"
ARCHIVES = {
    "ATM10-Expanded-Server.zip": "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6",
    "ATM10-Expanded-Client.zip": "a62504cb0ca37b52b94c83ac48688f9ef9700001d9831ff4a0772f2db621a750",
}
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
HNN = ROOT / "downloads/candidates/HostileNeuralNetworks-1.21.1-6.6.0.jar"
BWG = MODS / "Oh-The-Biomes-Weve-Gone-NeoForge-2.6.3.jar"
SUSHI = MODS / "sushigocrafting-1.21-0.6.7.jar"
GUARD = "overlay/mods/atm10-hnn-wildlife-0.1.1.jar"
PROVIDERS = {
    HNN.name: "e001ae03bf41c033c7fed28980ea1076d75086a4e5292e37627969cbaa5a26d6",
    BWG.name: "3195f394741510c3b51617f48d0fa9461284b5975e2f976857241f7f07792f11",
    SUSHI.name: "0a40528d2b95b212b3ea9ec7c890a5326bea0acab044d37bbc65413cb6aff25b",
    Path(GUARD).name: "264530981df2b0e4453828c14ff4982994d4fdecc88b4a4e7eae907a0a8e86ef",
}
JAVAP = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/javap.exe")
LANG = "kubejs/assets/atm10expanded_aquatic_routes/lang/en_us.json"
TAG_SCRIPT = "kubejs/server_scripts/atmx_hnn_aquatic_routes.js"
MODEL_PREFIX = "atm10expanded:ordinary/aquatic_"
SIM_FIELDS = ("entity", "name_color", "sim_cost", "input", "base_drop", "trivia", "fabricator_drops")
LOOT_JARS = {"minecraft": coverage_audit.VANILLA, "biomeswevegone": BWG, "sushigocrafting": SUSHI}


def require(condition, note):
    if not condition:
        raise ValueError(note)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(document):
    return (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode()


def model_id(row):
    return MODEL_PREFIX + row["entity"].split(":", 1)[1]


def overlay(rows):
    entries, trivia = {}, {}
    listing = ",\n".join(f"        '{entity}'" for entity in sorted(row["entity"] for row in rows))
    # The packaged atm10-hnn-wildlife guard reads this tag: blank-model attunement then needs a
    # real player and a living NATURAL or CHUNK_GENERATION specimen.
    entries[TAG_SCRIPT] = ("ServerEvents.tags('entity_type', event => {\n"
                           "    event.add('atm10expanded:hnn_wildlife', [\n" + listing + "\n    ])\n})\n").encode()
    for row in rows:
        path = model_id(row).split(":", 1)[1]
        key = "atm10expanded.hnn.trivia." + path.replace("/", ".")
        trivia[key] = row["trivia"]
        entries[f"kubejs/data/atm10expanded/data_models/{path}.json"] = json_bytes({
            "entity": row["entity"], "name_color": row["name_color"], "sim_cost": row["simulation_fe_per_tick"],
            "input": {"item": "hostilenetworks:prediction_matrix"},
            "base_drop": {"id": "hostilenetworks:overworld_prediction", "count": 1},
            "trivia": key, "fabricator_drops": [{"id": item, "count": 1} for item in row["outputs"]],
        })
    entries[LANG] = json_bytes(dict(sorted(trivia.items())))
    return entries


def bytecode(jar, name):
    return subprocess.run([str(JAVAP), "-classpath", str(jar), "-p", "-c", name], check=True,
                          capture_output=True, text=True, encoding="utf-8", timeout=30).stdout


def verify_native(guard_path):
    hnn = "dev.shadowsoffire.hostilenetworks."
    schema = bytecode(HNN, hnn + "data.EntityDataModel")
    require(all(re.search(r"// String " + field + r"\s*$", schema, re.MULTILINE) for field in SIM_FIELDS),
            "Different HNN 6.6.0 data model codec")
    native = {
        "SimChamberTileEntity": ("matchesModelInput:", "ItemStack.shrink:", "DataModel.simCost:", "setEnergy:"),
        "LootFabTileEntity": ("DataModel.fabDrops:", "ItemStack.shrink:", "getEnergyStored:", "setEnergy:"),
    }
    for name, calls in native.items():
        code = bytecode(HNN, hnn + "tile." + name)
        require(all(call in code for call in calls), "Different native fee or output interface: " + name)
    guard = bytecode(guard_path, "atm10expanded.hnn.WildlifeAttunement")
    tokens = ("hnn_wildlife", "EventPriority.HIGH", "FakePlayer", "Mob.isAlive:", "MobSpawnType.NATURAL",
              "MobSpawnType.CHUNK_GENERATION", "setCanceled:", "BLANK_DATA_MODEL")
    require(all(token in guard for token in tokens), "Different natural attunement guard")
    return {"hnn_codec_fields": list(SIM_FIELDS), "guard_tokens": list(tokens)}


def count_bounds(entry):
    for function in entry.get("functions", []):
        if function.get("function") == "minecraft:set_count":
            count = function["count"]
            if isinstance(count, (int, float)):
                return [count, count]
            require(count.get("type") == "minecraft:uniform", "Unsupported loot count provider")
            return [count["min"], count["max"]]
    return [1, 1]


def verify_row(row, jars, index, registry):
    entity = row["entity"]
    namespace, path = entity.split(":")
    require(entity in registry and registry[entity]["category"] != "misc",
            "Entity absent from the historical registry witness: " + entity)
    spawns = sorted(index.spawns.get(entity, ()))
    require(spawns, "No positive natural spawn source: " + entity)
    loot_member = f"data/{namespace}/loot_table/entities/{path}.json"
    loot_raw = jars[namespace].read(loot_member)
    loot = json.loads(loot_raw)
    require(loot.get("type") == "minecraft:entity", "Unexpected loot table type: " + loot_member)
    branches = {}
    for item in row["outputs"]:
        matches = [(pool, entry) for pool in loot["pools"] for entry in pool["entries"]
                   if entry.get("type") == "minecraft:item" and entry.get("name") == item
                   and not pool.get("conditions") and not entry.get("conditions")]
        require(len(matches) == 1, "Expected one unconditional native loot branch for " + item)
        pool, entry = matches[0]
        bounds = count_bounds(entry)
        require(pool["rolls"] == 1 and not pool.get("bonus_rolls") and bounds[1] >= 1,
                "Fabricator count 1 exceeds the native single-roll drop for " + item)
        branches[item] = {"rolls": pool["rolls"], "count": bounds}
    return {"entity": entity, "model": model_id(row), "simulation_fe_per_tick": row["simulation_fe_per_tick"],
            "fabricator_outputs_count_1": row["outputs"], "spawn_sources": spawns, "loot_table": loot_member,
            "loot_sha256": digest(loot_raw), "native_branches": branches}


def freeze(path, raw):
    """Write once; a later build must reproduce identical bytes."""
    if path.exists():
        require(path.read_bytes() == raw, "Existing output differs, bump the version instead: " + str(path))
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)


def main():
    rows = json.loads((SOURCE / "cohort.json").read_bytes())
    require(len(rows) == 5 and len({row["entity"] for row in rows}) == 5
            and all(0 < row["simulation_fe_per_tick"] <= 256 and re.fullmatch(r"#[0-9A-F]{6}", row["name_color"])
                    and row["outputs"] and row["trivia"] for row in rows), "Expected five distinct finite rows")
    for name, expected in ARCHIVES.items():
        require(digest((PACKAGE_DIR / name).read_bytes()) == expected, "Unexpected Integrated.215 archive: " + name)
    with zipfile.ZipFile(PACKAGE_DIR / "ATM10-Expanded-Server.zip") as server:
        lock = json.loads(server.read("release-lock.json"))
        guard_raw = server.read(GUARD)
        # Models added after the Integrated.205 index (the overlay carries every later data model).
        later = {}
        for member in server.namelist():
            if re.search(r"data/[^/]+/data_models/.+\.json$", member):
                data = json.loads(server.read(member).decode("utf-8-sig"))
                for entity in coverage_audit.model_entities(data):
                    later[entity] = member
    require((lock["minecraft"], lock["neoforge"]) == ("1.21.1", "21.1.266"), "Unexpected platform")
    require(any(entry["filename"] == HNN.name and entry["sha256"] == PROVIDERS[HNN.name]
                for entry in lock["replacements"]), "Integrated.215 does not select HNN 6.6.0")
    baseline = {Path(entry["path"]).name for entry in lock["baseline_server_jars"]}
    require({BWG.name, SUSHI.name} <= baseline, "Providers are not unchanged baseline server JARs")
    for path in (HNN, BWG, SUSHI):
        require(digest(path.read_bytes()) == PROVIDERS[path.name], "Unexpected provider bytes: " + path.name)
    require(digest(guard_raw) == PROVIDERS[Path(GUARD).name], "Unexpected packaged wildlife guard")

    BUILD.mkdir(parents=True, exist_ok=True)
    guard_path = BUILD / Path(GUARD).name
    if not guard_path.exists():
        guard_path.write_bytes(guard_raw)
    require(digest(guard_path.read_bytes()) == PROVIDERS[Path(GUARD).name], "Guard copy changed")
    native = verify_native(guard_path)

    index, _ = coverage_audit.collect()
    covered = {entity: model for model, record in index.models.items() for entity in record["entities"]}
    collisions = {row["entity"]: covered.get(row["entity"]) or later[row["entity"]]
                  for row in rows if row["entity"] in covered or row["entity"] in later}
    collisions.update({model_id(row): "model ID" for row in rows if model_id(row) in index.models})
    require(not collisions, f"Existing model coverage collides: {collisions}")

    registry = json.loads(coverage_audit.REGISTRY.read_text(encoding="utf-8"))
    jars = {name: zipfile.ZipFile(path) for name, path in LOOT_JARS.items()}
    verified = [verify_row(row, jars, index, registry) for row in rows]

    entries = overlay(rows)
    for relative, raw in entries.items():
        freeze(SOURCE / relative, raw)
    tmp = BUILD / (OVERLAY_ZIP.name + ".tmp")
    tmp.unlink(missing_ok=True)
    write_zip(tmp, entries)
    zipped = tmp.read_bytes()
    tmp.unlink()
    freeze(OVERLAY_ZIP, zipped)
    audit = {
        "component": "hnn-aquatic-routes", "version": VERSION, "requirements": ["BIO-06"],
        "baseline": "0.1.0-dev.integrated.215", "archives_sha256": ARCHIVES, "providers_sha256": PROVIDERS,
        "native_interfaces": native, "overlay_zip_sha256": digest(zipped),
        "entries_sha256": {path: digest(raw) for path, raw in sorted(entries.items())},
        "source_sha256": {name: digest((SOURCE / name).read_bytes()) for name in ("cohort.json", "build.py")},
        "existing_models_indexed": len(index.models), "later_overlay_model_entities": len(later),
        "verified_models": verified, "mimic_indices_changed": False, "minecraft_launched": False,
        "pending_runtime": ["KubeJS tag load", "HNN registry decode and client sync", "natural blank-model attunement",
                            "Simulation Chamber and Loot Fabricator production"],
    }
    AUDIT.write_bytes(json_bytes(audit))
    print(f"PASS {len(verified)} models against Integrated.215, HNN 6.6.0 codec and wildlife guard")
    print(f"PASS overlay {digest(zipped)}")
    print(AUDIT)


if __name__ == "__main__":
    main()
