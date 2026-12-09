"""Build a read-only HNN model and ordinary reward inventory for the pinned Integrated.26 package."""
from collections import Counter, defaultdict
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from audit_candidate_chunk_tickets import pinned_jar
from audit_hnn_coverage import scope_entity
from build_release import SERVER, locked_jars, sha256

VERSION = "0.1.0-dev.integrated.26"
PACKAGE = ROOT / "testing/packaged-candidates" / VERSION
SERVER_HASH = "1e76570e026b3bf57750039b167f61d566d11b155ca08dc0db1583bf34c62892"
CLIENT_HASH = "25ae334fa44ef591ce750dd717bde1ac1ce10bd369bd750d1c6e7b85d7f58a15"
HNN_HASH = "e001ae03bf41c033c7fed28980ea1076d75086a4e5292e37627969cbaa5a26d6"
WITNESS = ROOT / "benchmarks/expanded-hnn-fish-2/entity-coverage.json"
WITNESS_HASH = "543fd6e5c5990cea8fc2c2240f085dbb3686265eac6cc508d6f9ed20381cf5ea"
OPTIONAL = ROOT / "downloads/candidates/ExtraDataModels-1.21-4.4.2.zip"
OPTIONAL_HASH = "5b0b629663cb97fc702ab327ed30a48f0096bbca3d4fc4dde2be6d78e4faa3b0"
STAGED = ROOT / "development/experiments/hnn-expansion-candidate/kubejs"
MODEL = re.compile(r"(?:^|/)data/([a-z0-9_.-]+)/data_models/([a-z0-9_./-]+)\.json$")
LOOT = re.compile(r"(?:^|/)data/(aether|undergarden|deeperdarker)/loot_table/entities/([a-z0-9_./-]+)\.json$")
HNN = "HostileNeuralNetworks-1.21.1-6.6.0.jar"


def checked(path, digest):
    if sha256(path) != digest:
        raise ValueError(f"Unexpected SHA-256: {path}")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def walk(document):
    if isinstance(document, dict):
        yield document
        for value in document.values():
            yield from walk(value)
    elif isinstance(document, list):
        for value in document:
            yield from walk(value)


def index_models(archive, source, definitions, nested=False, allow_invalid=False):
    for name in sorted(archive.namelist()):
        match = MODEL.search(name)
        if match:
            add_model(definitions, match, f"{source}!/{name}", archive.read(name), allow_invalid)
    metadata = "META-INF/jarjar/metadata.json"
    if nested and metadata in archive.NameToInfo:
        for jar in json.loads(archive.read(metadata))["jars"]:
            name = jar["path"]
            with ZipFile(BytesIO(archive.read(name))) as child:
                index_models(child, f"{source}!/{name}", definitions, nested=True)


def add_model(models, match, source, data, allow_invalid=False):
    index = models[f"{match[1]}:{match[2]}"]
    try:
        row = json.loads(data)
    except (json.JSONDecodeError, UnicodeDecodeError):
        if not allow_invalid:
            raise
        # Quarantine remains quarantined. Treat literal resource IDs in malformed files as possible overlaps.
        possible_ids = sorted(set(re.findall(r'"([a-z0-9_.-]+:[a-z0-9_./-]+)"', data.decode("utf-8", errors="replace"))))
        index.append({"source": source, "sha256": digest(data), "entity": None,
                      "variants": possible_ids, "kind": "invalid_quarantined_json"})
        return
    index.append({
        "source": source, "sha256": digest(data), "entity": row.get("entity"),
        "variants": row.get("variants", []), "kind": "entity" if row.get("entity") else "review_non_entity_model",
        "fabricator_items": sorted({entry["id"] for entry in row.get("fabricator_drops", []) if "id" in entry}),
    })


def by_entity(models):
    index = defaultdict(set)
    for model, definitions in models.items():
        for row in definitions:
            for entity in (row["entity"], *row["variants"]):
                if entity:
                    index[entity].add(model)
    return {entity: sorted(items) for entity, items in sorted(index.items())}


def index_tables(archive, source, tables):
    for name in sorted(archive.namelist()):
        match = LOOT.search(name)
        if match:
            blob = archive.read(name)
            raw = json.loads(blob)
            tables[f"{match[1]}:{match[2]}"].append({
                "source": f"{source}!/{name}", "sha256": digest(blob),
                "direct_items": sorted({node["name"] for node in walk(raw) if node.get("type") == "minecraft:item"}),
                "conditions": sorted({node["condition"] for node in walk(raw) if isinstance(node.get("condition"), str)}),
            })


def exact_literal(data, value):
    token = value.encode("utf-8")
    return b"\x01" + len(token).to_bytes(2, "big") + token in data


