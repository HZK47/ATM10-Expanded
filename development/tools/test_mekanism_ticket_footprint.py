"""Measure the native Mekanism ticket footprint in a fresh isolated ATM10 server."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from smoke_server import Console, READY, ROOT, SAVE, poll_fixture, settings

FIXTURE = Path(__file__).with_name("fixtures") / "mekanism_ticket_footprint.js"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    parser.add_argument("--layout", choices=("adjacent", "square"), default="adjacent")
    parser.add_argument("--expect-capacity-limit", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-ticket-footprint-[a-z0-9-]+", args.instance):
        parser.error("Use a new disposable ticket footprint instance")
    instance = ROOT / "testing" / args.instance
    if not instance.is_dir() or (instance / "baseline-world" / "level.dat").exists():
        parser.error("Prepare a fresh instance with stage_server.py")
    config = settings(instance)
    if any(config.get(key) != value for key, value in {
        "server-ip": "127.0.0.1", "online-mode": "true", "white-list": "true", "enforce-whitelist": "true",
    }.items()) or config.get("server-port") == "25565":
        parser.error("The ticket witness requires a private authenticated disposable instance")
    evidence = ROOT / "benchmarks" / args.instance
    evidence.mkdir()
    with (instance / "kubejs/server_scripts/atmx_ticket_footprint_test_only.js").open("xb") as target:
        target.write(FIXTURE.read_bytes())
    log = evidence / "server.console.log"
    server = Console(instance, log)
    result = {
        "window_chunks": 81, "authenticated_players": 0, "layout": args.layout,
        "fixture_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
    }
    if (instance / "scope.json").is_file():
        result["scope"] = json.loads((instance / "scope.json").read_text(encoding="utf-8"))
    try:
        result["ready"] = server.wait_for(READY, 520)
        server.command("execute in minecraft:overworld run forceload add 1024 0")
        poll_fixture(server, "ATMX_TICKET_CHUNK_READY", "if loaded 1024 200 0")
        server.command("execute in minecraft:overworld run setblock 1024 200 0 mekanism:dimensional_stabilizer")
        if args.layout == "square":
            server.command("execute in minecraft:overworld run setblock 1026 200 0 minecraft:emerald_block")
        server.command("execute in minecraft:overworld run setblock 1025 200 0 minecraft:gold_block")
        ready = server.wait_for(r"ATMX_TICKET_(BOOTSTRAP_READY|CAPACITY|FAIL)|Error in 'ServerEvents.tick'", 40)
        expected = 25 if args.layout == "square" else 2
        if args.expect_capacity_limit:
            if "ATMX_TICKET_CAPACITY " not in ready:
                raise AssertionError(ready)
            capacity = json.loads(ready.split("ATMX_TICKET_CAPACITY ", 1)[1])
            if capacity["selected"] != expected or capacity["capacity"] >= capacity["requiredPerTick"]:
                raise AssertionError(capacity)
            result["capacity_limit"] = capacity
            server.command("execute in minecraft:overworld run forceload remove 1024 0")
            marker = ready
        else:
            if "ATMX_TICKET_BOOTSTRAP_READY" not in ready:
                raise AssertionError(ready)
            server.command("execute in minecraft:overworld run forceload remove 1024 0")
            marker = server.wait_for(r"ATMX_TICKET_(PASS|FAIL)|Error in 'ServerEvents.tick'", 65)
            if "ATMX_TICKET_PASS" not in marker:
                raise AssertionError(marker)
        result["witness"] = marker
        server.command("save-all flush")
        result["save"] = server.wait_for(SAVE, 120)
        server.stop()
        if not args.expect_capacity_limit:
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            for phase in ("POWERED", "DEPLETED", "RELEASED"):
                label = f"ATMX_TICKET_{phase} "
                result[phase.lower()] = json.loads(next(line.split(label, 1)[1] for line in lines if label in line))
            if result["powered"]["selected"] != expected:
                raise ValueError("The fixture did not select the requested layout")
        result["status"] = "PASSED"
        print(marker, flush=True)
    except Exception as error:
        result.update(status="FAILED", reason=str(error))
        raise
    finally:
        server.close()
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()