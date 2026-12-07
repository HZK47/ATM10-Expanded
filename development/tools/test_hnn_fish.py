"""Run isolated HNN registry, training-hook, machine and persistence fixtures."""
import argparse
import json
import re
import socket
import subprocess
from pathlib import Path

from smoke_server import Console, READY, ROOT, SAVE, poll_fixture, settings

EXPERIMENT = ROOT / "development" / "experiments" / "hnn-fish"
FIXTURE = Path(__file__).with_name("fixtures") / "hnn_fish.js"


def verify_run(instance, evidence, restart):
    name = "restart" if restart else "first-boot"
    log = evidence / f"{name}.console.log"
    server = Console(instance, log)
    try:
        ready = server.wait_for(READY, 520)
        with socket.create_connection(("127.0.0.1", int(settings(instance)["server-port"])), timeout=5):
            pass
        print(f"{name} ready on the private fixture port.", flush=True)
        server.command("execute in minecraft:overworld run forceload add 0 0")
        poll_fixture(server, "ATMX_HNN_FIXTURE_CHUNK_READY", "if loaded 2 200 1")
        if not restart:
            for z in (1, 2, 3):
                server.command(f"execute in minecraft:overworld run setblock 2 200 {z} hostilenetworks:sim_chamber")
                server.command(f"execute in minecraft:overworld run setblock 3 200 {z} hostilenetworks:loot_fabricator")
        marker = "ATMX_HNN_RESTART_PASS" if restart else "ATMX_HNN_MACHINE_PASS"
        check = server.wait_for(rf"{marker}|ATMX_HNN_FAIL:", 150)
        if marker not in check:
            raise AssertionError(check)
        if not restart:
            server.command("execute in minecraft:overworld run setblock 4 200 4 minecraft:emerald_block")
            poll_fixture(server, "ATMX_HNN_SAVED_MARKER_READY", "if block 4 200 4 minecraft:emerald_block")
        server.command("save-all flush")
        save = server.wait_for(SAVE, 120)
        server.stop()
        print(f"{name} passed and saved all dimensions.", flush=True)
        return {"console": log.relative_to(ROOT).as_posix(), "ready": ready, "check": check, "saved": save, "exit": 0}
    finally:
        server.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--port", required=True, type=int)
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-hnn-fish-[a-z0-9-]+", args.name):
        parser.error("Use a fresh expanded-hnn-fish-* instance name")
    instance = ROOT / "testing" / args.name
    evidence = ROOT / "benchmarks" / args.name
    evidence.mkdir(parents=True, exist_ok=False)
    result = {
        "scope": "Three HNN 6.5.1 ordinary fish models in an isolated server",
        "method": "Native registry and training hook, followed by seeded mature model machine inputs",
        "authenticated_players": 0,
        "runs": [],
    }
    try:
        import sys
        subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("stage_server.py")), args.name, "--port", str(args.port), "--mod", "lightmanscurrency"], check=True)
        for source in EXPERIMENT.joinpath("kubejs").rglob("*.json"):
            target = instance / source.relative_to(EXPERIMENT)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as stream:
                stream.write(source.read_bytes())
        with (instance / "kubejs/server_scripts/atmx_hnn_test_only.js").open("xb") as stream:
            stream.write(FIXTURE.read_bytes())
        result["runs"].append(verify_run(instance, evidence, restart=False))
        log_lines = (evidence / "first-boot.console.log").read_text(encoding="utf-8", errors="replace").splitlines()
        coverage = {}
        for line in log_lines:
            match = re.search(r"ATMX_HNN_COVERAGE (\S+) (\S+) (\S+)$", line)
            if match:
                entity, category, models = match.groups()
                coverage[entity] = {"category": category, "models": [] if models == "-" else models.split(",")}
        if not coverage or any(coverage[f"minecraft:{fish}"]["models"] != [f"atm10expanded:{fish}"] for fish in ("salmon", "tropical_fish", "pufferfish")):
            raise ValueError("Runtime entity-to-model coverage was missing or inconsistent")
        (evidence / "entity-coverage.json").write_text(json.dumps(dict(sorted(coverage.items())), indent=2) + "\n", encoding="utf-8", newline="\n")
        result["registry_entities"] = len(coverage)
        result["entities_with_a_model"] = sum(bool(record["models"]) for record in coverage.values())
        result["training_checks"] = [line.split("ATMX_HNN_TRAINING ", 1)[1] for line in log_lines if "ATMX_HNN_TRAINING " in line]
        result["cycles"] = [line.split("ATMX_HNN_CYCLE ", 1)[1] for line in log_lines if "ATMX_HNN_CYCLE " in line]
        if len(result["training_checks"]) != 3 or len(result["cycles"]) != 3:
            raise ValueError("Incomplete per-model evidence")
        result["runs"].append(verify_run(instance, evidence, restart=True))
        result["status"] = "PASSED"
    except Exception as exc:
        result["status"] = "FAILED"
        result["reason"] = str(exc)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
