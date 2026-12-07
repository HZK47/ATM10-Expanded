"""Exercise the isolated progressive-anvil mod using a native server anvil menu."""
import hashlib
import json
import re
import shutil
import socket
from pathlib import Path

from smoke_server import Console, READY, ROOT, SAVE, poll_fixture, settings, settings

MODULE = ROOT / "testing/mod-builds/progressive-anvils/atm10-progressive-anvils-0.1.0.jar"
FIXTURE = Path(__file__).with_name("fixtures") / "progressive_anvils.js"
BLOCKS = [
    "minecraft:anvil", "atm10anvils:allthemodium_anvil", "atm10anvils:vibranium_anvil",
    "atm10anvils:unobtainium_anvil", "atm10anvils:stellar_anvil", "atm10anvils:transcendent_anvil",
]


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--discovery", action="store_true", help="Include the isolated Plague Bringer discovery witness")
    parser.add_argument("--installed", action="store_true", help="Use an already installed, disposable release instance")
    args = parser.parse_args()
    pattern = r"release-server-\d+\.\d+\.\d+-preview\.\d+" if args.installed else r"expanded-progressive-anvils-[a-z0-9-]+"
    if not re.fullmatch(pattern, args.name):
        parser.error("Use the corresponding disposable instance prefix")
    instance = ROOT / "testing" / args.name
    if instance.resolve(strict=True) != instance:
        parser.error("The isolated instance must be a direct project testing directory")
    if not args.installed and (instance / "baseline-world" / "level.dat").exists():
        parser.error("Use a fresh prepared development world")
    config = settings(instance)
    if any(config.get(key) != value for key, value in {
        "server-ip": "127.0.0.1", "online-mode": "true", "white-list": "true", "enforce-whitelist": "true",
    }.items()) or config["server-port"] == "25565":
        parser.error("The witness requires a private authenticated disposable instance")
    installed = instance / "mods" / MODULE.name
    if args.installed:
        lock = json.loads((instance / "release-lock.json").read_text(encoding="utf-8"))
        addon = next(item for item in lock["additions"] if item["mod_id"] == "atm10anvils")
        if addon["filename"] != MODULE.name or hashlib.sha256(installed.read_bytes()).hexdigest() != addon["sha256"]:
            raise ValueError("The installed progressive anvil JAR does not match the exact package lock")
    else:
        with installed.open("xb") as out, MODULE.open("rb") as module:
            shutil.copyfileobj(module, out)
    evidence = ROOT / "benchmarks" / (args.name + ("-anvil-verification" if args.installed else ""))
    evidence.mkdir()
    with (instance / "kubejs/server_scripts/atmx_progressive_anvils_test_only.js").open("xb") as out:
        out.write(FIXTURE.read_bytes())
    if args.discovery:
        experiment = ROOT / "development/experiments/enchantment-discovery"
        for source in sorted(experiment.joinpath("kubejs/data").rglob("*.json")):
            relative = source.relative_to(experiment)
            destination = instance / relative
            if args.installed:
                if hashlib.sha256(destination.read_bytes()).hexdigest() != lock["overlay_sha256"][relative.as_posix()]:
                    raise ValueError(f"An installed discovery guard differs: {relative}")
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as out:
                    out.write(source.read_bytes())
        with (instance / "kubejs/server_scripts/atmx_discovery_test_only.js").open("xb") as out:
            out.write(FIXTURE.with_name("enchantment_discovery.js").read_bytes())
    result = {"module_sha256": hashlib.sha256(installed.read_bytes()).hexdigest(), "authenticated_players": 0,
              "installed_release": args.installed}
    log = evidence / "server.console.log"
    server = Console(instance, log)
    try:
        result["ready"] = server.wait_for(READY, 520)
        with socket.create_connection(("127.0.0.1", int(settings(instance)["server-port"])), timeout=5):
            pass
        server.command("execute in minecraft:overworld run forceload add 0 0")
        poll_fixture(server, "ATMX_ANVIL_CHUNK_READY", "if loaded 0 200 1")
        server.command("execute in minecraft:overworld run fill 0 199 1 7 199 1 minecraft:stone")
        for x, block in enumerate(BLOCKS):
            server.command(f"execute in minecraft:overworld run setblock {x} 200 1 {block}")
        if args.discovery:
            server.command("execute in minecraft:overworld run setblock 7 200 1 minecraft:emerald_block")
            try:
                witness = server.wait_for(r"ATMX_DISCOVERY_(PASS|FAIL)|Error in 'ServerEvents.tick'", 30)
                result["discovery"] = witness
                result["discovery_status"] = "PASSED" if "ATMX_DISCOVERY_PASS" in witness else "FAILED"
            except TimeoutError as error:
                result["discovery"] = str(error)
                result["discovery_status"] = "FAILED"
        server.command("execute in minecraft:overworld run setblock 7 200 1 minecraft:gold_block")
        result["witness"] = server.wait_for(r"ATMX_ANVIL_(PASS|FAIL)|atmx_progressive_anvils_test_only\.js.*Error in", 90)
        result["anvil_status"] = "PASSED" if "ATMX_ANVIL_PASS" in result["witness"] else "FAILED"
        server.command("save-all flush")
        result["save"] = server.wait_for(SAVE, 120)
        server.stop()
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        result["boundaries"] = [line.split("ATMX_ANVIL_BOUNDARY ", 1)[1] for line in lines if "ATMX_ANVIL_BOUNDARY " in line]
        result["actual_payment"] = next(
            (line.split("ATMX_ANVIL_PAID ", 1)[1] for line in lines if "ATMX_ANVIL_PAID " in line),
            None,
        )
        if result["anvil_status"] != "PASSED":
            raise AssertionError(result["witness"])
        if len(result["boundaries"]) != 6 or result["actual_payment"] is None:
            raise ValueError("Expected all six anvil boundaries and the actual payment")
        if result.get("discovery_status") == "FAILED":
            raise AssertionError(result["discovery"])
        result["status"] = "PASSED"
        print(result["witness"], flush=True)
    except Exception as error:
        result.update(status="FAILED", reason=str(error))
        raise
    finally:
        server.close()
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()