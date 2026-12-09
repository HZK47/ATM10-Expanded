"""Build and statically verify the dimension-cohort HNN models (BIO-01, BIO-02) for Integrated.215.

Adds four ordinary Hostile Neural Networks 6.6.0 data models (Twilight Forest Tiny Bird, Undergarden
Stoneborn, Bumblezone Beehemoth and Honey Slime) with the same native model format, entity-tag
admission and per-entity checks as claude-wave-hnn/starlight-hunters. Beyond that cohort it
re-runs the full closure coverage audit over EVERY Integrated.215 profile server archive (base,
stellar.1, mobility.1, skyfall.1), requiring in each that none of these entities or model IDs is
already covered, and that each is still classified as a natural-spawn direct-loot candidate.
Boss-tagged entities are rejected. Minecraft is not launched.

Usage: py -3.13 -B development/experiments/claude-lead216-bio01-hnn/build.py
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

VERSION = "0.1.0"
BUILD = ROOT / "testing/claude-lead216-bio01-hnn"
OVERLAY_ZIP = BUILD / f"atmx-hnn-dimension-cohort-{VERSION}-overlay.zip"
AUDIT = BUILD / f"atmx-hnn-dimension-cohort-{VERSION}-audit.json"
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
    "twilightforest": "twilightforest-1.21.1-4.8.3345-universal.jar",
    "undergarden": "The_Undergarden-1.21.1-0.9.6.jar",
    "the_bumblezone": "the_bumblezone-7.17.3+1.21.1-neoforge.jar",
}
PROVIDER_SHA = {
    JARS["twilightforest"]: None,  # filled from the profile lock baseline, checked below
    JARS["undergarden"]: "49e3db6ce2cf6864e9d45f0633de95bc3ef72cbd5ebffee493fca7198d30ccb0",
    JARS["the_bumblezone"]: "859d87b44d3d17c63f38317ac34d124e30b6de8c3043fa61ee987ff8b1f236d6",
}
LANG = "kubejs/assets/atm10expanded_dimension_cohort/lang/en_us.json"
TAG_SCRIPT = "kubejs/server_scripts/atmx_hnn_dimension_cohort.js"
MODEL_PREFIX = "atm10expanded:ordinary/dimension_"
BOSS_OR_ENCOUNTER_MARK = "c:bosses"
require, digest, json_bytes, freeze = hb.require, hb.digest, hb.json_bytes, hb.freeze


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


def main():
    rows = json.loads((SOURCE / "cohort.json").read_bytes())
    require(len(rows) == 4 and len({r["entity"] for r in rows}) == 4
            and all(0 < r["simulation_fe_per_tick"] <= 256 and re.fullmatch(r"#[0-9A-F]{6}", r["name_color"])
                    and r["outputs"] and r["trivia"] for r in rows), "Expected four distinct finite rows")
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
    verified = [hb.verify_row(row, archives[row["entity"].split(":")[0]], registry) for row in rows]
    for row, record in zip(rows, verified):
        record["model"] = model_id(row)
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
        "component": "hnn-dimension-cohort", "version": VERSION, "requirements": ["BIO-01", "BIO-02"],
        "profiles": profiles, "wildlife_guard_sha256": sorted(guards), "native_interfaces": native,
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
