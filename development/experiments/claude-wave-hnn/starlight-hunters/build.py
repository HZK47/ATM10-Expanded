"""Build and statically verify the Starlight hunters HNN cohort (BIO-01, BIO-02).

Generates seven ordinary Hostile Neural Networks 6.6.0 data models, their English trivia and one
entity-tag script from cohort.json, then checks them against the exact Integrated.205 server
closure: provider hashes, the native HNN model codec and fee calls, the packaged wildlife
attunement guard, positive natural biome habitats, a direct unconditional loot branch for every
Fabricator output, registered item and entity names, and the absence of any existing model for
the same entity or model ID. Minecraft is not launched.

Usage: py -3.13 -B development/experiments/claude-wave-hnn/starlight-hunters/build.py
Outputs: the committed kubejs/ overlay beside this file (created, or byte-checked if present),
         testing/claude-wave-hnn/starlight-hunters-build/ (overlay ZIP and audit JSON).
"""
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
LANE = SOURCE.parent
ROOT = LANE.parents[2]
sys.path[:0] = [str(LANE), str(ROOT / "development/tools")]
import coverage_audit  # noqa: E402  (lane-local module, run as a script per project convention)
from build_release import write_zip  # noqa: E402

VERSION = "0.1.0"
BUILD = ROOT / "testing/claude-wave-hnn/starlight-hunters-build"
OVERLAY_ZIP = BUILD / f"atmx-hnn-starlight-hunters-{VERSION}-overlay.zip"
AUDIT = BUILD / f"atmx-hnn-starlight-hunters-{VERSION}-audit.json"
PACKAGE_DIR = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.205"
ARCHIVES = {
    "ATM10-Expanded-Server.zip": "ba953289d315d19d580bf2c5c9397b482a3c28959f65cdd8b42208312dadd4f4",
    "ATM10-Expanded-Client.zip": "e4a7e19b1822c54b9524439bb92ec5a14a530c43e313f8428c9f2058e3e2cce5",
}
HNN = ROOT / "downloads/candidates/HostileNeuralNetworks-1.21.1-6.6.0.jar"
STARLIGHT = ROOT / "downloads/ServerFiles-8.6/mods/eternalstarlight-0.9.1+1.21.1+neoforge.jar"
DARKER = ROOT / "downloads/ServerFiles-8.6/mods/deeperdarker-neoforge-1.21.1-1.4.1.jar"
GUARD = "overlay/mods/atm10-hnn-wildlife-0.1.1.jar"
PROVIDERS = {
    HNN.name: "e001ae03bf41c033c7fed28980ea1076d75086a4e5292e37627969cbaa5a26d6",
    STARLIGHT.name: "e77369ad1a779036b243ef0f7b24776640a3ff84968e6f3be1931bc953e92b09",
    DARKER.name: "eee3f51222b0bcc714def002ff089ac9e131d3cae4575b542fd0a7dd101fe0af",
    Path(GUARD).name: "264530981df2b0e4453828c14ff4982994d4fdecc88b4a4e7eae907a0a8e86ef",
}
JAVAP = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/javap.exe")
LANG = "kubejs/assets/atm10expanded_starlight_hunters/lang/en_us.json"
TAG_SCRIPT = "kubejs/server_scripts/atmx_hnn_starlight_hunters.js"
MODEL_PREFIX = "atm10expanded:ordinary/hunters_"
SIM_FIELDS = ("entity", "name_color", "sim_cost", "input", "base_drop", "trivia", "fabricator_drops")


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
    """Deterministic additive KubeJS overlay: one model per creature, trivia, and the guard tag."""
    entries, trivia = {}, {}
    entities = sorted(row["entity"] for row in rows)
    listing = ",\n".join(f"        '{entity}'" for entity in entities)
    # The existing atm10-hnn-wildlife guard reads this tag: blank-model attunement then needs a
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


