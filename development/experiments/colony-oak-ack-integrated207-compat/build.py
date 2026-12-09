"""Close the selected Integrated.207 Oak provider dependency graph without changing package plans."""

from collections import defaultdict
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import sys
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TESTING = ROOT / "testing"
OUT = TESTING / "colony-oak-ack-integrated207-compat-build"
EXPERIMENTS = ROOT / "development/experiments"
AUDITS = ROOT / "reference/audits"
PLANS = ROOT / "development/packaging/candidates"
UTILITY = EXPERIMENTS / "colony-paid-delivery/stone-bricks-v017/integrated48-compat"
sys.path[:0] = list(map(str, (ROOT / "development/tools", UTILITY,
                            EXPERIMENTS / "provider-reference-remaining")))
sys.dont_write_bytecode = True

from artifacts import rewrite_jar, verify_abi
from audit_baseline import describe
from audit_candidate_archives import maven_range_matches
from build_candidate import load_plan
from build_release import EXPECTED_SERVER, SERVER, encode_json, locked_jars
from record_candidate import payload, read_package

BASE = "integrated-development-candidate-207"
PROFILE_PINS = {
    BASE: "e08e8f34f4ad77096b099040a65a172a8e4b6954ed5193a29addc5b1170e344e",
    BASE + "-mobility-1": "cea37e3b235d67791041d8ded8429058242109f88ba999086b3ba5cd83888d68",
    BASE + "-skyfall-1": "1cd13700e21961c7234ec7f668585032bb7d3a5f88f9a17387b09545d9504f07",
    BASE + "-stellar-1": "35242f9ac61f317ab5d38742bb8d6266853f2c27635677c4dfbf4b675203c27d",
}
MINECOLONIES = "93e7b6e9e89d279131bd046a0ef86763a35449639695df12752778358eba7bc1"
OAK = {
    "atmxcolonyitemidentity": (
        "0.1.0", "57fea93f171edb18c2a46511a71ca7f0bb09143b3f3bc9c79af38bb92df6b5d6",
        "0.1.1", "0a66fbab37e4211e604b8117dad03d9c3c614e3788228f0b587524af5b6db193",
        "claude-colony-supply-native-build/atmx-colony-item-identity-0.1.1.jar",
        "claude-colony-supply-native",
    ),
    "atmxcolonyrequest": (
        "0.1.8", "b0688c7f8d1e34da10fc806b127fadc10a7ba9d2efdde0a7523b1f56ddb754c5",
        "0.1.10", "5ced2c34f97a4dcee12f96223d480ae174bc604771c061b1c4fa19663b2a622c",
        "claude-wave-colonies/atmx-colony-request-authority-0.1.10.jar",
        "colony-oak-native-ack",
    ),
    "atmxcolonysettlement": (
        "0.1.13.2", "00b25f0d19c2425ae7b25f7346bd8683381229bafc6bd13e56eef72d58a16a8e",
        "0.1.17", "65e45aa194fb8b5690ab8eced7ce8a9cbb8f0528b5f72bc0d174836631a6720e",
        "colony-oak-ack-exact-saved-request-build/atmx-colony-paid-delivery-0.1.17.jar",
        "colony-oak-ack-exact-saved-request",
    ),
}
ABI_TOOL = runpy.run_path(str(UTILITY / "build.py"))
CONSTRAINT_TYPES = {"required", "optional", "incompatible"}


@dataclass(frozen=True)
class Edge:
    owner: str
    filename: str
    embedded: bool
    target: str
    constraint: str
    kind: str
    side: str


@dataclass
class Profile:
    name: str
    receipt: dict
    plan: dict
    declarations: dict
    edges: tuple
    jars: dict
    compiled: dict
    project_bytes: dict
    physical_counts: dict


def digest(raw):
    return sha256(raw).hexdigest()


def checked(path, pin):
    if path.resolve(strict=True) != path or not path.is_relative_to(ROOT):
        raise ValueError(f"Expected regular project input: {path}")
    raw = path.read_bytes()
    if digest(raw) != pin:
        raise ValueError(f"Pinned input changed: {path.relative_to(ROOT)}")
    return raw


