"""Bind the authored HNN cohort to all four exact Integrated.208 variants."""
from collections import defaultdict
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from runpy import run_path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
EXPERIMENTS = HERE.parent
SOURCE = EXPERIMENTS / "claude-wave-hnn/starlight-hunters"
BUILD = ROOT / "testing/starlight-hunters-integrated208-build"
sys.path[:0] = [str(EXPERIMENTS / "preview-migration"), str(ROOT / "development/tools")]

from audit_candidate_chunk_tickets import pinned_jar
from build_candidate import require_baseline
from build_release import SERVER, encode_json, locked_jars, locked_overlays, sha256
from preflight import digest, read_package

PLAN = "integrated-development-candidate-208"
VERSION = "0.1.0-dev.integrated.208"
COMPONENT = "hnn-starlight-hunters"
GUIDE = {
    "source": (HERE / "hnn_starlight_hunters.json").relative_to(ROOT).as_posix(),
    "destination": "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/hnn_starlight_hunters.json",
}
MODES = {"": "", "-stellar-1": "-stellar.1", "-mobility-1": "-mobility.1", "-skyfall-1": "-skyfall.1"}


def need(condition, message):
    if not condition:
        raise ValueError(message)


def indexed_models(archive, label, data):
    definitions = defaultdict(list)
    data["index_models"](archive, label, definitions, nested=True)
    return set(definitions), set(data["by_entity"](definitions))


def main():
    native = run_path(str(SOURCE / "build.py"))
    data = run_path(str(EXPERIMENTS / "hnn-coverage-next/audit.py"))
    authored_receipt = native["AUDIT"].read_bytes()
    need(digest(authored_receipt) == "14eb473c1f52c55c69c163ac7188c7baa62158193681e1040b396c06974ffe98",
         "The authored native HNN receipt has changed")
    authored_audit = json.loads(authored_receipt)
    authored_plan = json.loads((SOURCE / "plan-proposal.json").read_bytes())
    rows = json.loads((SOURCE / "cohort.json").read_bytes())
    entities, selected_models = {row["entity"] for row in rows}, {native["model_id"](row) for row in rows}
    need(len(rows) == len(entities) == len(selected_models) == 7, "Expected seven distinct authored models")
    plan = deepcopy(authored_plan["components"][COMPONENT])
    expected = native["overlay"](rows)
    expected[GUIDE["destination"]] = (ROOT / GUIDE["source"]).read_bytes()
    plan["overlays"].append(GUIDE)
    plan["depends_on"].append("field-manual")
    need(len(expected) == len(plan["overlays"]) == 10, "The HNN destinations differ from their generated data")
    for entry in plan["overlays"]:
        raw = (ROOT / entry["source"]).read_bytes()
        need(raw == expected[entry["destination"]], f"Changed HNN overlay {entry['destination']}")
        if entry != GUIDE:
            need(digest(raw) == authored_audit["entries_sha256"][entry["destination"]], entry["destination"])

    cache, profiles = {}, {}
    original_checksum = sha256(SERVER)
    with ZipFile(SERVER) as original:
        original_index = indexed_models(original, SERVER.name, data)
        for mode, suffix in MODES.items():
            version = VERSION + suffix
            package = read_package(ROOT / "testing/packaged-candidates" / version)
            receipt = json.loads((ROOT / f"reference/audits/{PLAN}{mode}.json").read_bytes())
            locked = locked_jars(package.lock)
            need(receipt["archive_sha256"] == package.sums
                 and receipt["shared_lock_sha256"] == digest(package.lock_bytes)
                 and original_checksum == package.lock["upstream"]["server_sha256"], f"Wrong .208 baseline {version}")
            need(all(locked.get(name) == pin for name, pin in authored_audit["providers_sha256"].items()),
                 f"Changed native providers in {version}")
            require_baseline(plan, locked)
            need(set(plan["depends_on"]) <= set(package.lock["development_candidate"]["components"]),
                 f"Missing HNN or manual prerequisite in {version}")
            files = locked_overlays(package.lock, "server")
            need(not {name.casefold() for name in expected} & {name.casefold() for name in files},
                 f"Destination collision in {version}")
            lock_rows = {row["filename"]: row for row in (*package.lock["additions"], *package.lock["replacements"])
                         if row["server"]}
            with ZipFile(package.directory / "ATM10-Expanded-Server.zip") as server:
                all_models, all_entities = (set(items) for items in original_index)
                model_ids, model_entities = indexed_models(server, version, data)
                all_models.update(model_ids)
                all_entities.update(model_entities)
                for filename, checksum in sorted(locked.items()):
                    if checksum not in cache:
                        raw, source = pinned_jar(server, original, filename, checksum, lock_rows.get(filename))
                        need(raw is not None and digest(raw) == checksum, f"Unavailable exact HNN input {filename} ({source})")
                        with ZipFile(BytesIO(raw)) as jar:
                            cache[checksum] = indexed_models(jar, filename, data)
                    model_ids, model_entities = cache[checksum]
                    all_models.update(model_ids)
                    all_entities.update(model_entities)
                need(not (selected_models & all_models or entities & all_entities), f"Prior HNN model overlap in {version}")
                for member in server.namelist():
                    if member.startswith("overlay/") and any(member.endswith('/' + item['loot_table'])
                                                            for item in authored_audit["verified_models"]):
                        raise ValueError(f"Pack overrides a reviewed native drop table: {member}")
            profiles[version] = {"archive_sha256": package.sums, "shared_lock_sha256": digest(package.lock_bytes),
                                 "locked_server_jars": len(locked), "existing_model_ids": len(all_models)}

    proposal = encode_json({"status": "UNSELECTED", "baseline": VERSION, "components": {COMPONENT: plan}})
    proof = {
        "status": "STATIC_HANDOFF_PASSED", "profiles": profiles,
        "authored_receipt_sha256": digest(authored_receipt), "proposal_sha256": digest(proposal),
        "providers_sha256": authored_audit["providers_sha256"], "new_models": sorted(selected_models),
        "overlays_sha256": {name: digest(raw) for name, raw in sorted(expected.items())},
        "minecraft_launched": False,
    }
    native["freeze"](BUILD / "proposal.json", proposal)
    native["freeze"](BUILD / "verification.json", encode_json(proof))
    print("PASS seven HNN models and the Field Manual entry against all four exact Integrated.208 variants.")


if __name__ == "__main__":
    main()
