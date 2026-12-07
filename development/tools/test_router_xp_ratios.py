"""Measure native XP vacuum fluid production and persisted tank contents."""
import argparse
import json
import re
import shutil
from pathlib import Path

from build_release import locked_jars, sha256
from build_xp_conservation import CLUMPS_MOD, HOPPER_ARTIFACT, HOPPER_MOD, ROUTER_ARTIFACT
from smoke_server import Console, READY, ROOT, SAVE, poll_fixture

RUNTIME = ROOT / "server/runtime"
PORT = 25589
FIXTURE = Path(__file__).with_name("fixtures") / "router_xp_ratios.js"
MODS = (
    "modular-routers-13.2.7+mc1.21.1.jar", "enderio-8.2.13-beta.jar",
    "industrialforegoing-1.21-3.6.39.jar", "titanium-1.21-4.0.52.jar",
    "sophisticatedcore-1.21.1-1.5.35.2473.jar",
    "kubejs-neoforge-2101.7.2-build.381.jar", "rhino-2101.2.8-build.91.jar",
)
EXPECTED = {
    "essence": {"mb": 280, "fluid": "industrialforegoing:essence"},
    "sophisticated": {"mb": 126, "fluid": "sophisticatedcore:xp_still"},
    "essenceMbPerPoint": 20, "sophisticatedMbPerPoint": 9,
}


def prepare(instance, lock, artifact):
    expected = locked_jars(lock)
    names = (*MODS, HOPPER_MOD[0], CLUMPS_MOD[0]) if artifact == HOPPER_ARTIFACT else MODS
    jars = {name: sha256(RUNTIME / "mods" / name) for name in names}
    if jars != {name: expected[name] for name in names}:
        raise ValueError("The XP router test requires the exact released JARs")
    for name in ("mods", "tmp", "config", "kubejs/server_scripts"):
        (instance / name).mkdir(parents=True)
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    for name in names:
        shutil.copy2(RUNTIME / "mods" / name, instance / "mods" / name)
    if artifact:
        shutil.copy2(artifact, instance / "mods" / artifact.name)
    shutil.copy2(FIXTURE, instance / "kubejs/server_scripts/atmx_xp_router_test_only.js")
    config = "config/modularrouters-common.toml"
    shutil.copy2(RUNTIME / config, instance / config)
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        f"server-ip=127.0.0.1\nserver-port={PORT}\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nview-distance=5\nsimulation-distance=4\n",
        encoding="ascii",
    )
    (instance / "user_jvm_args.txt").write_text(
        "-Xms512M\n-Xmx1800M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii",
    )
    return jars


def observe_router(console, restored, fixed):
    if not restored:
        console.command("execute in minecraft:overworld run forceload add 64 0 99 2")
        for x in (66, 98):
            poll_fixture(console, f"ATMX_XP_ROUTER_CHUNK_{x}", f"if loaded {x} 200 2")
            console.command(f"execute in minecraft:overworld run setblock {x} 200 2 modularrouters:modular_router")
            console.command(f"execute in minecraft:overworld run setblock {x + 1} 200 2 enderio:fluid_tank")
        console.command("execute in minecraft:overworld run setblock 65 200 2 minecraft:diamond_block")
    marker = "ATMX_ROUTER_XP "
    if restored:
        with console.log_path.open("r", encoding="utf-8", errors="replace") as stream:
            line = next((row for row in stream if marker in row or "ATMX_ROUTER_XP_FAIL " in row), None)
    else:
        line = None
    if line is None:
        line = console.wait_for("ATMX_ROUTER_XP(?: |_(?:FAIL))", 45)
    if marker not in line:
        raise ValueError(line.strip())
    observed = json.loads(line.split(marker, 1)[1])
    expected = EXPECTED if not fixed else {**EXPECTED,
        "sophisticated": {"mb": 280, "fluid": "sophisticatedcore:xp_still"}, "sophisticatedMbPerPoint": 20}
    if observed.pop("restored") != restored or any(observed[key] != value for key, value in expected.items()):
        raise ValueError(f"The native fluid witness differed from the expected input: {observed}")
    if abs(observed["sophisticatedNativeXp"] - (14 if fixed else 6.3)) > 0.0001:
        raise ValueError(f"Sophisticated Core interpreted a different XP amount: {observed}")
    if restored:
        console.command("execute in minecraft:overworld run forceload remove 64 0 99 2")
    else:
        console.command("execute in minecraft:overworld run setblock 65 200 2 minecraft:gold_block")
    return observed


def boot(instance, log, restored, fixed):
    console = Console(instance, log)
    try:
        ready = console.wait_for(READY, 180)
        observed = observe_router(console, restored, fixed)
        console.command("save-all flush")
        saved = console.wait_for(SAVE, 90)
        console.stop()
        return {"ready": ready, "saved": saved, "observed": observed, "restored": restored, "exit": 0}
    finally:
        console.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fixed", action="store_const", dest="artifact", const=ROUTER_ARTIFACT)
    mode.add_argument("--hopper-fix", action="store_const", dest="artifact", const=HOPPER_ARTIFACT)
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-router-xp-ratios-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh named XP router instance")
    instance = ROOT / "testing" / args.instance
    evidence = ROOT / "benchmarks" / args.instance
    if any(path.exists() or path.resolve() != path for path in (instance, evidence)):
        raise ValueError("Use fresh disposable paths")
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    evidence.mkdir()
    fixed = args.artifact is not None
    result = {"status": "FAILED", "base_release": lock["version"], "input_xp_per_router": 14,
              "auth_players": 0, "fixed": fixed, "runs": {}, "fixture_sha256": sha256(FIXTURE)}
    try:
        result["jars"] = prepare(instance, lock, args.artifact)
        if fixed:
            result["correction_sha256"] = sha256(args.artifact)
        for label, restored in (("first-boot", False), ("restart", True)):
            result["runs"][label] = boot(instance, evidence / f"{label}.console.log", restored, fixed)
        result["status"] = "PASSED"
        print("PASSED: the native XP outputs and receiving conversion matched the selected build across restart.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
