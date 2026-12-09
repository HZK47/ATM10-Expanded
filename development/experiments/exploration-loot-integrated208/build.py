"""Build dimension-gated eye loot and check exact Integrated.208 resource ownership."""

from collections import defaultdict
from copy import deepcopy
from contextlib import ExitStack
from hashlib import sha256
from io import BytesIO
import zlib
import json
from pathlib import Path
import re
import struct
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "testing/exploration-loot-integrated208-build"
sys.path[:0] = [str(ROOT / "development/tools"), str(HERE.parent / "provider-reference-remaining")]

from audit_component_overlays import resource_path
from audit_packaged_data import native_entries
from build_candidate import compose, load_plan, overlay_files, require_baseline
from build_release import CLIENT, SERVER, encode_json, locked_jars, sha256 as file_digest, write_zip
from record_candidate import read_package

BASE = "integrated-development-candidate-208"
PINS = {
    BASE: "2349aedc8f10af79793b0a858ae892007d146e772f17f550279cfe10ab185902",
    BASE + "-mobility-1": "bc3a453610de505a2f5b82ef173f5e2c4bca35d60cce67715b8d9b9d1f20564d",
    BASE + "-skyfall-1": "fd59e9662a273ef711b028fd80a205f30f6470556cc23f58b74de94da0133c11",
    BASE + "-stellar-1": "a524bb69293c482a55dc135852d8e55c8d47aad15034a8cae6c9e11c0f3d4a28",
}
OPENLOADER = {"path": "downloads/ServerFiles-8.6/mods/OpenLoader-neoforge-1.21.1-21.1.5.jar",
              "version": "21.1.5", "sha256": "c0becabbb2d45c254e959d3a26a0237dacdfccb7cde85de98c4b863057e842ff"}
GLM = "data/neoforge/loot_modifiers/global_loot_modifiers.json"
PACK = "config/openloader/packs/atmx_end_exploration"
INDEX = f"{PACK}/{GLM}"
INDEX_SOURCE = "development/experiments/end-progression/" + INDEX
INDEX_PIN = "fae7a8559cb90ee838c66d3f1616d21d06f4fcebe86310df1c3972994d6002b9"
STRUCTURES = {"twilight_forest": ("lich_tower", "lich_tower", "valid_lich_tower_biomes", "lich_tower/"),
              "undergarden": ("catacombs", "catacombs", "has_structure/catacombs", "catacombs/"),
              "otherside": ("ancient_temple", "ancient_temples", "has_structure/ancient_temple", "ancient_temple/"),
              "moon": ("moon_dungeon", "moon_dungeon", "has_structure/moon_dungeon", "dungeon/moon/"),
              "mars": ("mars_temple", "mars_temple", "has_structure/mars_temple", "temple/mars/")}
PREREQUISITES = {
    "twilightforest": ("tags/item/portal/activator.json",),
    "undergarden": ("recipe/catalyst.json",),
    "deeperdarker": ("advancement/main/enter_otherside.json", "advancement/main/kill_warden.json"),
    "ad_astra": ("recipe/nasa_workbench/tier_1_rocket_from_nasa_workbench.json",
                 "recipe/nasa_workbench/tier_2_rocket_from_nasa_workbench.json"),
    "endrem": ("recipe/undead_eye.json",),
}
COEXISTING = {
    "owner": "productivebees-1.21.1-13.14.0.jar",
    "id": "productivebees:undergarden_forgotten_egg",
    "sha256": "908a11726f0328f8f88fcbdcf67d1a402b6814d576d04dc06e809886141f4cb2",
    "tables": ["undergarden:chests/catacombs"],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def member(resource, category):
    namespace, path = resource.split(":", 1)
    require(re.fullmatch(r"[a-z0-9_]+", namespace) and re.fullmatch(r"[a-z0-9_/]+", path),
            f"Unexpected resource ID: {resource}")
    return f"data/{namespace}/{category}/{path}.json"


def global_modifiers(config):
    original = (ROOT / INDEX_SOURCE).read_bytes()
    require(digest(original) == INDEX_PIN, "The existing End progression modifier list changed")
    index = json.loads(original)
    require(index["replace"] is False and len(index["entries"]) == 3, "Unexpected prior global modifier list")
    files, ids = {}, []
    for route in config["routes"]:
        conditions = [{"condition": "neoforge:loot_table_id", "loot_table_id": table}
                      for table in route["loot_tables"]]
        if len(conditions) > 1:
            conditions = [{"condition": "minecraft:any_of", "terms": conditions}]
        conditions.append({"condition": "minecraft:location_check", "predicate": {"dimension": route["dimension"]}})
        namespace = config["modifier_namespace"]
        section = f"{config['modifier_folder']}/{route['id']}"
        ids.append(f"{namespace}:{section}")
        mods = sorted({"endrem", route["pool_mod"], route["source_mod"]})
        files[f"{PACK}/{member(ids[-1], 'loot_modifiers')}"] = encode_json({
            "neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": mod} for mod in mods],
            "type": "neoforge:add_table",
            "conditions": conditions,
            "table": route["pool"],
        })
    files[INDEX] = encode_json({"replace": False, "entries": index["entries"] + ids})
    return files, set(ids)


