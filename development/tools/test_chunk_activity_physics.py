"""Compare actual processing in the three native region levels and the Mekanism ticket."""
import argparse
import json
from pathlib import Path

from smoke_server import Console, READY, SAVE, poll_fixture
from test_native_chunk_activity import prepare_case

FIXTURE = Path(__file__).with_name("fixtures") / "chunk_activity_physics.js"
SECTIONS = (1536, 1664, 1792)


def marker(console, token, timeout):
    match = console.wait_for(rf"{token}|ATMX_PHYSICAL_FAIL|Error in 'ServerEvents.tick'", timeout)
    if token not in match:
        raise AssertionError(match)
    return match


def sample(console, token):
    return json.loads(marker(console, token, 90).split(token + " ", 1)[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    profile = parser.add_mutually_exclusive_group()
    profile.add_argument("--forced", action="store_true")
    profile.add_argument("--keep-awake", action="store_true")
    args = parser.parse_args()
    instance, evidence, result = prepare_case(args.instance, "expanded-chunk-physics-", FIXTURE)
    result["force_ticks"] = args.forced
    result["keep_dimension_awake"] = args.keep_awake
    sections = (*SECTIONS, 1920) if args.keep_awake else SECTIONS
    result["window_game_ticks"] = 40
    result["idle_before_late_window_game_ticks"] = 330
    log = evidence / "server.console.log"
    console = Console(instance, log)
    try:
        result["ready"] = console.wait_for(READY, 135)
        for x in sections:
            console.command(f"execute in minecraft:overworld run forceload add {x} 0")
        for index, x in enumerate(sections):
            poll_fixture(console, f"ATMX_PHYSICAL_PALETTE_{index}", f"if loaded {x} 200 0")
            console.command(f"execute in minecraft:overworld run setblock {x + 1} 200 0 minecraft:chest")
            console.command(f"execute in minecraft:overworld run setblock {x} 200 0 minecraft:hopper[facing=east]")
            console.command(f'execute in minecraft:overworld run summon minecraft:item {x + 7} 201 4 '
                            '{Item:{id:"minecraft:apple",count:1},NoGravity:1b,PickupDelay:32767s}')
        activation = "lapis_block" if args.forced else ("diamond_block" if args.keep_awake else "gold_block")
        console.command(f"execute in minecraft:overworld run setblock 1538 200 1 minecraft:{activation}")
        result["plain_bootstrap"] = marker(console, "ATMX_PHYSICAL_SETUP", 35)
        for x in sections:
            console.command(f"execute in minecraft:overworld run forceload remove {x} 0")
        if args.keep_awake:
            result["awake_early"] = sample(console, "ATMX_PHYSICAL_EARLY")
            result["awake_late"] = sample(console, "ATMX_PHYSICAL_LATE")
            result["awake_single"] = sample(console, "ATMX_PHYSICAL_FORCED_SINGLE")
            result["unrelated_while_awake"] = sample(console, "ATMX_PHYSICAL_UNRELATED")
            result["awake_release"] = marker(console, "ATMX_PHYSICAL_AWAKE_RELEASE", 25)
            result["unrelated_after_idle"] = sample(console, "ATMX_PHYSICAL_AFTER_IDLE")
        elif args.forced:
            result["forced_early"] = sample(console, "ATMX_PHYSICAL_EARLY")
            result["forced_late"] = sample(console, "ATMX_PHYSICAL_LATE")
            result["forced_single"] = sample(console, "ATMX_PHYSICAL_FORCED_SINGLE")
            result["forced_release"] = sample(console, "ATMX_PHYSICAL_FORCED_RELEASE")
            if result["forced_release"]["resident"]:
                raise AssertionError("The explicitly ticking lease remained resident beyond timeout")
        else:
            result["ordinary_early"] = sample(console, "ATMX_PHYSICAL_EARLY")
            result["ordinary_late"] = sample(console, "ATMX_PHYSICAL_LATE")
            marker(console, "ATMX_PHYSICAL_PLAIN_DONE", 15)
            x = SECTIONS[-1]
            console.command(f"execute in minecraft:overworld run forceload add {x} 0")
            poll_fixture(console, "ATMX_PHYSICAL_NATIVE_PALETTE", f"if loaded {x} 200 0")
            console.command(f"execute in minecraft:overworld run setblock {x + 10} 200 0 mekanism:dimensional_stabilizer")
            console.command(f"execute in minecraft:overworld run setblock {x + 2} 200 1 minecraft:emerald_block")
            result["native_bootstrap"] = marker(console, "ATMX_PHYSICAL_NATIVE_READY", 35)
            console.command(f"execute in minecraft:overworld run forceload remove {x} 0")
            result["native_late"] = sample(console, "ATMX_PHYSICAL_NATIVE_LATE")
        result["witness"] = marker(console, "ATMX_PHYSICAL_PASS", 25)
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