def verify_row(row, provider, registry):
    namespace, path = row["entity"].split(":")
    require(row["entity"] in registry and registry[row["entity"]]["category"] != "misc",
            "Entity absent from the historical registry witness: " + row["entity"])
    lang = json.loads(provider.read(f"assets/{namespace}/lang/en_us.json").decode("utf-8-sig"))
    require(f"entity.{namespace}.{path}" in lang, "Missing native entity name: " + row["entity"])
    habitats = {}
    for member in sorted(provider.namelist()):
        if member.startswith(f"data/{namespace}/worldgen/biome/") and member.endswith(".json"):
            raw = provider.read(member)
            for category, group in json.loads(raw.decode("utf-8-sig")).get("spawners", {}).items():
                for spawn in group:
                    if (spawn["type"] == row["entity"] and spawn["weight"] > 0 and spawn["minCount"] > 0
                            and spawn["maxCount"] >= spawn["minCount"]):
                        habitats[member] = {"category": category, "weight": spawn["weight"],
                                            "count": [spawn["minCount"], spawn["maxCount"]], "sha256": digest(raw)}
    require(habitats, "No positive natural biome spawn: " + row["entity"])
    loot_member = f"data/{namespace}/loot_table/entities/{path}.json"
    loot_raw = provider.read(loot_member)
    loot = json.loads(loot_raw)
    require(loot.get("type") == "minecraft:entity", "Unexpected loot table type: " + loot_member)
    branches = {}
    for item in row["outputs"]:
        item_namespace, item_path = item.split(":")
        if item_namespace == namespace:
            require(f"item.{namespace}.{item_path}" in lang or f"block.{namespace}.{item_path}" in lang,
                    "Missing native item name: " + item)
        matches = [(pool, entry) for pool in loot["pools"] for entry in pool["entries"]
                   if entry.get("type") == "minecraft:item" and entry.get("name") == item
                   and not pool.get("conditions") and not entry.get("conditions")]
        require(len(matches) == 1, "Expected one unconditional native loot branch for " + item)
        pool, entry = matches[0]
        rolls = pool["rolls"]
        bounds = count_bounds(entry)
        require(rolls == 1 and not pool.get("bonus_rolls") and bounds[1] >= 1,
                "Fabricator count 1 exceeds the native single-roll drop for " + item)
        branches[item] = {"rolls": rolls, "count": bounds}
    return {"entity": row["entity"], "model": model_id(row), "simulation_fe_per_tick": row["simulation_fe_per_tick"],
            "fabricator_outputs_count_1": row["outputs"], "habitats": habitats, "loot_table": loot_member,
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
    require(len(rows) == 7 and len({row["entity"] for row in rows}) == 7
            and all(0 < row["simulation_fe_per_tick"] <= 256 and re.fullmatch(r"#[0-9A-F]{6}", row["name_color"])
                    and row["outputs"] and row["trivia"] for row in rows), "Expected seven distinct finite rows")
    for name, expected in ARCHIVES.items():
        require(digest((PACKAGE_DIR / name).read_bytes()) == expected, "Unexpected Integrated.205 archive: " + name)
    with zipfile.ZipFile(PACKAGE_DIR / "ATM10-Expanded-Server.zip") as server:
        lock = json.loads(server.read("release-lock.json"))
        guard_raw = server.read(GUARD)
    require((lock["minecraft"], lock["neoforge"]) == ("1.21.1", "21.1.266"), "Unexpected platform")
    require(any(entry["filename"] == HNN.name and entry["sha256"] == PROVIDERS[HNN.name]
                for entry in lock["replacements"]), "Integrated.205 does not select HNN 6.6.0")
    baseline = {Path(entry["path"]).name for entry in lock["baseline_server_jars"]}
    require({STARLIGHT.name, DARKER.name} <= baseline, "Providers are not unchanged baseline server JARs")
    for path in (HNN, STARLIGHT, DARKER):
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
    collisions = {row["entity"]: covered[row["entity"]] for row in rows if row["entity"] in covered}
    collisions.update({model_id(row): "model ID" for row in rows if model_id(row) in index.models})
    require(not collisions, f"Existing model coverage collides: {collisions}")

    registry = json.loads(coverage_audit.REGISTRY.read_text(encoding="utf-8"))
    providers = {"eternal_starlight": zipfile.ZipFile(STARLIGHT), "deeperdarker": zipfile.ZipFile(DARKER)}
    verified = [verify_row(row, providers[row["entity"].split(":")[0]], registry) for row in rows]

    entries = overlay(rows)
    for relative, raw in entries.items():
        freeze(SOURCE / relative, raw)
    freeze_zip = BUILD / (OVERLAY_ZIP.name + ".tmp")
    freeze_zip.unlink(missing_ok=True)
    write_zip(freeze_zip, entries)
    zipped = freeze_zip.read_bytes()
    freeze_zip.unlink()
    freeze(OVERLAY_ZIP, zipped)
    audit = {
        "component": "hnn-starlight-hunters", "version": VERSION, "requirements": ["BIO-01", "BIO-02"],
        "baseline": "0.1.0-dev.integrated.205", "archives_sha256": ARCHIVES, "providers_sha256": PROVIDERS,
        "native_interfaces": native, "overlay_zip_sha256": digest(zipped),
        "entries_sha256": {path: digest(raw) for path, raw in sorted(entries.items())},
        "source_sha256": {name: digest((SOURCE / name).read_bytes()) for name in ("cohort.json", "build.py")},
        "existing_models_indexed": len(index.models), "verified_models": verified,
        "minecraft_launched": False,
        "pending_runtime": ["KubeJS tag load", "HNN registry decode and client sync", "natural blank-model attunement",
                            "Simulation Chamber and Loot Fabricator production"],
    }
    AUDIT.write_bytes(json_bytes(audit))
    print(f"PASS {len(verified)} models against Integrated.205, HNN 6.6.0 codec and wildlife guard")
    print(f"PASS overlay {digest(zipped)}")
    print(AUDIT)


if __name__ == "__main__":
    main()
