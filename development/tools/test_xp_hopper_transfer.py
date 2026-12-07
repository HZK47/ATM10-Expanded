"""Verify fluid collection, output acceptance, and persistence with native blocks."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from build_release import locked_jars, sha256
from build_xp_conservation import CLUMPS_MOD, HOPPER_ARTIFACT, ROUTER_MODS
from smoke_server import Console, READY, ROOT, SAVE, poll_fixture

RUNTIME = ROOT / "server/runtime"
FIXTURE = Path(__file__).with_name("fixtures") / "xp_hopper_transfer.js"
PORT = 25589
JARS = (
    CLUMPS_MOD[0], "mob_grinding_utils-1.1.10+mc1.21.1.jar", "enderio-8.2.13-beta.jar",
    "industrialforegoing-1.21-3.6.39.jar", "titanium-1.21-4.0.52.jar",
    "kubejs-neoforge-2101.7.2-build.381.jar", "rhino-2101.2.8-build.91.jar",
)
MARKER = "ATMX_HOPPER_XP "


def fixture_source(z):
    return f"const hopperXpZ = {z}\n".encode() + FIXTURE.read_bytes()


def prepare(instance, lock, correction):
    expected = locked_jars(lock)
    jars = (*JARS, *(name for name, _ in ROUTER_MODS.values())) if correction else JARS
    actual = {name: sha256(RUNTIME / "mods" / name) for name in jars}
    if actual != {name: expected[name] for name in jars}:
        raise ValueError("The XP hopper fixture requires the exact released JARs")
    for name in ("mods", "tmp", "kubejs/server_scripts"):
        (instance / name).mkdir(parents=True)
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    for name in jars:
        shutil.copy2(RUNTIME / "mods" / name, instance / "mods" / name)
    if correction:
        shutil.copy2(correction, instance / "mods" / correction.name)
    (instance / "kubejs/server_scripts/atmx_hopper_xp_test_only.js").write_bytes(fixture_source(2))
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        f"server-ip=127.0.0.1\nserver-port={PORT}\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nview-distance=5\nsimulation-distance=4\n",
        encoding="ascii",
    )
    (instance / "user_jvm_args.txt").write_text(
        "-Xms512M\n-Xmx1600M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii",
    )
    return actual


def observe(console, restore, z=2):
    if not restore:
        console.command(f"execute in minecraft:overworld run forceload add 64 {z} 163 {z}")
        for x in (66, 82, 98, 114, 130, 146, 162):
            poll_fixture(console, f"ATMX_HOPPER_XP_CHUNK_{x}", f"if loaded {x} 200 {z}")
            console.command(f"setblock {x} 200 {z} mob_grinding_utils:absorption_hopper")
        for x, receiver in (
            (67, "enderio:fluid_tank"), (83, "industrialforegoing:biofuel_generator"),
            (115, "enderio:fluid_tank"), (131, "enderio:xp_obelisk"), (147, "enderio:fluid_tank"),
        ):
            console.command(f"setblock {x} 200 {z} {receiver}")
        console.command(f"setblock 65 200 {z} minecraft:diamond_block")
    with console.log_path.open("r", encoding="utf-8", errors="replace") as stream:
        line = next((row for row in stream if MARKER in row or "ATMX_HOPPER_XP_FAIL " in row), None)
    if line is None:
        line = console.wait_for("ATMX_HOPPER_XP(?: |_(?:FAIL))", 55)
    if MARKER not in line:
        raise ValueError(line.strip())
    observed = json.loads(line.split(MARKER, 1)[1])
    if observed.pop("restored") != restore:
        raise ValueError("The fixture ran in the wrong boot")
    if restore:
        console.command("data get entity 526f6f74-0000-4000-8000-00000000000b Count")
        count = console.wait_for(r"has the following entity data: [123]$", 20)
        observed["partialMerged"]["remainingOrbCount"] = int(count.rsplit(" ", 1)[1])
        console.command("data get entity 526f6f74-0000-4000-8000-00000000000b clumpedMap")
        group = console.wait_for(r"has the following entity data: \{[^}]+\}$", 20)
        observed["partialMerged"]["remainingOrbMap"] = {key: int(value) for key, value in
            re.findall(r'"?(\d+)"?:\s*(\d+)', group.split("{", 1)[1])}
        console.command(f"execute in minecraft:overworld run forceload remove 64 {z} 163 {z}")
    else:
        console.command(f"setblock 65 200 {z} minecraft:gold_block")
    return observed


def boot(instance, log, restore):
    console = Console(instance, log)
    try:
        ready = console.wait_for(READY, 160)
        measured = observe(console, restore)
        console.command("save-all flush")
        saved = console.wait_for(SAVE, 90)
        console.stop()
        return {"ready": ready, "saved": saved, "measurements": measured, "exit": 0}
    finally:
        console.close()


def check(measured, restored, corrected):
    unchanged = {case: {key: value for key, value in record.items() if key != "orbPresent"}
                 for case, record in measured.items()}
    if unchanged != {key: value for key, value in restored.items() if key != "withdrawal"}:
        raise ValueError("Native hopper or destination state changed across restart")
    storage = measured["storage"]
    if storage["hopperMb"] != 0 or storage["receiverMb"] != 280 or storage["orbPresent"] or (
        storage["receiverFluid"] != "mob_grinding_utils:fluid_xp"
    ):
        raise ValueError(f"The ordinary cross-mod storage route did not conserve 14 points: {storage}")
    obelisk = measured["obelisk"]
    if obelisk["hopperMb"] != 0 or obelisk["receiverMb"] != 280 or obelisk["orbPresent"] or (
        obelisk["receiverFluid"] != "mob_grinding_utils:fluid_xp" or restored["withdrawal"] != {"points": 14, "remainingMb": 0}
    ):
        raise ValueError(f"The Obelisk withdrawal route did not conserve 14 points: {obelisk}, {restored}")
    full = measured["fullReceiver"]
    if full["hopperMb"] != 280 or full["receiverMb"] != full["receiverCapacity"] or full["orbPresent"]:
        raise ValueError(f"A full receiver did not retain the collected amount upstream: {full}")
    unsupported = measured["filteredReceiver"]
    if unsupported["hopperMb"] != (280 if corrected else 0) or unsupported["receiverMb"] or unsupported["orbPresent"]:
        raise ValueError(f"The filtered receiver witness differed from the expected state: {unsupported}")
    exact = measured["exactCapacity"]
    if exact["hopperMb"] != exact["hopperCapacity"] - (0 if corrected else 280) or exact["orbPresent"] == corrected:
        raise ValueError(f"The exact-fit capture differed from the expected state: {exact}")
    merged = measured["merged"]
    if merged["hopperMb"] or merged["receiverMb"] != 280 or merged["orbPresent"]:
        raise ValueError(f"The merged orb case differed from observed native behavior: {merged}")
    partial = measured["partialMerged"]
    expected_map = {"7": 1} if corrected else {"3": 1, "4": 1, "7": 1}
    if partial["hopperMb"] != partial["hopperCapacity"] - (0 if corrected else 140) or (
        not partial["orbPresent"] or partial["remainingOrbCount"] != sum(expected_map.values())
        or partial["remainingOrbMap"] != expected_map
    ):
        raise ValueError(f"The merged orb with limited room did not preserve the correct remainder: {partial}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    parser.add_argument("--correction", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-xp-hopper-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh named XP hopper instance")
    instance, evidence = ROOT / "testing" / args.instance, ROOT / "benchmarks" / args.instance
    if any(path.exists() or path.resolve() != path for path in (instance, evidence)):
        raise ValueError("Use fresh disposable paths")
    correction = args.correction.resolve(strict=True) if args.correction else None
    if correction and correction != HOPPER_ARTIFACT:
        raise ValueError("Expected a project-owned XP conservation artifact")
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    evidence.mkdir()
    result = {"status": "FAILED", "base_release": lock["version"], "input_xp_per_hopper": 14,
              "authenticated_players": 0, "synthetic_orbs": True, "runs": {}, "fixture_sha256": hashlib.sha256(fixture_source(2)).hexdigest()}
    try:
        result["jars"] = prepare(instance, lock, correction)
        if correction:
            result["correction_sha256"] = sha256(correction)
        for phase, restore in (("first-boot", False), ("restart", True)):
            result["runs"][phase] = boot(instance, evidence / f"{phase}.console.log", restore)
        check(*(run["measurements"] for run in result["runs"].values()), bool(correction))
        result["status"] = "PASSED"
        print("PASSED: native cross-mod XP storage, backpressure, filter behavior, and saved state verified.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