def publish(path, raw):
    if path.resolve() != path or not path.is_relative_to(OUT):
        raise ValueError(f"Linked or out-of-scope output path: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"Frozen output changed: {path.name}")
        return
    with path.open("xb") as target:
        target.write(raw)


def metadata_records(raw, filename):
    result = describe(raw, "mods/" + filename)
    for artifact in result:
        problems = artifact["metadata_errors"]
        if not problems:
            continue
        if problems != ["Nonstandard dependencies table; see the original metadata"] or \
                "embedding" in artifact or len(artifact["mods"]) != 1:
            raise ValueError(f"Unaudited metadata in {artifact['path']}: {problems}")
        with ZipFile(BytesIO(raw)) as jar:
            manifest = tomllib.loads(jar.read(artifact["metadata_file"]).decode("utf-8-sig"))
        rows = manifest["dependencies"]
        if not isinstance(rows, list) or any(not isinstance(row, dict) or not row.get("modId") for row in rows):
            raise ValueError(f"Malformed unscoped dependency list: {filename}")
        artifact["mods"][0]["declared_dependencies"] = rows
    return result


def edge_rows(mod, filename, embedded, placement):
    for row in mod["declared_dependencies"]:
        kind = row.get("type", "required")
        side = row.get("side", "BOTH").upper()
        if kind not in CONSTRAINT_TYPES:
            continue
        if side not in {"BOTH", "CLIENT", "SERVER"}:
            raise ValueError(f"Unknown dependency side in {filename}: {side}")
        if placement != "BOTH" and side not in (placement, "BOTH"):
            continue
        effective = placement if side == "BOTH" else side
        yield Edge(mod["id"], filename, embedded, row["modId"], row.get("versionRange", ""), kind, effective)


def profile_from(name, pin, original, cache):
    receipt = json.loads(checked(AUDITS / (name + ".json"), pin))
    package = read_package(ROOT / receipt["archive_directory"])
    if (package.sums, digest(package.lock_bytes), package.lock["version"]) != (
            receipt["archive_sha256"], receipt["shared_lock_sha256"], receipt["version"]):
        raise ValueError(f"Candidate receipt and package differ: {name}")
    prior_audit = json.loads((AUDITS / f"packaged-server-dependencies-{receipt['version']}.json").read_bytes())
    if (prior_audit["status"], prior_audit["archive_sha256"], prior_audit["release_lock_sha256"]) != (
            "STATIC_DEPENDENCIES_PASSED", package.sums, digest(package.lock_bytes)):
        raise ValueError(f"Previous exact static dependency receipt is absent: {name}")
    plan = load_plan(name)
    selected_components = package.lock["development_candidate"]["components"]
    if selected_components != receipt["components"] or set(selected_components) != plan["components"].keys():
        raise ValueError(f"Candidate owner selection differs from its receipt: {name}")

    compiled = {}
    for owner, component in plan["components"].items():
        for row in component.get("compiled", ()):
            if row["mod_id"] in compiled:
                raise ValueError(f"Duplicate compiled carrier: {row['mod_id']}")
            compiled[row["mod_id"]] = owner, row
    compiled_names = {Path(row["path"]).name for _, row in compiled.values()}
    by_name = {row["filename"]: row for row in (*package.lock["additions"], *package.lock.get("replacements", ()))}
    inherited = {Path(row["path"]).name: row["path"] for row in package.lock["baseline_server_jars"]}
    server_jars = locked_jars(package.lock)
    client_only = {name: row["sha256"] for name, row in by_name.items() if row["client"] and not row["server"]}
    if server_jars.get("minecolonies-1.1.1420-1.21.1-snapshot.jar") != MINECOLONIES:
        raise ValueError(f"Native MineColonies does not match the Oak authority: {name}")

    declarations, edges, project = defaultdict(list), [], {}
    with ZipFile(package.directory / "ATM10-Expanded-Client.zip") as client, \
            ZipFile(package.directory / "ATM10-Expanded-Server.zip") as server:
        for filename, checksum in sorted((server_jars | client_only).items()):
            row = by_name.get(filename)
            key = filename, checksum
            if key not in cache:
                if row is None:
                    raw = original.read(inherited[filename])
                elif row["client"] and not row["server"] and row.get("bundled"):
                    raw = client.read("overrides/atm10-expanded/overlay/mods/" + filename)
                else:
                    raw, _ = payload(row, client, server)
                if digest(raw) != checksum:
                    raise ValueError(f"Selected bytes differ from the locked archive: {filename}")
                cache[key] = metadata_records(raw, filename), raw if filename in compiled_names else None
            descriptions, project_raw = cache[key]
            if filename in compiled_names:
                if project_raw is None:
                    raise ValueError(f"Compiled carrier not retained: {filename}")
                project[filename] = project_raw
            placement = ("CLIENT" if filename in client_only else
                         "BOTH" if row is not None and row["client"] else "SERVER")
            for artifact in descriptions:
                nested = "embedding" in artifact
                for mod in artifact["mods"]:
                    declarations[mod["id"]].append((filename, mod["version"], nested, placement))
                    edges.extend(edge_rows(mod, filename, nested, placement))

    for mod, (_, row) in compiled.items():
        filename = Path(row["path"]).name
        selected = by_name[filename]
        if (selected["sha256"], selected["mod_id"], selected["release_version"]) != (
                row["sha256"], mod, row["version"]) or not selected["bundled"]:
            raise ValueError(f"Compiled owner path differs from the exact package lock: {mod}")
        if declarations[mod] != [(filename, row["version"], False, "BOTH" if selected["client"] else "SERVER")]:
            raise ValueError(f"Compiled mod does not have one exact direct provider: {mod}")
    counts = {"locked_server_jars": len(server_jars), "available_client_only_additions": len(client_only),
              "selected_declared_providers_including_nested": sum(map(len, declarations.values())),
              "dependency_declarations_observed": len(edges)}
    return Profile(name, receipt, plan, dict(declarations), tuple(edges), by_name, compiled, project, counts)


def next_version(version):
    prefix, sep, patch = version.rpartition(".")
    if not sep or not re.fullmatch(r"\d+(?:\.\d+)+", version):
        raise ValueError(f"An exact numeric project version is required: {version}")
    return f"{prefix}.{int(patch) + 1}"


def checks(profiles):
    # The only modules whose versions may change are the three Oak roots and retargeted project carriers.
    rows = {mod: data[1]["version"] for profile in profiles for mod, data in profile.compiled.items()}
    future = {mod: next_version(v) for mod, v in rows.items() if re.fullmatch(r"\d+(?:\.\d+)+", v)}
    for mod, (_, _, version, _, _, _) in OAK.items():
        future[mod] = version
    ranges = sorted({(edge.constraint, v) for profile in profiles for edge in profile.edges
                     if edge.target in future and edge.constraint and edge.constraint.strip() != "*"
                     for v in (rows[edge.target], future[edge.target])})
    return future, maven_range_matches(ranges)


def accepts(constraint, version, matches):
    return not constraint or constraint.strip() == "*" or matches[(constraint, version)]


def active(edge, profile):
    providers = profile.declarations.get(edge.target, ())
    if edge.side == "CLIENT" and providers and not any(row[3] in ("CLIENT", "BOTH") for row in providers):
        if edge.kind == "required":
            raise ValueError(f"Client companion requires a server-only changed provider: {edge.owner} -> {edge.target}")
        return False
    return True


def widened_range(constraint, old_version, new_version):
    if constraint == f"[{old_version}]":
        return f"[{new_version}]"
    bounded = re.fullmatch(r"([\[(])([^,]*),([^\])]+)([\])])", constraint)
    if bounded and bounded.group(2).strip():
        return f"{bounded.group(1)}{bounded.group(2)},{new_version}]"
    raise ValueError(f"Unsupported affected Maven range: {constraint}")


def plan_retargets(profile, future, matches):
    changed = set(OAK)
    rounds = []
    while True:
        fresh = set()
        for edge in profile.edges:
            if edge.target not in changed or edge.owner in changed or not active(edge, profile):
                continue
            if edge.kind == "incompatible":
                if accepts(edge.constraint, future[edge.target], matches):
                    raise ValueError(f"Newly incompatible selected provider: {edge}")
                continue
            if accepts(edge.constraint, future[edge.target], matches):
                continue
            if edge.owner not in profile.compiled or edge.embedded or edge.owner not in future:
                raise ValueError(f"Cannot retarget a non-project or embedded consumer: {edge}")
            fresh.add(edge.owner)
        if not fresh:
            break
        changed.update(fresh)
        rounds.append(sorted(fresh))

    retargets = defaultdict(dict)
    affected_edges = 0
    for edge in profile.edges:
        if edge.target not in changed or edge.owner in OAK or not active(edge, profile):
            continue
        affected_edges += 1
        old_target = profile.compiled[edge.target][1]["version"]
        new_target = future[edge.target]
        before = accepts(edge.constraint, old_target, matches)
        after = accepts(edge.constraint, new_target, matches)
        if edge.kind == "incompatible":
            if after:
                raise ValueError(f"New incompatible selected provider: {edge}")
        elif not after:
            if not before or edge.owner not in profile.compiled or edge.embedded:
                raise ValueError(f"Unretargetable existing dependency: {edge}")
            if edge.owner not in changed or edge.target in retargets[edge.owner]:
                raise ValueError(f"Closure missed a range or found a duplicate declaration: {edge}")
            retargets[edge.owner][edge.target] = edge.constraint, widened_range(edge.constraint, old_target, new_target)
    if retargets.keys() != changed - OAK.keys():
        raise ValueError(f"Unnecessary carrier version changes in {profile.name}")
    return changed, retargets, rounds, affected_edges


def original_artifact(profile, mod):
    filename = Path(profile.compiled[mod][1]["path"]).name
    return filename, profile.project_bytes[filename]


def create_outputs(profile, changed, retargets, future):
    result, raw_outputs = {}, {}
    for mod in sorted(changed):
        owner, old = profile.compiled[mod]
        filename, raw = original_artifact(profile, mod)
        previous = old["version"]
        version = future[mod]
        if mod in OAK:
            original_version, original_hash, _, pin, relative, source = OAK[mod]
            if (previous, old["sha256"]) != (original_version, original_hash) or old.get("side") != "server":
                raise ValueError(f"Unexpected selected predecessor for {mod}")
            path = TESTING / relative
            successor = checked(path, pin)
            source = "development/experiments/" + source
            unchanged = None
        else:
            if not filename.endswith(f"-{previous}.jar"):
                raise ValueError(f"Cannot version the selected filename: {filename}")
            successor, unchanged = rewrite_jar(raw, mod, previous, version, retargets[mod],
                                               ABI_TOOL["replace_value"])
            path = OUT / (filename.removesuffix(f"-{previous}.jar") + f"-{version}.jar")
            source = HERE.relative_to(ROOT).as_posix()
        records = metadata_records(successor, path.name)
        visible = [record for artifact in records for record in artifact["mods"]]
        if len(visible) != 1 or (visible[0]["id"], visible[0]["version"]) != (mod, version) or len(records) != 1:
            raise ValueError(f"Successor declaration changed scope: {mod}")
        updated = dict(old, path=path.relative_to(ROOT).as_posix(), sha256=digest(successor),
                       version=version, source=source)
        result[mod] = {
            "owner": owner,
            "before": old,
            "after": updated,
            "retargeted_ranges": {key: {"from": values[0], "to": values[1]}
                                  for key, values in sorted(retargets.get(mod, {}).items())},
            "preserved_member_sha256": unchanged,
        }
        raw_outputs[mod] = successor
    return result, raw_outputs


def check_final(profile, changed, future, raw_outputs):
    # All unaffected dependency declarations and exact bytes have a .207 passing server witness.
    # Re-evaluate every edge incident to a changed carrier in the actual rewritten metadata.
    edges = [edge for edge in profile.edges if edge.owner not in changed and edge.target in changed]
    for mod, raw in raw_outputs.items():
        filename = Path(profile.compiled[mod][1]["path"]).name
        placement = profile.declarations[mod][0][3]
        for artifact in metadata_records(raw, filename):
            for record in artifact["mods"]:
                edges.extend(edge_rows(record, filename, "embedding" in artifact, placement))
    tuples = []
    for edge in edges:
        if edge.target in changed and not active(edge, profile):
            continue
        values = [row[1] for row in profile.declarations.get(edge.target, ())
                  if edge.side == "BOTH" or row[3] in ("BOTH", edge.side)]
        if edge.target in changed:
            values = [future[edge.target]]
        elif edge.target in ("minecraft", "neoforge"):
            # The known good platform aliases are retained exactly for all updated carriers.
            if edge not in profile.edges:
                raise ValueError(f"The successor introduced a platform change: {edge}")
            continue
        if not values:
            if edge.kind == "required":
                raise ValueError(f"Successor has no selected required provider: {edge}")
            continue
        if any(v is None or v.startswith("$") for v in values):
            if edge not in profile.edges:
                raise ValueError(f"No precise version for a new declaration: {edge}")
            continue
        tuples.append((edge, values))
    comparisons = sorted({(edge.constraint, value) for edge, values in tuples if edge.constraint and
                          edge.constraint.strip() != "*" for value in values})
    matches = maven_range_matches(comparisons)
    for edge, values in tuples:
        available = any(accepts(edge.constraint, value, matches) for value in values)
        if available == (edge.kind == "incompatible"):
            raise ValueError(f"Unsatisfied changed selected dependency: {edge}, available {values}")
    return len(tuples)


def component_replacements(profile, changes):
    owners = defaultdict(dict)
    for mod, entry in changes.items():
        owner, row = profile.compiled[mod]
        if entry["before"] != row:
            raise ValueError(f"Replacement owner not identical in a package variant: {profile.name} {mod}")
        owners[owner][mod] = entry["after"]
    result = {}
    for key, updates in sorted(owners.items()):
        before = profile.plan["components"][key]
        after = deepcopy(before)
        after["compiled"] = [updates.get(row["mod_id"], row) for row in before["compiled"]]
        result[key] = {"previous_sha256": digest(encode_json(before)), "definition": after}
    return result


def main():
    with SERVER.open("rb") as source:
        from hashlib import file_digest
        if file_digest(source, "sha256").hexdigest() != EXPECTED_SERVER:
            raise ValueError("The original server archive differs from the immutable upstream baseline")
    cache = {}
    with ZipFile(SERVER) as original:
        profiles = [profile_from(name, pin, original, cache) for name, pin in PROFILE_PINS.items()]
    print(f"Verified four archive pairs and {len(cache)} unique direct artifact inputs", flush=True)
    future, matches = checks(profiles)
    reference = profiles[0]
    expected, retargets, rounds, _ = plan_retargets(reference, future, matches)
    for profile in profiles[1:]:
        changed, updates, its_rounds, _ = plan_retargets(profile, future, matches)
        if (changed, updates, its_rounds) != (expected, retargets, rounds):
            raise ValueError(f"The Oak closure depends on the profile: {profile.name}")

    changes, raw_outputs = create_outputs(reference, expected, retargets, future)
    old_roots = [original_artifact(reference, mod)[1] for mod in OAK]
    all_compiled_consumers = {}
    for profile in profiles:
        for mod in profile.compiled:
            if mod in OAK:
                continue
            filename, raw = original_artifact(profile, mod)
            if filename in all_compiled_consumers and digest(all_compiled_consumers[filename]) != digest(raw):
                raise ValueError(f"Compiled consumer filename has different bytes across variants: {filename}")
            all_compiled_consumers[filename] = raw
    abi = verify_abi(old_roots, (raw_outputs[mod] for mod in OAK), all_compiled_consumers)
    print(f"Preserved provider ABI and checked {abi['consumer_project_jars_checked']} compiled project JARs", flush=True)

    proposals, evidence = {}, {}
    for profile in profiles:
        checked_edges = check_final(profile, expected, future, raw_outputs)
        proposals[profile.name] = component_replacements(profile, changes)
        evidence[profile.name] = {
            "archive_sha256": profile.receipt["archive_sha256"],
            "release_lock_sha256": profile.receipt["shared_lock_sha256"],
            "physical_scope": profile.physical_counts,
            "verified_final_affected_dependency_edges": checked_edges,
            "owners_changed": sorted(proposals[profile.name]),
        }
    for mod, entry in changes.items():
        if mod not in OAK:
            publish(ROOT / entry["after"]["path"], raw_outputs[mod])
    proposal = {"status": "UNSELECTED", "profiles": proposals}
    publish(OUT / "component-replacements.json", encode_json(proposal))
    record = {
        "status": "STATIC_COMPATIBILITY_PASSED",
        "requirements": ["CITY-01", "AUD-03"],
        "baseline_profiles": evidence,
        "root_mod_ids": sorted(OAK),
        "retarget_rounds": rounds,
        "metadata_only_jars": len(retargets),
        "metadata_only_edges_retargeted": sum(map(len, retargets.values())),
        "all_replacement_jars": len(changes),
        "artifacts": changes,
        "binary_abi": abi,
        "proposal_sha256": digest(encode_json(proposal)),
        "source_sha256": {name: digest((HERE / name).read_bytes())
                          for name in ("artifacts.py", "build.py", "README.md")},
        "minecraft_launched": False,
        "runtime_status": "NOT RUN",
        "closure_scope": "All four exact .207 pairs, locked dedicated artifacts including declared JarJar children, and available selected client-only additions. CurseForge-only baseline client artifacts, runtime JarJar choice and gameplay remain separate.",
    }
    publish(OUT / "verification.json", encode_json(record))
    print(f"PASS {len(changes)} exact replacements and {record['metadata_only_edges_retargeted']} "
          f"necessary consumer ranges across all four Integrated.207 variants", flush=True)
    print(f"{digest(encode_json(proposal))}  component-replacements.json", flush=True)
    print(f"{digest(encode_json(record))}  verification.json", flush=True)


if __name__ == "__main__":
    main()