def tagged_string(key, data):
    name, text = key.encode(), data.encode()
    return b"\x08" + struct.pack(">H", len(name)) + name + struct.pack(">H", len(text)) + text


def chest_templates(jar, table, directory):
    expected = tagged_string("LootTable", table)
    results = {}
    for name in sorted(jar.namelist()):
        if "/structure/" not in name or not name.endswith(".nbt") or directory not in name:
            continue
        raw = jar.read(name)
        nbt = zlib.decompress(raw, wbits=31) if raw.startswith(b"\x1f\x8b") else raw
        count = nbt.count(expected)
        if count:
            results[name] = {"sha256": digest(raw), "loot_table_tags": count}
    return results


def publisher_rate(raw, item):
    table = json.loads(raw)
    pool, = table["pools"]
    require(pool["rolls"] == 1 and not pool.get("bonus_rolls") and not table.get("functions"),
            f"Unexpected additional rolls or functions for {item}")
    entries = pool["entries"]
    items = [row for row in entries if row["type"] in ("item", "minecraft:item")]
    (value,) = items
    require(value["name"] == item and not value.get("conditions") and not value.get("quality")
            and all(row["type"] in ("empty", "minecraft:empty") and not row.get("quality") and not row.get("conditions")
                    for row in entries if row is not value), f"Unexpected weighted pool entries for {item}")
    require(value.get("functions", []) in ([], [{"function": "set_count", "count": 1}]),
            f"Unexpected item count for {item}")
    conditions = pool.get("conditions", [])
    if conditions:
        (chance,) = conditions
        require(chance["condition"] == "minecraft:random_chance" and len(entries) == 1,
                f"Unexpected pool condition for {item}")
        return round(chance["chance"] * 100)
    return 100 * value.get("weight", 1) / sum(row.get("weight", 1) for row in entries)


def route_evidence(config, providers):
    watched, details = {}, {}

    def witness(mod, path, archive):
        raw = archive.read(path)
        if path in watched:
            require(watched[path] == (Path(providers[mod]["path"]).name, digest(raw)),
                    f"Conflicting expected native resource owners for {path}")
        watched[path] = Path(providers[mod]["path"]).name, digest(raw)
        return raw

    with ExitStack() as stack:
        archives = {mod: stack.enter_context(ZipFile(ROOT / pin["path"])) for mod, pin in providers.items()}
        for route in config["routes"]:
            mod = route["source_mod"]
            dimension_mod, dimension = route["dimension"].split(":", 1)
            require(dimension_mod == mod and dimension in STRUCTURES, f"Invalid pre-End dimension for {route['id']}")
            structure, structure_set, biomes, template_dir = STRUCTURES[dimension]
            source = archives[mod]
            paths = [member(route["dimension"], "dimension"),
                     member(f"{mod}:{structure}", "worldgen/structure"),
                     member(f"{mod}:{structure_set}", "worldgen/structure_set"),
                     member(f"{mod}:{biomes}", "tags/worldgen/biome")]
            for path in paths:
                witness(mod, path, source)
            pool_path = member(route["pool"], "loot_table")
            raw = witness(route["pool_mod"], pool_path, archives[route["pool_mod"]])
            rate = publisher_rate(raw, route["grants"])
            require(rate == route["expected_percent_per_roll"], f"Publisher probability differs for {route['id']}")
            placement = {}
            for table in route["loot_tables"]:
                path = member(table, "loot_table")
                witness(mod, path, source)
                templates = chest_templates(source, table, template_dir)
                require(templates, f"No matching native LootTable tag for {table}")
                for template in templates:
                    witness(mod, template, source)
                placement[table] = templates
            details[route["id"]] = {"dimension": route["dimension"], "pool": route["pool"],
                                    "grants_one": route["grants"], "percent_per_roll": rate, "tables": placement}
        for mod, evidence in PREREQUISITES.items():
            for path in evidence:
                witness(mod, f"data/{mod}/{path}", archives[mod])
        soul = json.loads(archives["endrem"].read("data/endrem/recipe/undead_eye.json"))
        require({row["item"] for row in soul["key"].values()} == {
            "minecraft:ghast_tear", "minecraft:rotten_flesh", "minecraft:bone", "minecraft:phantom_membrane",
            "endrem:undead_soul"}, "The Undead Eye prerequisites changed")
    return watched, details


