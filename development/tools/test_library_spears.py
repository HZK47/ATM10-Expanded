"""Test exact Apothic library accounting and the reviewed Backported Spears mod."""
import argparse
import json
import re
import shutil
import socket
from pathlib import Path

from smoke_server import Console, READY, ROOT, SAVE, poll_fixture, settings

FIXTURE = Path(__file__).with_name("fixtures") / "library_spears.js"


def run(instance, evidence, restart):
    phase = "restart" if restart else "first-boot"
    log = evidence / f"{phase}.console.log"
    server = Console(instance, log)
    try:
        ready = server.wait_for(READY, 520)
        print(f"{phase} ready for the library and spear fixture.", flush=True)
        with socket.create_connection(("127.0.0.1", int(settings(instance)["server-port"])), timeout=5):
            pass
        server.command("execute in minecraft:overworld run forceload add 0 0")
        poll_fixture(server, "ATMX_LIBRARY_CHUNK_READY", "if loaded 1 200 1")
        if not restart:
            server.command("execute in minecraft:overworld run setblock 1 200 1 apothic_enchanting:library")
            server.command("execute in minecraft:overworld run setblock 1 200 2 apothic_enchanting:ender_library")
            server.command("execute in minecraft:overworld run setblock 1 200 3 minecraft:gold_block")
        marker = server.wait_for(r"ATMX_LIBRARY_SPEARS_(PASS|FAIL)|atmx_library_spears_test_only\.js.*Error in", 90)
        if f"PASS {phase}" not in marker:
            raise AssertionError(marker)
        if not restart:
            server.command("execute in minecraft:overworld run setblock 1 200 3 minecraft:emerald_block")
            poll_fixture(server, "ATMX_LIBRARY_PERSIST_MARKER", "if block 1 200 3 minecraft:emerald_block")
        server.command("save-all flush")
        saved = server.wait_for(SAVE, 120)
        server.stop()
        return {"scope": phase, "ready": ready, "witness": marker, "saved": saved, "exit": 0}
    finally:
        server.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--compat", action="store_true", help="Install the staged optional recipe and tag correction")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-library-spears-[a-z0-9-]+", args.name):
        parser.error("Use a prepared expanded-library-spears-* test instance")
    instance = ROOT / "testing" / args.name
    if (instance / "baseline-world" / "level.dat").exists():
        parser.error("This fixture requires a fresh isolated world")
    evidence = ROOT / "benchmarks" / args.name
    evidence.mkdir(exist_ok=False)
    if args.compat:
        relative = Path("config/openloader/packs/atmx_spear_compat")
        shutil.copytree(ROOT / "development/experiments/spear-compat" / relative, instance / relative)
    with (instance / "kubejs/server_scripts/atmx_library_spears_test_only.js").open("xb") as stream:
        stream.write(FIXTURE.read_bytes())
    result = {"scope": ["native library deposit and extraction", "spear registries and recipes"], "authenticated_players": 0, "runs": []}
    try:
        result["runs"].append(run(instance, evidence, restart=False))
        result["runs"].append(run(instance, evidence, restart=True))
        first = (evidence / "first-boot.console.log").read_text(encoding="utf-8", errors="replace").splitlines()
        result["library"] = [line.split("ATMX_LIBRARY_CYCLE ", 1)[1] for line in first if "ATMX_LIBRARY_CYCLE " in line]
        result["spears"] = [line.split("ATMX_SPEAR_ITEM ", 1)[1] for line in first if "ATMX_SPEAR_ITEM " in line]
        result["optional_copper"] = any("ATMX_SPEAR_OPTIONAL copper unavailable" in line for line in first)
        expected = 6 if result["optional_copper"] else 7
        if len(result["library"]) != 2 or len(result["spears"]) != expected:
            raise ValueError("Incomplete native feature evidence")
        if args.compat:
            absent = ("copper_spear", "copper_nugget_from_", "dragonloot:dragon_spear", "ender_dragon_loot:dragon_spear",
                      "enderitemod:enderite_spear", "oreganized:electrum_spear")
            result["compatibility_errors"] = [
                line for line in first if any(identifier in line for identifier in absent)
                and ("failed to parse" in line or "Unknown registry key" in line or "Couldn't load" in line)
            ]
            if result["compatibility_errors"]:
                raise AssertionError("The optional spear compatibility pack did not clear the original load errors")
        result["status"] = "PASSED"
        print(f"Both native libraries and {expected} registered spear tiers passed.", flush=True)
    except Exception as error:
        result.update(status="FAILED", reason=str(error))
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()