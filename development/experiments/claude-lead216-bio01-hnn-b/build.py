"""Build and statically verify the cohort-b HNN models (BIO-01, BIO-02) for Integrated.215, cohort B.

Adds ordinary Hostile Neural Networks 6.6.0 data models (Twilight Forest Tiny Bird, Undergarden
Stoneborn, Bumblezone Beehemoth and Honey Slime) with the same native model format, entity-tag
admission and per-entity checks as claude-wave-hnn/starlight-hunters. Beyond that cohort it
re-runs the full closure coverage audit over EVERY Integrated.215 profile server archive (base,
stellar.1, mobility.1, skyfall.1), requiring in each that none of these entities or model IDs is
already covered, and that each is still classified as a natural-spawn direct-loot candidate.
Boss-tagged entities are rejected. Minecraft is not launched.

Usage: py -3.13 -B development/experiments/claude-lead216-bio01-hnn-b/build.py
"""
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[1].parent
HUNTERS = ROOT / "development/experiments/claude-wave-hnn/starlight-hunters"
sys.path[:0] = [str(HUNTERS.parent), str(HUNTERS), str(ROOT / "development/tools")]
import coverage_audit  # noqa: E402
import importlib.util  # noqa: E402

spec = importlib.util.spec_from_file_location("hunters_build", HUNTERS / "build.py")
hb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hb)
from build_release import write_zip  # noqa: E402

VERSION = "0.1.1"
BUILD = ROOT / "testing/claude-lead216-bio01-hnn-b"
OVERLAY_ZIP = BUILD / f"atmx-hnn-cohort-b-{VERSION}-overlay.zip"
AUDIT = BUILD / f"atmx-hnn-cohort-b-{VERSION}-audit.json"
PACKAGES = ROOT / "testing/packaged-candidates"
PROFILES = {  # directory -> receipt -> pinned server archive SHA-256 (from reference/audits receipts)
    "0.1.0-dev.integrated.215": "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6",
    "0.1.0-dev.integrated.215-stellar.1": None,
    "0.1.0-dev.integrated.215-mobility.1": None,
    "0.1.0-dev.integrated.215-skyfall.1": None,
}
RECEIPTS = {"0.1.0-dev.integrated.215": "215", "0.1.0-dev.integrated.215-stellar.1": "215-stellar-1",
            "0.1.0-dev.integrated.215-mobility.1": "215-mobility-1", "0.1.0-dev.integrated.215-skyfall.1": "215-skyfall-1"}
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
JARS = {
    "creeperoverhaul": "CreeperOverhaul-neoforge-1.21.1-4.0.6.jar",
    "evilcraft": "evilcraft-1.21.1-neoforge-1.2.100.jar",
    "forbidden_arcanus": "forbidden_arcanus-1.21.1-2.6.2.jar",
    "irons_spellbooks": "irons_spellbooks-1.21.1-3.16.3.jar",
}
PROVIDER_SHA = {name: None for name in JARS.values()}  # hashes are taken from each profile lock and recorded
LANG = "kubejs/assets/atm10expanded_cohort_b/lang/en_us.json"
TAG_SCRIPT = "kubejs/server_scripts/atmx_hnn_cohort_b.js"
MODEL_PREFIX = "atm10expanded:ordinary/cohortb_"
BOSS_OR_ENCOUNTER_MARK = "c:bosses"
require, digest, json_bytes, freeze = hb.require, hb.digest, hb.json_bytes, hb.freeze