def expected_count(table, item):
    for pool in table["pools"]:
        for entry in pool["entries"]:
            if entry.get("type") != "minecraft:item" or entry.get("name") != item:
                continue
            if (pool.get("conditions") or entry.get("conditions") or len(pool["entries"]) != 1
                    or pool["rolls"] != 1 or pool.get("bonus_rolls", 0) != 0):
                raise ValueError(f"Conditional or weighted candidate loot: {item}")
            count = [1, 1]
            for function in entry.get("functions", []):
                kind = function["function"]
                if kind == "minecraft:set_count" and not (function.get("conditions") or function.get("add")):
                    quantity = function["count"]
                    if isinstance(quantity, dict):
                        if quantity["type"] != "minecraft:uniform":
                            raise ValueError(f"Unexpected native distribution: {item}")
                        count = [int(quantity["min"]), int(quantity["max"])]
                    else:
                        count = [int(quantity), int(quantity)]
                elif kind not in {"minecraft:enchanted_count_increase", "minecraft:furnace_smelt"}:
                    raise ValueError(f"Unknown candidate loot function: {item}")
            return count
    raise ValueError(f"No eligible direct loot pool: {item}")


def ordinary_record(archive, scope, entity, entry):
    namespace, mob = entity.split(":")
    item = entry["item"]
    if not exact_literal(archive.read(scope["entity_registry"]), mob):
        raise ValueError(f"Missing pinned entity registry literal: {entity}")
    if not exact_literal(archive.read(entry["item_registry"]), item.split(":")[1]):
        raise ValueError(f"Missing pinned reward registry literal: {item}")
    biome = json.loads(archive.read(entry["native_spawn"]))
    spawns = [row for rows in biome["spawners"].values() for row in rows if row.get("type") == entity]
    if not spawns:
        raise ValueError(f"Missing native biome spawn: {entity}")
    use = json.loads(archive.read(entry["ordinary_use"]))
    if not any(node.get("item") == item for node in walk(use)):
        raise ValueError(f"Missing ordinary recipe use: {item}")
    member = f"data/{namespace}/loot_table/entities/{mob}.json"
    loot = json.loads(archive.read(member))
    if loot["type"] != "minecraft:entity":
        raise ValueError(f"Invalid native entity loot type: {entity}")
    return {**entry, "entity_registration": scope["entity_registry"], "loot_member": member,
            "native_count_unenchanted": expected_count(loot, item), "spawn_entries": spawns}


def package_manifest(server, client):
    lock = json.loads(server.read("release-lock.json"))
    if lock["version"] != VERSION:
        raise ValueError("Unexpected package version")
    checked(SERVER, lock["upstream"]["server_sha256"])
    server_models = {n: server.read(n) for n in server.namelist() if n.startswith("overlay/") and MODEL.search(n)}
    client_models = {n.removeprefix("overrides/atm10-expanded/"): client.read(n) for n in client.namelist()
                     if n.startswith("overrides/atm10-expanded/overlay/") and MODEL.search(n)}
    if client_models != server_models:
        raise ValueError("Packaged common HNN model overlays have diverged")
    for name, data in server_models.items():
        if digest(data) != lock["overlay_sha256"][name.removeprefix("overlay/")]:
            raise ValueError(f"HNN model differs from release lock: {name}")
    return lock