def effective_resource(name):
    parts = Path(name).parts
    from_pack = next((idx for idx, part in enumerate(parts) if part == "data"), None)
    normalized = resource_path(Path(name))
    if normalized is not None:
        return normalized
    if len(parts) > 1 and parts[0] == "datapacks" and from_pack is not None:
        return "/".join(parts[from_pack:])
    return None


def interesting(resource, watched):
    return resource in watched or resource is not None and "/loot_modifiers/" in resource and resource.endswith(".json")


def zip_resources(jar, watched, owner, result, depth=0):
    require(depth <= 5, f"Unexpected JarJar depth in {owner}")
    for name in jar.namelist():
        if interesting(name, watched) and name.startswith("data/"):
            result.append((name, owner, jar.read(name)))
    if "META-INF/jarjar/metadata.json" in jar.namelist():
        records = json.loads(jar.read("META-INF/jarjar/metadata.json"))["jars"]
        for entry in records:
            path = entry["path"]
            with ZipFile(BytesIO(jar.read(path))) as nested:
                zip_resources(nested, watched, owner + "!/" + path, result, depth + 1)


def loose_resources(archive, prefix, watched):
    records = []
    for path in archive.namelist():
        if not path.startswith(prefix) or path.endswith("/"):
            continue
        name = path.removeprefix(prefix)
        resource = effective_resource(name)
        if interesting(resource, watched):
            records.append((resource, path, archive.read(path)))
    return records


def examine_profile(package, original, watched, modifier_ids, targets, files, component, cache):
    lock = package.lock
    current = locked_jars(lock)
    require_baseline(component, current)
    require("end-progression" in lock["development_candidate"]["components"], "The exact End gate is missing")
    selected = {row["filename"]: row for row in (*lock["additions"], *lock.get("replacements", ())) if row["server"]}
    destination_names = {path.casefold() for path in files if path != INDEX}
    resources = []
    with ZipFile(package.directory / "ATM10-Expanded-Client.zip") as client, \
            ZipFile(package.directory / "ATM10-Expanded-Server.zip") as server:
        for archive, outer in ((client, "overrides/atm10-expanded/overlay/"), (server, "overlay/")):
            require(digest(archive.read(outer + INDEX)) == INDEX_PIN,
                    "The current package does not carry the exact original index")
            require(not any(name.removeprefix(outer).casefold() in destination_names for name in archive.namelist()
                            if name.startswith(outer)), "Generated destination already exists")
        resources.extend(loose_resources(original, "", watched))
        resources.extend(loose_resources(server, "overlay/", watched))
        read = native_entries(server, client, original, current, selected)
        for name, pin in sorted(current.items()):
            key = name, pin
            if key not in cache:
                found = []
                with ZipFile(BytesIO(read(name))) as jar:
                    zip_resources(jar, watched, name, found)
                cache[key] = found
            resources.extend(cache[key])

    found_owners, memberships, other_targets, resets = defaultdict(list), [], [], []
    for resource, owner, raw in resources:
        if resource in watched:
            found_owners[resource].append((owner, digest(raw)))
        if resource == GLM:
            registry = json.loads(raw)
            require(not modifier_ids.intersection(registry["entries"]), f"Modifier already registered by {owner}")
            if registry.get("replace", False):
                resets.append(owner)
            memberships.append(owner)
        elif "/loot_modifiers/" in resource:
            namespace, path = resource.split("/loot_modifiers/", 1)
            identifier = f"{namespace.removeprefix('data/')}:{path.removesuffix('.json')}"
            require(identifier not in modifier_ids, f"Modifier already owned by {owner}: {identifier}")
            hits = sorted(target for target in targets if ('"' + target + '"').encode() in raw)
            if hits:
                other_targets.append({"owner": owner, "id": identifier, "sha256": digest(raw), "tables": hits})
    for path, expected in watched.items():
        require(found_owners[path] == [expected], f"Exact native owner differs for {path}: {found_owners[path]}")
    require(not resets, f"Global modifier registry replacements require review: {resets}")
    require(other_targets == [COEXISTING], f"Existing exact-target modifiers require review: {other_targets}")
    return {"archive_sha256": package.sums, "shared_lock_sha256": digest(package.lock_bytes),
            "reviewed_locked_server_jars": len(current), "effective_native_resources": len(watched),
            "existing_additive_global_modifier_lists": len(memberships),
            "coexisting_exact_table_modifiers": other_targets}