def verify_row(row, provider, registry):
    """hb.verify_row, extended: natural habitat may come from the provider's own biome file or from a
    positive add_spawns biome modifier that names the entity."""
    try:
        return hb.verify_row(row, provider, registry)
    except ValueError as error:
        if not str(error).startswith("No positive natural biome spawn"):
            raise
    habitats = {}
    for member in sorted(provider.namelist()):
        if "/neoforge/biome_modifier/" not in member or not member.endswith(".json"):
            continue
        raw = provider.read(member)
        data = json.loads(raw.decode("utf-8-sig"))
        if data.get("type") != "neoforge:add_spawns":
            continue
        spawners = data.get("spawners", [])
        spawners = [spawners] if isinstance(spawners, dict) else spawners
        for spawn in spawners:
            if (spawn.get("type") == row["entity"] and spawn.get("weight", 0) > 0 and spawn.get("minCount", 0) > 0
                    and spawn["maxCount"] >= spawn["minCount"]):
                habitats[member] = {"modifier": "add_spawns", "weight": spawn["weight"],
                                    "count": [spawn["minCount"], spawn["maxCount"]], "sha256": digest(raw)}
    require(habitats, "No positive natural spawn (biome or add_spawns): " + row["entity"])
    # Re-run the native name and loot checks with the habitat requirement satisfied.
    patched = {"entity": row["entity"], "outputs": row["outputs"], "simulation_fe_per_tick": row["simulation_fe_per_tick"]}
    namespace, path = row["entity"].split(":")
    loot_member = f"data/{namespace}/loot_table/entities/{path}.json"
    loot_raw = provider.read(loot_member)
    loot = json.loads(loot_raw)
    require(loot.get("type") == "minecraft:entity", "Unexpected loot table type: " + loot_member)
    branches = {}
    for item in patched["outputs"]:
        matches = [(pool, entry) for pool in loot["pools"] for entry in pool["entries"]
                   if entry.get("type") == "minecraft:item" and entry.get("name") == item
                   and not pool.get("conditions") and not entry.get("conditions")]
        require(len(matches) == 1, "Expected one unconditional native loot branch for " + item)
        pool, entry = matches[0]
        bounds = hb.count_bounds(entry)
        require(pool["rolls"] == 1 and not pool.get("bonus_rolls") and bounds[1] >= 1,
                "Fabricator count 1 exceeds the native single-roll drop for " + item)
        branches[item] = {"rolls": pool["rolls"], "count": bounds}
    require(row["entity"] in registry and registry[row["entity"]]["category"] != "misc",
            "Entity absent from the historical registry witness: " + row["entity"])
    return {"entity": row["entity"], "model": model_id(row), "simulation_fe_per_tick": row["simulation_fe_per_tick"],
            "fabricator_outputs_count_1": row["outputs"], "habitats": habitats, "loot_table": loot_member,
            "loot_sha256": digest(loot_raw), "native_branches": branches}


def model_id(row):
    return MODEL_PREFIX + row["entity"].split(":", 1)[1]


def overlay(rows):
    entries, trivia = {}, {}
    listing = ",\n".join(f"        '{e}'" for e in sorted(row["entity"] for row in rows))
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
            "trivia": key, "fabricator_drops": [{"id": item, "count": 1} for item in row["outputs"]]})
    entries[LANG] = json_bytes(dict(sorted(trivia.items())))
    return entries


def closure(profile, rows, expected_sha):
    """Run the lane coverage audit on one profile archive; return the per-entity classification."""
    package = PACKAGES / profile / "ATM10-Expanded-Server.zip"
    actual = digest(package.read_bytes())
    receipt = json.loads((ROOT / f"reference/audits/integrated-development-candidate-{RECEIPTS[profile]}.json").read_text())
    require(actual == receipt["archive_sha256"]["ATM10-Expanded-Server.zip"], "Archive differs from receipt: " + profile)
    if expected_sha:
        require(actual == expected_sha, "Unexpected archive: " + profile)
    coverage_audit.PACKAGE = package
    index, missing = coverage_audit.collect()
    covered = {e: m for m, rec in index.models.items() for e in rec["entities"]}
    mine = {row["entity"] for row in rows}
    collisions = {e: covered[e] for e in mine if e in covered}
    collisions.update({model_id(r): "model ID" for r in rows if model_id(r) in index.models})
    require(not collisions, f"{profile}: existing coverage collides: {collisions}")
    require(not (mine & index.bosses), f"{profile}: a boss-tagged entity is in the cohort")
    classes = {}
    for entity in sorted(mine):
        verdict = coverage_audit.classify(entity, index, set())
        require(verdict == "CANDIDATE_NATURAL_SPAWN_AND_DIRECT_LOOT", f"{profile}: {entity} is {verdict}")
        classes[entity] = verdict
    # Any other model reading these entity tags or outputs is irrelevant; also confirm the guard tag exists.
    return {"archive_sha256": actual, "models_indexed": len(index.models), "covered_entities": len(covered),
            "classification_before": classes, "unavailable_third_party_server_jars": missing,
            "boss_tag_members": len(index.bosses)}, package


SIBLINGS = ("claude-lead216-bio01-hnn", "claude-lead216-bio06")  # hnn-dimension-cohort, hnn-aquatic-routes


