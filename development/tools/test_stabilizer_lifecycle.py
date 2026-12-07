"""Exercise the existing stabilizer's persisted controls across two private server boots."""
import argparse
import json
from pathlib import Path

from smoke_server import Console, READY, SAVE, poll_fixture
from test_native_chunk_activity import prepare_case, seed_fixture_teams

FIXTURE = Path(__file__).with_name("fixtures") / "stabilizer_mode_lifecycle.js"
TEAM_IDS = ("12340000-0000-4000-8000-000000000101", "12340000-0000-4000-8000-000000000102")


def record(console, marker, timeout):
    line = console.wait_for(rf"{marker}|ATMX_MODE_FAIL|Error in 'ServerEvents.tick'", timeout)
    if marker not in line:
        raise AssertionError(line)
    return line


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--machinery", action="store_true")
    profile.add_argument("--entities", action="store_true")
    args = parser.parse_args()
    mode = "entities" if args.entities else "machinery" if args.machinery else "data"
    instance, evidence, result = prepare_case(args.instance, "expanded-stabilizer-lifecycle-", FIXTURE)
    # Local FTB fixture data without a player login or external account.
    seed_fixture_teams(instance, TEAM_IDS)
    result["fixture_owner_records"] = list(TEAM_IDS)
    result["tested_powered_mode"] = mode
    result["runs"] = []
    try:
        for restarted in (False, True):
            name = "restart" if restarted else "first-boot"
            run = {"name": name}
            result["runs"].append(run)
            log = evidence / f"{name}.console.log"
            console = Console(instance, log)
            try:
                run["ready"] = console.wait_for(READY, 135)
                run["no_stale_tickets"] = record(console, "ATMX_MODE_COLD", 15)
                console.command(f"atmxchunk {mode}")
                run["console_denied"] = record(console, "Only a connected player can control a stabilizer", 12)
                console.command("execute in minecraft:overworld run forceload add 1024 0")
                poll_fixture(console, "ATMX_MODE_ANCHOR_READY", "if loaded 1024 200 0")
                if not restarted:
                    for x in (1024, 1026, 1028):
                        console.command(f"execute in minecraft:overworld run setblock {x} 200 0 mekanism:dimensional_stabilizer")
                    selector = {"machinery": "iron_block", "entities": "lapis_block"}.get(mode)
                    if selector is not None:
                        console.command(f"execute in minecraft:overworld run setblock 1030 200 0 minecraft:{selector}")
                    console.command("execute in minecraft:overworld run setblock 1025 200 0 minecraft:gold_block")
                    run["offline_controller"] = record(console, "ATMX_MODE_SAVED", 25)
                    console.command("execute in minecraft:overworld run setblock 1025 200 0 minecraft:air")
                else:
                    console.command("execute in minecraft:overworld run setblock 1025 200 0 minecraft:emerald_block")
                    run["offline_controller"] = record(console, "ATMX_MODE_RELOADED", 25)
                    console.command("execute in minecraft:overworld run setblock 1026 200 0 minecraft:air")
                    console.command("execute in minecraft:overworld run setblock 1026 200 0 mekanism:dimensional_stabilizer")
                    console.command("execute in minecraft:overworld run setblock 1025 200 0 minecraft:diamond_block")
                    run["replacement_and_transfer"] = record(console, "ATMX_MODE_PASS", 25)
                console.command("execute in minecraft:overworld run forceload remove 1024 0")
                if not restarted:
                    run["released"] = record(console, "ATMX_MODE_UNLOADED", 25)
                console.command("save-all flush")
                run["save"] = console.wait_for(SAVE, 100)
                console.stop()
                run["status"] = "PASSED"
            finally:
                console.close()
        result["status"] = "PASSED"
        print(result["runs"][1]["replacement_and_transfer"])
    except Exception as error:
        result.update(status="FAILED", reason=str(error))
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
