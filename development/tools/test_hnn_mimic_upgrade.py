"""Verify the original, updated, and preserved mimic production catalogs in NeoForge."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from build_hnn_wildlife import HNN, RUNTIME
from preserve_hnn_mimic import PACK_NAME, mimic_overlay
from smoke_server import Console, READY, ROOT, SAVE
from stage_server import sha256

PORT = 25590
FIXTURE = Path(__file__).with_name("fixtures") / "hnn_mimic_upgrade.js"
MODS = (
    "Placebo-1.21.1-9.9.4.jar", "artifacts-neoforge-13.2.5.jar", "curios-neoforge-9.5.1+1.21.1.jar",
    "kubejs-neoforge-2101.7.2-build.381.jar", "rhino-2101.2.8-build.91.jar",
    "OpenLoader-neoforge-1.21.1-21.1.5.jar", "prickle-neoforge-1.21.1-21.1.11.jar",
)


def prepare(parent, phase, sources, baseline, candidate, packed):
    instance = parent / phase
    for name in ("mods", "tmp", "kubejs/server_scripts"):
        (instance / name).mkdir(parents=True)
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    for source in (*sources, baseline if phase == "baseline" else candidate):
        shutil.copy2(source, instance / "mods" / source.name)
    if phase == "preserved":
        for entry, content in packed.items():
            path = instance / "config/openloader/packs" / PACK_NAME / entry
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    shutil.copy2(FIXTURE, instance / "kubejs/server_scripts/atmx_hnn_mimic_test_only.js")
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        f"server-ip=127.0.0.1\nserver-port={PORT}\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nlevel-seed=8621266\n"
        "view-distance=5\nsimulation-distance=4\n", encoding="ascii",
    )
    (instance / "user_jvm_args.txt").write_text(
        "-Xms512M\n-Xmx1536M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii",
    )
    return instance


def observe(instance, evidence, phase):
    log_path = evidence / f"{phase}.console.log"
    console = Console(instance, log_path)
    try:
        ready = console.wait_for(READY, 150)
        marker = "ATMX_HNN_MIMIC "
        prior = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        observation = next((line for line in prior if marker in line), None)
        if observation is None:
            observation = console.wait_for(r"ATMX_HNN_MIMIC[ _]", 25)
        if marker not in observation:
            raise AssertionError(observation)
        model = json.loads(observation.split(marker, 1)[1])
        console.command("save-all flush")
        saved = console.wait_for(SAVE, 90)
        console.stop()
        return {"ready": ready, "model": model, "save": saved, "exit": 0}
    finally:
        console.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-hnn-mimic-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh expanded-hnn-mimic instance")
    parent = ROOT / "testing" / args.instance
    evidence = ROOT / "benchmarks" / args.instance
    if any(path.resolve() != path or path.exists() for path in (parent, evidence)):
        raise ValueError("Expected fresh disposable test paths")
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    pins = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    sources = [RUNTIME / "mods" / name for name in MODS]
    baseline = RUNTIME / "mods" / HNN
    candidate_record = json.loads((ROOT / "reference/audits/hnn-6.6.0-upgrade.json").read_text(encoding="utf-8"))
    candidate = (ROOT / candidate_record["path"]).resolve(strict=True)
    if candidate.parent != ROOT / "downloads/candidates" or sha256(candidate) != candidate_record["sha256"]:
        raise ValueError("Candidate JAR differs from the reviewed publisher file")
    locked = {source.name: sha256(source) for source in sources}
    if locked != {name: pins[name] for name in MODS}:
        raise ValueError("The installed dependencies differ from the exact lock")
    packed = mimic_overlay(baseline)
    evidence.mkdir()
    result = {"status": "FAILED", "authenticated_players": 0, "candidate_sha256": sha256(candidate),
              "baseline_sha256": sha256(baseline), "locked_mods": locked, "runs": {},
              "generated_overlay_sha256": {name: hashlib.sha256(content).hexdigest() for name, content in packed.items()},
              "fixture_sha256": sha256(FIXTURE)}
    try:
        for phase in ("baseline", "candidate", "preserved"):
            instance = prepare(parent, phase, sources, baseline, candidate, packed)
            result["runs"][phase] = observe(instance, evidence, phase)
        stock, updated, preserved = (result["runs"][name]["model"] for name in ("baseline", "candidate", "preserved"))
        if not stock["loot"] or stock != preserved:
            raise ValueError("The preserved runtime selection differs from 6.5.1")
        if updated["loot"][:len(stock["loot"])] != stock["loot"] or len(updated["loot"]) <= len(stock["loot"]):
            raise ValueError("Unexpected composition of candidate selections")
        result["added_entries"] = updated["loot"][len(stock["loot"]):]
        result["status"] = "PASSED"
        print(f"PASSED: retained all original mimic selections while excluding {len(result['added_entries'])} appended entries.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()