def sibling_check(rows, entries):
    """Reject any entity or overlay path already used by the sibling components."""
    mine = {r["entity"] for r in rows}
    found = {}
    for name in SIBLINGS:
        base = SOURCE.parent / name / "kubejs"
        require(base.is_dir(), "Sibling component missing: " + name)
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(base).as_posix()
            require("kubejs/" + relative not in entries, f"Overlay path collides with {name}: {relative}")
            if "/data_models/" in relative:
                entity = json.loads(path.read_text(encoding="utf-8")).get("entity")
                if entity in mine:
                    found[entity] = name
    require(not found, f"Entity already modeled by a sibling component: {found}")
    return sorted(SIBLINGS)


def main():
    rows = json.loads((SOURCE / "cohort.json").read_bytes())
    require(len(rows) >= 1 and len({r["entity"] for r in rows}) == len(rows)
            and all(0 < r["simulation_fe_per_tick"] <= 256 and re.fullmatch(r"#[0-9A-F]{6}", r["name_color"])
                    and r["outputs"] and r["trivia"] for r in rows), "Expected distinct finite rows")
    BUILD.mkdir(parents=True, exist_ok=True)
    profiles, guards = {}, set()
    for profile, expected in PROFILES.items():
        result, package = closure(profile, rows, expected)
        with zipfile.ZipFile(package) as server:
            lock = json.loads(server.read("release-lock.json"))
            guard_raw = server.read(hb.GUARD)
        require((lock["minecraft"], lock["neoforge"]) == ("1.21.1", "21.1.266"), "Unexpected platform: " + profile)
        require(any(e["filename"] == hb.HNN.name and e["sha256"] == hb.PROVIDERS[hb.HNN.name]
                    for e in lock["replacements"]), "HNN 6.6.0 not selected: " + profile)
        baseline = {Path(e["path"]).name: e["sha256"] for e in lock["baseline_server_jars"]}
        for name in JARS.values():
            require(name in baseline, f"{profile}: provider is not an unchanged baseline JAR: {name}")
            require(digest((MODS / name).read_bytes()) == baseline[name], f"{profile}: local provider differs: {name}")
            if PROVIDER_SHA[name]:
                require(baseline[name] == PROVIDER_SHA[name], "Unexpected provider hash: " + name)
        require(digest(guard_raw) == hb.PROVIDERS[Path(hb.GUARD).name], "Unexpected wildlife guard: " + profile)
        guards.add(digest(guard_raw))
        guard_path = BUILD / Path(hb.GUARD).name
        if not guard_path.exists():
            guard_path.write_bytes(guard_raw)
        result["provider_sha256"] = {n: baseline[n] for n in JARS.values()}
        profiles[profile] = result
    native = hb.verify_native(BUILD / Path(hb.GUARD).name)
    registry = json.loads(coverage_audit.REGISTRY.read_text(encoding="utf-8"))
    archives = {ns: zipfile.ZipFile(MODS / name) for ns, name in JARS.items()}
    verified = [verify_row(row, archives[row["entity"].split(":")[0]], registry) for row in rows]
    for row, record in zip(rows, verified):
        record["model"] = model_id(row)
    entries = overlay(rows)
    siblings = sibling_check(rows, entries)
    for relative, raw in entries.items():
        freeze(SOURCE / relative, raw)
    tmp = BUILD / (OVERLAY_ZIP.name + ".tmp")
    tmp.unlink(missing_ok=True)
    write_zip(tmp, entries)
    zipped = tmp.read_bytes()
    tmp.unlink()
    freeze(OVERLAY_ZIP, zipped)
    audit = {
        "component": "hnn-cohort-b", "version": VERSION, "requirements": ["BIO-01", "BIO-02"],
        "profiles": profiles, "sibling_components_checked": siblings, "wildlife_guard_sha256": sorted(guards), "native_interfaces": native,
        "overlay_zip_sha256": digest(zipped),
        "entries_sha256": {p: digest(raw) for p, raw in sorted(entries.items())},
        "source_sha256": {n: digest((SOURCE / n).read_bytes()) for n in ("cohort.json", "build.py")},
        "verified_models": verified, "minecraft_launched": False,
        "pending_runtime": ["KubeJS tag load", "HNN registry decode and client sync", "natural blank-model attunement",
                            "Simulation Chamber and Loot Fabricator production"],
    }
    freeze(AUDIT, json_bytes(audit))
    print(f"PASS {len(verified)} models; closure clean over {len(profiles)} Integrated.215 profiles")
    print(f"PASS overlay {digest(zipped)}")
    print(AUDIT)


if __name__ == "__main__":
    main()
