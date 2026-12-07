"""Measure native Mob Crusher production, backpressure and cross-mod withdrawal."""
import argparse
import json
import re
import shutil
import tomllib
from pathlib import Path

from build_release import locked_jars, sha256
from smoke_server import Console, READY, ROOT, SAVE, poll_fixture

RUNTIME = ROOT / "server/runtime"
FIXTURE = Path(__file__).with_name("fixtures") / "xp_crusher_production.js"
CONFIG = Path("config/industrialforegoing/machine-agriculture-husbandry.toml")
MODS = ("industrialforegoing-1.21-3.6.39.jar", "titanium-1.21-4.0.52.jar",
        "enderio-8.2.13-beta.jar", "kubejs-neoforge-2101.7.2-build.381.jar",
        "rhino-2101.2.8-build.91.jar")
MARKER = "ATMX_XP_CRUSHER "


def prepare(instance, lock):
    expected = locked_jars(lock)
    found = {name: sha256(RUNTIME / "mods" / name) for name in MODS}
    if found != {name: expected[name] for name in MODS}:
        raise ValueError("Mob Crusher test dependencies differ from the active lock")
    for name in ("mods", "kubejs/server_scripts", "tmp"):
        (instance / name).mkdir(parents=True)
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    for name in MODS:
        shutil.copy2(RUNTIME / "mods" / name, instance / "mods" / name)
    (instance / CONFIG.parent).mkdir(parents=True)
    shutil.copy2(RUNTIME / CONFIG, instance / CONFIG)
    shutil.copy2(FIXTURE, instance / "kubejs/server_scripts/atmx_xp_crusher_test_only.js")
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        "server-ip=127.0.0.1\nserver-port=25587\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nview-distance=5\nsimulation-distance=4\n",
        encoding="ascii",
    )
    (instance / "user_jvm_args.txt").write_text(
        "-Xms512M\n-Xmx1600M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii")
    config = tomllib.loads((instance / CONFIG).read_text(encoding="utf-8"))
    crusher = config["MachineAgricultureHusbandryConfig"]["MobCrusherConfig"]
    return found, crusher


def boot(instance, log, restored):
    console = Console(instance, log)
    try:
        ready = console.wait_for(READY, 165)
        if not restored:
            console.command("execute in minecraft:overworld run forceload add 64 50 99 50")
            for x in (66, 82, 98):
                poll_fixture(console, f"ATMX_XP_CRUSHER_CHUNK_{x}", f"if loaded {x} 200 50")
                console.command(f"setblock {x} 200 50 industrialforegoing:mob_crusher")
            console.command("setblock 67 200 50 enderio:xp_obelisk")
            console.command("setblock 65 200 50 minecraft:diamond_block")
        with log.open("r", encoding="utf-8", errors="replace") as stream:
            line = next((row for row in stream if MARKER in row or "ATMX_XP_CRUSHER_FAIL" in row), None)
        if line is None:
            line = console.wait_for(r"ATMX_XP_CRUSHER(?: |_(?:FAIL))|Error in 'ServerEvents.tick'", 60)
        if MARKER not in line:
            raise ValueError(line.strip())
        measurements = json.loads(line.split(MARKER, 1)[1])
        if measurements.pop("restored") != restored:
            raise ValueError("The production fixture ran in the wrong boot")
        if restored:
            console.command("execute in minecraft:overworld run forceload remove 64 50 99 50")
        else:
            console.command("setblock 65 200 50 minecraft:gold_block")
        console.command("save-all flush")
        saved = console.wait_for(SAVE, 90)
        console.stop()
        return {"ready": ready, "saved": saved, "measurements": measurements, "exit": 0}
    finally:
        console.close()


def check(first, restarted, crusher):
    powered = first["powered"]
    if powered["mobAlive"] or powered["fluid"] != "industrialforegoing:essence" or powered["tankMb"] != 100:
        raise ValueError(f"One 5-XP spider did not produce the expected 100 mB: {powered}")
    if powered["fe"] != 1000 - crusher["powerPerOperation"] or powered["remainingMb"] != 0:
        raise ValueError(f"Energy accounting or the exhaust transfer differed: {powered}")
    if first["transferredMb"] != 100 or first["obeliskMb"] != 100 or restarted["obeliskMb"] != 100:
        raise ValueError(f"The Obelisk did not receive and retain 100 mB: {first}, {restarted}")
    if restarted["withdrawnPoints"] != 5 or restarted["obeliskRemainingMb"] != 0:
        raise ValueError(f"Obelisk withdrawal did not conserve five points: {restarted}")
    unpowered = first["unpowered"]
    if not unpowered["mobAlive"] or unpowered["fe"] != 0 or unpowered["tankMb"] != 0:
        raise ValueError(f"The unpowered control changed: {unpowered}")
    full = first["full"]
    if full["tankMb"] != full["tankCapacity"] or restarted["full"]["tankMb"] != full["tankMb"]:
        raise ValueError(f"The full tank did not persist at capacity: {full}, {restarted}")
    return {"waiting_for_space": full["mobAlive"], "energy_used_fe": 1000 - full["fe"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-xp-crusher-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh named XP production instance")
    instance, evidence = ROOT / "testing" / args.instance, ROOT / "benchmarks" / args.instance
    if any(path.exists() or path.resolve() != path for path in (instance, evidence)):
        raise ValueError("Use fresh paths in the project workspace")
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    evidence.mkdir()
    result = {"status": "FAILED", "base_release": lock["version"], "authenticated_players": 0,
              "input": "One real spider entity per machine. Fixture supplies the initial energy.",
              "fixture_sha256": sha256(FIXTURE), "runs": {}}
    try:
        result["jars"], result["crusher_config"] = prepare(instance, lock)
        result["config_sha256"] = sha256(instance / CONFIG)
        for name, restored in (("first-boot", False), ("restart", True)):
            result["runs"][name] = boot(instance, evidence / f"{name}.console.log", restored)
        result["full_tank_behavior"] = check(*(run["measurements"] for run in result["runs"].values()),
                                             result["crusher_config"])
        result["status"] = "PASSED"
        print("PASSED: native Crusher energy and XP production, storage, restart and withdrawal.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
