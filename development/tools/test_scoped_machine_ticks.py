"""Exercise paid block entity processing without promoting a data ticket."""
import argparse
import json
from pathlib import Path

from smoke_server import Console, READY, SAVE, poll_fixture
from test_native_chunk_activity import prepare_case, prepared_full_case, seed_fixture_teams

FIXTURES = Path(__file__).with_name("fixtures")
OWNER = "12340000-0000-4000-8000-000000000103"


def wait(console, label):
    line = console.wait_for(rf"{label}|ATMX_(SCOPE|MIXED)_FAIL|Error in 'ServerEvents.tick'", 100)
    if label not in line:
        raise AssertionError(line)
    return line


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    parser.add_argument("--coordinator", action="store_true")
    stage = parser.add_mutually_exclusive_group()
    stage.add_argument("--prepare-full-pack", action="store_true")
    stage.add_argument("--prepared-full-pack", action="store_true")
    args = parser.parse_args()
    fixture = FIXTURES / ("mixed_machine_ticks.js" if args.coordinator else "scoped_machine_ticks.js")
    prefix = "ATMX_MIXED" if args.coordinator else "ATMX_SCOPE"
    case_prefix = "expanded-scoped-machinery-"
    if args.prepared_full_pack:
        instance, evidence, result = prepared_full_case(args.instance, case_prefix, fixture)
    else:
        instance, evidence, result = prepare_case(args.instance, case_prefix, fixture, full_pack=args.prepare_full_pack)
    if args.prepare_full_pack:
        print(f"Prepared {len(result['mods'])} locked {result['release_version']} JARs at {instance}")
        return
    seed_fixture_teams(instance, [OWNER])
    console = Console(instance, evidence / "server.console.log")
    try:
        result["ready"] = console.wait_for(READY, 520 if args.prepared_full_pack else 135)
        console.command("gamerule spawnChunkRadius 0")
        for x in (1536, 1664):
            console.command(f"forceload add {x} 0")
            poll_fixture(console, f"ATMX_SCOPE_POSITION_{x}", f"if loaded {x + 4} 200 4")
            console.command(f"setblock {x + 5} 200 4 minecraft:chest")
            console.command(f"setblock {x + 4} 200 4 minecraft:hopper[facing=east]")
        console.command("setblock 1538 200 4 minecraft:chest")
        console.command("setblock 1537 200 4 minecraft:hopper[facing=east]")
        console.command("setblock 1544 200 4 mekanism:dimensional_stabilizer")
        if args.coordinator:
            console.command("setblock 1539 200 6 mekanism:dimensional_stabilizer")
            console.command("setblock 1546 200 4 minecraft:furnace")
        console.command('summon minecraft:item 1548 202 7 {Item:{id:"minecraft:apple",count:1},'
                        'NoGravity:1b,PickupDelay:32767s}')
        console.command("setblock 1547 200 4 minecraft:gold_block")
        result["bootstrap"] = wait(console, f"{prefix}_READY")
        for x in (1536, 1664):
            console.command(f"forceload remove {x} 0")
        samples = (("data_only", "paid", "owned_offline") if args.coordinator
                   else ("unfunded", "dormant", "no_grace", "awake", "natural", "foreign"))
        for name in samples:
            token = f"{prefix}_{name.upper()}"
            result[name] = json.loads(wait(console, token).split(token + " ", 1)[1])
        result["witness"] = wait(console, f"{prefix}_PASS")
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
