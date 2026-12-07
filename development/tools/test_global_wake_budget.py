"""Verify shared same-tick wake budgets in genuinely separate native dimensions."""
import argparse
import json
from pathlib import Path

from smoke_server import Console, READY, SAVE, poll_fixture
from test_native_chunk_activity import prepare_case, seed_fixture_teams, sha256

FIXTURES = Path(__file__).with_name("fixtures")
PAID_OWNER = "12340000-0000-4000-8000-000000000103"
DIMENSIONS = ("minecraft:overworld", "minecraft:the_nether")


def witness(console, token):
    line = console.wait_for(rf"{token}|ATMX_GLOBAL_FAIL|Error in 'ServerEvents.tick'", 90)
    if token not in line:
        raise AssertionError(line)
    return line


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    parser.add_argument("--paid-entity", action="store_true")
    args = parser.parse_args()
    fixture = FIXTURES / ("global_paid_entity.js" if args.paid_entity else "global_wake_budget.js")
    instance, evidence, result = prepare_case(args.instance, "expanded-global-wake-", fixture)
    result["projected_entity_chunks_per_dimension"] = [9, 1] if args.paid_entity else [5, 5]
    if args.paid_entity:
        seed_fixture_teams(instance, [PAID_OWNER])
        storage = instance / "config/Mekanism/machine-storage.toml"
        text = storage.read_text(encoding="utf-8")
        token = "dimensionalStabilizer = 40000"
        if text.count(token + "\n") != 1:
            raise ValueError("Expected the locked native stabilizer test buffer")
        storage.write_text(text.replace(token + "\n", "dimensionalStabilizer = 400000\n"),
                           encoding="utf-8", newline="\n")
        result["native_config"][storage.name] = sha256(storage)
        result["isolated_capacity_override_joules"] = 400000
    result["global_entity_cap"] = 9
    log = evidence / "server.console.log"
    console = Console(instance, log)
    try:
        result["ready"] = console.wait_for(READY, 135)
        console.command("gamerule spawnChunkRadius 0")
        for index, dimension in enumerate(DIMENSIONS):
            console.command(f"execute in {dimension} run forceload add 1536 0")
            poll_fixture(console, f"ATMX_GLOBAL_POSITION_{index}", f"in {dimension} if loaded 1536 110 0")
            console.command(f"execute in {dimension} run setblock 1537 110 0 minecraft:chest")
            console.command(f"execute in {dimension} run setblock 1536 110 0 minecraft:hopper[facing=east]")
            if args.paid_entity and index == 1:
                console.command(f"execute in {dimension} run setblock 1546 110 0 mekanism:dimensional_stabilizer")
                console.command(f'execute in {dimension} run summon minecraft:item 1543 111 4 '
                                '{Item:{id:"minecraft:apple",count:1},NoGravity:1b,PickupDelay:32767s}')
            console.command(f"execute in {dimension} run setblock 1538 110 0 minecraft:gold_block")
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            if "ATMX_GLOBAL_FAIL" in line:
                raise AssertionError(line)
        result["bootstrap"] = witness(console, "ATMX_GLOBAL_READY")
        for dimension in DIMENSIONS:
            console.command(f"execute in {dimension} run forceload remove 1536 0")
        samples = (("unbilled", "entity_billed", "entity_solo", "awake_unbilled") if args.paid_entity
                   else ("contention", "handoff", "spare", "awake"))
        for sample in samples:
            label = "ATMX_GLOBAL_" + sample.upper()
            result[sample] = json.loads(witness(console, label).split(label + " ", 1)[1])
        result["witness"] = witness(console, "ATMX_GLOBAL_PASS")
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
