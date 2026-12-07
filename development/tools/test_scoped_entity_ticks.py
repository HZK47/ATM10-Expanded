"""Witness scoped entity ticks through Minecraft's ordinary server callback."""
import argparse
import json
from pathlib import Path

from smoke_server import Console, READY, SAVE, poll_fixture
from test_native_chunk_activity import prepare_case, prepared_full_case, seed_fixture_teams, sha256

FIXTURES = Path(__file__).with_name("fixtures")
OWNER = "12340000-0000-4000-8000-000000000103"


def wait(console, token):
    line = console.wait_for(rf"{token}|ATMX_ENTITY_(SCOPE|MIXED)_FAIL|Error in 'ServerEvents.tick'", 100)
    if token not in line:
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
    fixture = FIXTURES / ("mixed_entity_ticks.js" if args.coordinator else "scoped_entity_ticks.js")
    prefix = "ATMX_ENTITY_MIXED" if args.coordinator else "ATMX_ENTITY_SCOPE"
    if args.prepared_full_pack:
        instance, evidence, result = prepared_full_case(args.instance, "expanded-scoped-entity-", fixture)
    else:
        instance, evidence, result = prepare_case(args.instance, "expanded-scoped-entity-", fixture,
                                                  full_pack=args.prepare_full_pack)
    storage = instance / "config/Mekanism/machine-storage.toml"
    capacity = 1250000
    if args.prepared_full_pack:
        if result.get("isolated_buffer_joules_per_stabilizer") != capacity or result["native_config"][storage.name] != sha256(storage):
            raise ValueError("The prepared isolated buffer does not match its preflight")
    else:
        source = storage.read_text(encoding="utf-8")
        token = "dimensionalStabilizer = 40000\n"
        if source.count(token) != 1:
            raise ValueError("Expected the locked native stabilizer buffer")
        storage.write_text(source.replace(token, f"dimensionalStabilizer = {capacity}\n"),
                           encoding="utf-8", newline="\n")
        result["native_config"][storage.name] = sha256(storage)
        result["isolated_buffer_joules_per_stabilizer"] = capacity
    if args.prepare_full_pack:
        (instance / "test-preflight.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(f"Prepared {len(result['mods'])} locked {result['release_version']} JARs at {instance}")
        return
    seed_fixture_teams(instance, [OWNER])
    console = Console(instance, evidence / "server.console.log")
    try:
        result["ready"] = console.wait_for(READY, 520 if args.prepared_full_pack else 135)
        console.command("gamerule spawnChunkRadius 0")
        for x in (1536, 1664):
            console.command(f"forceload add {x} 0")
            poll_fixture(console, f"ATMX_ENTITY_SCOPE_POSITION_{x}", f"if loaded {x + 4} 200 4")
        console.command("fill 1538 199 2 1549 199 13 minecraft:stone")
        console.command("setblock 1541 200 4 minecraft:chest")
        console.command("setblock 1540 200 4 minecraft:hopper[facing=east]")
        console.command("setblock 1544 200 4 mekanism:dimensional_stabilizer")
        if args.coordinator:
            console.command("setblock 1545 200 6 mekanism:dimensional_stabilizer")
            for x in (1545, 1549):
                console.command(f"fill {x} 200 9 {x} 200 13 minecraft:oak_fence")
            for z in (9, 13):
                console.command(f"fill 1545 200 {z} 1549 200 {z} minecraft:oak_fence")
            console.command("summon minecraft:cow 1547.5 200 10.5 {PersistenceRequired:1b}")
            console.command("summon minecraft:cow 1547.5 200 11.5 {PersistenceRequired:1b}")
        for x, z in ((1544.5, 8.5), (1537.5, 5.5), (1668.5, 8.5)):
            console.command(f'summon minecraft:item {x} 202 {z} '
                            '{Item:{id:"minecraft:apple",count:1},NoGravity:1b,PickupDelay:32767s}')
        console.command("summon minecraft:cow 1546.5 200 10.5 {Age:-24000,NoAI:1b}")
        console.command("summon minecraft:sheep 1540.5 200 10.5 {Age:-24000,NoAI:1b}")
        console.command("setblock 1547 200 4 minecraft:gold_block")
        result["bootstrap"] = wait(console, f"{prefix}_READY")
        for x in (1536, 1664):
            console.command(f"forceload remove {x} 0")
        samples = (("data_only", "paid", "offline") if args.coordinator
                   else ("unfunded", "dormant", "no_grace", "awake", "natural", "foreign"))
        for name in samples:
            marker = f"{prefix}_{name.upper()}"
            result[name] = json.loads(wait(console, marker).split(marker + " ", 1)[1])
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