def audit():
    scope = json.loads((HERE / "scope.json").read_text(encoding="utf-8"))
    checked(WITNESS, WITNESS_HASH)
    checked(OPTIONAL, OPTIONAL_HASH)
    historical = json.loads(WITNESS.read_text(encoding="utf-8"))
    server_path = PACKAGE / "ATM10-Expanded-Server.zip"
    client_path = PACKAGE / "ATM10-Expanded-Client.zip"
    checked(server_path, SERVER_HASH)
    checked(client_path, CLIENT_HASH)

    models, optional_models, staged_models, tables = (defaultdict(list) for _ in range(4))
    candidates, pinned_providers = {}, {}
    providers = {row["filename"]: (namespace, row) for namespace, row in scope["providers"].items()}
    with ZipFile(server_path) as server, ZipFile(client_path) as client, ZipFile(SERVER) as original:
        lock = package_manifest(server, client)
        required = locked_jars(lock)
        if required.get(HNN) != HNN_HASH:
            raise ValueError("The selected Hostile Neural Networks artifact changed")
        additions = {row["filename"]: row for row in (*lock["additions"], *lock["replacements"]) if row["server"]}
        for archive, name in ((original, "ATM10 original server"), (server, VERSION)):
            index_models(archive, name, models)
            index_tables(archive, name, tables)
        for filename, checksum in sorted(required.items()):
            payload, source = pinned_jar(server, original, filename, checksum, additions.get(filename))
            if payload is None or digest(payload) != checksum:
                raise ValueError(f"Missing or changed locked JAR: {filename} ({source})")
            with ZipFile(BytesIO(payload)) as jar:
                index_models(jar, filename, models, nested=True)
                index_tables(jar, filename, tables)
                if filename in providers:
                    namespace, row = providers[filename]
                    pinned_providers[namespace] = {"filename": filename, "sha256": checksum}
                    for entity, selection in sorted(scope["ordinary"].items()):
                        if entity.startswith(namespace + ":"):
                            candidates[entity] = ordinary_record(jar, row, entity, selection)
        if set(pinned_providers) != set(scope["providers"]):
            raise ValueError("A reviewed cohort provider is missing from the release lock")

    with ZipFile(OPTIONAL) as archive:
        index_models(archive, OPTIONAL.name, optional_models, allow_invalid=True)
    for path in sorted(STAGED.glob("data/*/data_models/**/*.json")):
        name = path.relative_to(ROOT).as_posix()
        add_model(staged_models, MODEL.search(name), name, path.read_bytes())

    live = by_entity(models)
    staged = by_entity(staged_models)
    optional = by_entity(optional_models)
    for entity, row in sorted(candidates.items()):
        if entity not in historical or entity in live or entity in staged or entity in optional:
            raise ValueError(f"Unwitnessed candidate or an existing HNN model overlap: {entity}")
        native_tables = tables[entity]
        if len(native_tables) != 1 or row["item"] not in native_tables[0]["direct_items"]:
            raise ValueError(f"Missing or multiply defined reward table: {entity}")
        row["loot_sha256"] = native_tables[0]["sha256"]
        row["other_cohort_loot_sources"] = sorted(key for key, entries in tables.items()
                                                  if key != entity and any(row["item"] in t["direct_items"] for t in entries))

    coverage = {}
    for entity in sorted(set(historical) | set(live)):
        record = historical.get(entity)
        row = {}
        if record:
            row["historical_category"] = record["category"]
            row["historical_status"] = scope_entity(entity, record)
        if entity in live:
            row["packaged_model_ids"] = live[entity]
        if entity in staged:
            row["staged_model_ids"] = staged[entity]
        if entity in optional:
            row["quarantined_model_ids"] = optional[entity]
        if entity in candidates:
            row["review"] = "ordinary_native_reward_candidate"
        elif entity in scope["explicit_exclusions"]:
            row["review"] = scope["explicit_exclusions"][entity]
        elif entity in live:
            row["review"] = "packaged_model_reference"
        elif entity in staged:
            row["review"] = "existing_unshipped_project_model"
        elif entity.split(":", 1)[0] in scope["providers"]:
            row["review"] = "cohort_reward_or_behavior_unresolved"
        else:
            row["review"] = "outside_curated_cohort"
        if entity in tables:
            row["direct_loot_tables"] = tables[entity]
        coverage[entity] = row

    return {
        "status": "STATIC_COVERAGE_AND_NATIVE_PROVENANCE",
        "version": VERSION,
        "archive_sha256": {"client": CLIENT_HASH, "server": SERVER_HASH},
        "original_server_sha256": lock["upstream"]["server_sha256"],
        "hostile_neural_networks": {"filename": HNN, "sha256": HNN_HASH},
        "historical_registry": {"path": WITNESS.relative_to(ROOT).as_posix(), "sha256": WITNESS_HASH,
                                "entries": len(historical), "scope": "ATM10 8.6 historical runtime witness"},
        "locked_server_jars_read": len(required),
        "pinned_cohort_providers": pinned_providers,
        "counts": {"packaged_model_ids": len(models), "packaged_model_entity_references": len(live),
                   "prior_staged_model_ids": len(staged_models), "quarantined_model_ids": len(optional_models),
                   "invalid_quarantined_models": sum(row["kind"] == "invalid_quarantined_json"
                                                     for rows in optional_models.values() for row in rows),
                   "coverage_by_review": Counter(row["review"] for row in coverage.values())},
        "ordinary_reward_candidates": candidates,
        "packaged_models": models,
        "entities": coverage,
        "limitations": [
            "Packaged model references include variants and shadowed declarations. They do not prove enabled models at runtime.",
            "Historical registry entries do not establish current loadability of every entity or enumerate entities added since the witness.",
            "Direct native loot omits conditional global modifiers, scripting, dynamic drops and runtime precedence.",
            "No new HNN model, recipe, power rate, encounter gate or physical production is installed by this audit.",
        ],
    }


if __name__ == "__main__":
    result = audit()
    with (HERE / "coverage.integrated.26.json").open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(result["counts"], sort_keys=True))
