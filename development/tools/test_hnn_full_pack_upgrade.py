"""Verify the exact Preview.10 pack with the isolated HNN publisher replacement."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from build_hnn_wildlife import HNN, RUNTIME
from preserve_hnn_mimic import BASELINE_SHA256, PACK_NAME, mimic_overlay
from smoke_server import ROOT, settings
from stage_server import sha256
from test_hnn_data_center import FIXTURE as CENTER_FIXTURE, run
from test_hnn_mimic_upgrade import FIXTURE as MIMIC_FIXTURE
from test_native_chunk_activity import stage_full_payload

PORT = 25591
AUDIT = ROOT / "reference/audits/hnn-6.6.0-upgrade.json"
BASELINE_VERSION = "0.1.0-preview.10"
FIXTURES = {
    "kubejs/server_scripts/atmx_hnn_data_center_test_only.js": CENTER_FIXTURE,
    "kubejs/server_scripts/atmx_hnn_mimic_test_only.js": MIMIC_FIXTURE,
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def candidate(review):
    path = (ROOT / review["path"]).resolve(strict=True)
    if (
        path.parent != ROOT / "downloads/candidates"
        or review["release_version"] != "1.21.1-6.6.0"
        or sha256(path) != review["sha256"]
        or review["isolated_mimic_preservation"] != "PASSED"
        or review["isolated_world_migration"] != "PASSED"
    ):
        raise ValueError("The reviewed HNN candidate differs from the isolated upgrade witness")
    return path


def active_settings(port):
    return {"server-ip": "127.0.0.1", "server-port": str(port), "online-mode": "true",
            "white-list": "true", "enforce-whitelist": "true", "enable-rcon": "false",
            "enable-query": "false", "max-players": "6", "level-name": "baseline-world"}


def inventory(instance):
    return {path.name: sha256(path) for path in sorted((instance / "mods").glob("*.jar"))}


def prepare(instance):
    source = RUNTIME / "release-lock.json"
    lock = read(source)
    review = read(AUDIT)
    new_jar = candidate(review)
    package_lock = ROOT / "server/package/release-lock.json"
    if lock["version"] != BASELINE_VERSION or source.read_bytes() != package_lock.read_bytes():
        raise ValueError("Preparation requires the exact Preview.10 dedicated package")
    instance.mkdir()
    mods = stage_full_payload(instance, lock)
    if mods[HNN] != BASELINE_SHA256:
        raise ValueError("The baseline HNN component does not match the previously verified JAR")
    old_jar = instance / "mods" / HNN
    packed = mimic_overlay(old_jar)
    hashes = {entry: hashlib.sha256(payload).hexdigest() for entry, payload in packed.items()}
    if hashes != review["publisher_data_diff"]["generated_overlay_sha256"]:
        raise ValueError("The generated preservation overlay differs from the native witness")
    old_jar.rename(instance / HNN)
    shutil.copy2(new_jar, instance / "mods" / new_jar.name)
    mods.pop(HNN)
    mods[new_jar.name] = review["sha256"]
    for entry, payload in packed.items():
        destination = instance / "config/openloader/packs" / PACK_NAME / entry
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as output:
            output.write(payload)
    for relative, fixture in FIXTURES.items():
        destination = instance / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as output:
            output.write(fixture.read_bytes())
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    (instance / "tmp").mkdir(exist_ok=True)
    for name, content in (
        ("eula.txt", "eula=true\n"),
        ("whitelist.json", "[]\n"),
        ("server.properties", "".join(f"{key}={value}\n" for key, value in {
            **active_settings(PORT), "level-seed": "102621586", "view-distance": "8", "simulation-distance": "5",
        }.items())),
    ):
        (instance / name).write_text(content, encoding="ascii", newline="\n")
    with (instance / "user_jvm_args.txt").open("a", encoding="utf-8", newline="\n") as stream:
        stream.write("\n-Duser.language=en\n-Duser.country=US\n")
    write(instance / "test-preflight.json", {
        "base_version": BASELINE_VERSION, "base_lock_sha256": sha256(source),
        "mods": mods, "removed_jar_sha256": BASELINE_SHA256,
        "candidate_sha256": review["sha256"], "preservation_overlay_sha256": hashes,
        "fixtures_sha256": {relative: sha256(file) for relative, file in FIXTURES.items()},
    })


def verify_runtime(result, log_path):
    review = read(AUDIT)
    mimic_witness = read(ROOT / review["mimic_witness"])
    marker = "ATMX_HNN_MIMIC "
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    model = next((json.loads(line.split(marker, 1)[1]) for line in lines if marker in line), None)
    if model is None or model != mimic_witness["runs"]["baseline"]["model"]:
        raise ValueError("The full pack did not preserve the native original mimic selections")
    result["mimic"] = model
    if (result["unpowered_tickets"] != {"nonTicking": 0, "ticking": 0}
        or result["released_tickets"] != {"nonTicking": 0, "ticking": 0}
        or result["production"] != {"models": 25, "beef": 800, "base": 25, "consumedFe": 720000}):
        raise ValueError("The full pack did not repeat the exact native Data Center witness")


def verify(instance, evidence):
    preflight = read(instance / "test-preflight.json")
    baseline = read(RUNTIME / "release-lock.json")
    review = read(AUDIT)
    jar = candidate(review)
    expected = {Path(entry["path"]).name: entry["sha256"] for entry in baseline["baseline_server_jars"]}
    expected.update({mod["filename"]: mod["sha256"] for mod in baseline["additions"] if mod["server"]})
    if (
        preflight["base_lock_sha256"] != sha256(RUNTIME / "release-lock.json")
        or baseline["version"] != BASELINE_VERSION
        or expected.pop(HNN) != sha256(instance / HNN)
    ):
        raise ValueError("The full-pack preparation differs from the active baseline")
    expected[jar.name] = review["sha256"]
    if expected != preflight["mods"] or inventory(instance) != expected:
        raise ValueError("The test JAR inventory differs from its exact expected replacement")
    for name, digest in baseline["overlay_sha256"].items():
        if sha256(instance / name) != digest:
            raise ValueError(f"Unchanged overlay differs from the baseline lock: {name}")
    for entry, digest in review["publisher_data_diff"]["generated_overlay_sha256"].items():
        if sha256(instance / "config/openloader/packs" / PACK_NAME / entry) != digest:
            raise ValueError(f"The mimic overlay differs from the isolated witness: {entry}")
    for relative, fixture in FIXTURES.items():
        if sha256(instance / relative) != sha256(fixture):
            raise ValueError(f"Fixture has changed: {relative}")
    actual = settings(instance)
    if (
        any(actual.get(key) != value for key, value in active_settings(PORT).items())
        or read(instance / "whitelist.json") != []
    ):
        raise ValueError("The isolated runtime settings differ from their safe test policy")
    evidence.mkdir()
    result = {
        "status": "FAILED", "base_version": baseline["version"], "port": PORT,
        "complete_jar_count": len(expected), "replacement_sha256": review["sha256"],
        "base_lock_sha256": preflight["base_lock_sha256"],
        "preservation_overlay_sha256": preflight["preservation_overlay_sha256"],
        "authenticated_players": 0,
    }
    try:
        run(instance, evidence, result, startup_timeout=330)
        verify_runtime(result, evidence / "server.console.log")
        result["status"] = "PASSED"
        print("PASSED: the full pack preserved the native mimic and Data Center results with zero shell tickets.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        write(evidence / "results.json", result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-hnn-full-upgrade-[a-z0-9-]+", args.instance):
        parser.error("Choose a fresh expanded-hnn-full-upgrade instance")
    instance = ROOT / "testing" / args.instance
    evidence = ROOT / "benchmarks" / args.instance
    if any(path.resolve() != path for path in (instance, evidence)) or evidence.exists():
        raise ValueError("Use a fresh disposable witness name")
    if args.prepare:
        prepare(instance)
    else:
        if not (instance / "test-preflight.json").is_file() or (instance / "baseline-world").exists():
            raise ValueError("Prepare a fresh isolated instance before starting the witness")
        verify(instance, evidence)


if __name__ == "__main__":
    main()