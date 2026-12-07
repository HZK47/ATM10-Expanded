"""Verify dormant-dimension admission with real holders, claims and hoppers."""
import argparse
import json
from pathlib import Path

from smoke_server import Console, READY, SAVE, poll_fixture
from test_native_chunk_activity import prepare_case, prepared_full_case, seed_fixture_teams

FIXTURES = Path(__file__).with_name("fixtures")
PAID_OWNER = "12340000-0000-4000-8000-000000000103"


def sample(console, token):
    line = witness(console, token)
    return json.loads(line.split(token + " ", 1)[1])


def witness(console, token):
    line = console.wait_for(rf"{token}|ATMX_GATE_FAIL|Error in 'ServerEvents.tick'", 90)
    if token not in line:
        raise AssertionError(line)
    return line


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    parser.add_argument("--paid", action="store_true")
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument("--prepare-full-pack", action="store_true")
    stage.add_argument("--prepared-full-pack", action="store_true")
    args = parser.parse_args()
    case = "paid_dimension_wake.js" if args.paid else "dimension_wake_gate.js"
    prefix = "expanded-dimension-wake-"
    fixture = FIXTURES / case
    if args.prepared_full_pack:
        instance, evidence, result = prepared_full_case(args.instance, prefix, fixture)
    else:
        instance, evidence, result = prepare_case(args.instance, prefix, fixture, full_pack=args.prepare_full_pack)
    if args.prepare_full_pack:
        print(f"Prepared {len(result['mods'])} exact {result['release_version']} JARs and the experimental fixture at {instance}")
        return
    result["paid"] = args.paid
    if args.paid:
        seed_fixture_teams(instance, [PAID_OWNER])
        result["synthetic_offline_ftb_owner"] = PAID_OWNER
    result["initial_dormancy_ticks"] = 350
    log = evidence / "server.console.log"
    console = Console(instance, log)
    try:
        result["ready"] = console.wait_for(READY, 135)
        console.command("gamerule spawnChunkRadius 0")
        for x in (1536, 1664):
            console.command(f"execute in minecraft:overworld run forceload add {x} 0")
            poll_fixture(console, f"ATMX_GATE_POSITION_{x}", f"if loaded {x} 200 0")
            console.command(f"execute in minecraft:overworld run setblock {x + 1} 200 0 minecraft:chest")
            console.command(f"execute in minecraft:overworld run setblock {x} 200 0 minecraft:hopper[facing=east]")
        if args.paid:
            console.command("execute in minecraft:overworld run setblock 1544 200 0 mekanism:dimensional_stabilizer")
        console.command("execute in minecraft:overworld run setblock 1538 200 1 minecraft:gold_block")
        result["bootstrap"] = witness(console, "ATMX_GATE_READY")
        for x in (1536, 1664):
            console.command(f"execute in minecraft:overworld run forceload remove {x} 0")
        stages = ("foreign", "not_ready", "unfunded", "billed", "no_grace") if args.paid else (
            "scan", "strict", "foreign", "projected", "admitted", "active", "no_grace")
        for name in stages:
            result[name] = sample(console, "ATMX_GATE_" + name.upper())
        result["witness"] = witness(console, "ATMX_GATE_PASS")
        console.command("save-all flush")
        result["save"] = console.wait_for(SAVE, 100)
        console.stop()
        result["status"] = "PASSED"
        print(result["witness"])
    except Exception as error:
        result.update(status="FAILED", reason=str(error))
        raise
    finally:
        console.close()
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