def publish(path, data):
    require(path.resolve() == path and path.is_relative_to(OUT), f"Unexpected output: {path}")
    if path.exists():
        require(path.read_bytes() == data, f"Rebuild changed frozen output: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)


def replacement(predecessor, providers, config, files):
    revised = deepcopy(predecessor)
    requires = {mod: providers[mod]["version"] for mod in config["source_jars"] | {"openloader": OPENLOADER}}
    require(all(mod not in revised["requires"] or revised["requires"][mod] == version
                for mod, version in requires.items()), "A new prerequisite conflicts with an old pin")
    revised["requires"].update(requires)
    flattened = []
    hit = 0
    for row in predecessor["overlays"]:
        existing = ROOT / row["source"]
        if existing.is_file():
            flattened.append(row)
            continue
        for dest, raw in overlay_files(row):
            if dest == INDEX:
                require(digest(raw) == INDEX_PIN, "Original End index bytes differ from the ownership pin")
                hit += 1
                continue
            relative = Path(dest).relative_to(Path(row["destination"]))
            flattened.append({"source": (existing / relative).relative_to(ROOT).as_posix(), "destination": dest})
    require(hit == 1, "Expected exactly one inherited owner for the modifier index")
    for key, raw in sorted(files.items()):
        flattened.append({"source": (OUT / "overlay" / key).relative_to(ROOT).as_posix(),
                          "destination": key, "sha256": digest(raw)})
    revised["overlays"] = flattened
    return revised


def main():
    config = json.loads((HERE / "routes.json").read_bytes())
    require(config["pack_format"] == 48 and len(config["routes"]) == 5
            and len({route["dimension"] for route in config["routes"]}) == 5, "Unexpected route coverage")
    providers = config["publisher_jars"] | config["source_jars"] | {"openloader": OPENLOADER}
    for pin in providers.values():
        path = ROOT / pin["path"]
        require(path.resolve(strict=True) == path and file_digest(path) == pin["sha256"],
                f"Native provider bytes changed: {path}")
    watched, details = route_evidence(config, providers)
    files, modifier_ids = global_modifiers(config)
    targets = {table for route in config["routes"] for table in route["loot_tables"]}
    require(len(files) == 6 and len(targets) == 6 and len(modifier_ids) == 5, "Unexpected loot output shape")
    base = load_plan(BASE)
    predecessor = base["components"]["end-progression"]
    component = replacement(predecessor, providers, config, files)
    evidence, cache, proposals = {}, {}, {}
    base_lock = None
    with ZipFile(SERVER) as original:
        for name, pin in PINS.items():
            receipt = (ROOT / f"reference/audits/{name}.json").read_bytes()
            require(digest(receipt) == pin, f"Exact candidate receipt changed for {name}")
            witness = json.loads(receipt)
            pkg = read_package(ROOT / witness["archive_directory"])
            require(pkg.sums == witness["archive_sha256"] and digest(pkg.lock_bytes) == witness["shared_lock_sha256"]
                    and pkg.lock["version"] == witness["version"], f"Archive receipts disagree for {name}")
            locked = locked_jars(pkg.lock)
            require(all(locked[Path(provider["path"]).name] == provider["sha256"] for provider in providers.values()),
                    f"A native provider pin differs in {name}")
            require(file_digest(SERVER) == pkg.lock["upstream"]["server_sha256"]
                    and file_digest(CLIENT) == pkg.lock["upstream"]["client_sha256"],
                    f"Original archive changed for {name}")
            selection = load_plan(name)
            if name == BASE:
                base_lock = pkg.lock
            require(selection["components"]["end-progression"] == predecessor, f"Component definition changed for {name}")
            evidence[name] = examine_profile(pkg, original, watched, modifier_ids, targets, files, component, cache)
            proposals[name] = {"name": selection["name"] + " Dimensional Eye Routes",
                               "parent": selection["parent"], "plans": [name], "component_replacements": {
                                   "end-progression": {"previous_sha256": digest(encode_json(predecessor)),
                                                       "definition": component}}}
            print(f"PASS exact ownership for {name}", flush=True)
    for path, raw in sorted(files.items()):
        publish(OUT / "overlay" / path, raw)
    for row in component["overlays"]:
        for path, data in overlay_files(row):
            if path in files:
                require(files[path] == data, f"Overlay source mismatch for {path}")
    base["components"]["end-progression"] = component
    selected = sorted(base["components"])
    actual_client, actual_server, new_lock = compose(base, "0.1.0-dev.integrated.208-exploration-static", selected)
    shared_diff = {path for path, sha in new_lock["overlay_sha256"].items()
                   if base_lock["overlay_sha256"].get(path) != sha}
    require(shared_diff == files.keys() and base_lock["overlay_sha256"].keys() <= new_lock["overlay_sha256"].keys()
            and new_lock.get("server_overlay_sha256") == base_lock.get("server_overlay_sha256")
            and locked_jars(new_lock) == locked_jars(base_lock),
            "Normal packager composition changes an unrelated overlay or server provider")
    for path, raw in files.items():
        require(actual_client["overrides/atm10-expanded/overlay/" + path] == raw
                and actual_server["overlay/" + path] == raw and new_lock["overlay_sha256"][path] == digest(raw),
                f"Both normal packager outputs must match {path}")
    plan_raw = encode_json(proposals[BASE])
    profile_plan_hashes = {}
    for name, plan in proposals.items():
        payload = encode_json(plan)
        publish(OUT / (name + "-exploration-proposal.json"), payload)
        profile_plan_hashes[name] = digest(payload)
    with TemporaryDirectory(dir=OUT, prefix="verify-") as staging:
        archive = Path(staging) / "overlay.zip"
        write_zip(archive, files)
        archive_raw = archive.read_bytes()
        publish(OUT / "overlay.zip", archive_raw)
    result = {
        "status": "STATIC_COMPATIBILITY_PASSED", "selection": "UNSELECTED", "runtime": "NOT RUN",
        "requirements": ["BOSS-02", "BOSS-03"], "baseline_profiles": evidence, "providers": providers,
        "native_resources": {path: {"owner": owner, "sha256": sha} for path, (owner, sha) in sorted(watched.items())},
        "routes": details, "overlay_sha256": digest(archive_raw), "proposed_plan_sha256": digest(plan_raw),
        "profile_plan_sha256": profile_plan_hashes,
        "integration_scope": "One existing End progression owner. Base compose passed with original project provider, quest, config and resource owners preserved.",
        "source_sha256": {name: digest((HERE / name).read_bytes()) for name in ["README.md", "routes.json", "build.py"]},
    }
    publish(OUT / "proposed-plan.json", plan_raw)
    publish(OUT / "verification.json", encode_json(result))
    print(f"{digest(plan_raw)}  proposed-plan.json")
    print(f"{digest(encode_json(result))}  verification.json")


if __name__ == "__main__":
    main()
