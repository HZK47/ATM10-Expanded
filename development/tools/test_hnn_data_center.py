"""Measure the exact stock HNN Data Center in an isolated NeoForge instance."""
import argparse
import gzip
import json
import re
import shutil
import socket
from pathlib import Path

from build_hnn_wildlife import HNN, RUNTIME
from smoke_server import Console, READY, ROOT, SAVE, poll_fixture, settings
from stage_server import sha256

PORT = 25589
FIXTURE = Path(__file__).with_name("fixtures") / "hnn_data_center.js"
MODS = (HNN, "Placebo-1.21.1-9.9.4.jar", "kubejs-neoforge-2101.7.2-build.381.jar", "rhino-2101.2.8-build.91.jar")


def prepare(instance, candidate=False):
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    pins = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    exact = {name: sha256(RUNTIME / "mods" / name) for name in MODS}
    if exact != {name: pins[name] for name in MODS}:
        raise ValueError("The exact stock dependencies changed")
    for name in ("mods", "tmp", "kubejs/server_scripts"):
        (instance / name).mkdir(parents=True)
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    files = {name: RUNTIME / "mods" / name for name in MODS}
    if candidate:
        review = json.loads((ROOT / "reference/audits/hnn-6.6.0-upgrade.json").read_text(encoding="utf-8"))
        verified = (ROOT / review["path"]).resolve(strict=True)
        if (verified.parent != ROOT / "downloads/candidates" or review["release_version"] != "1.21.1-6.6.0"
            or review["status"] != "VERIFIED_STATIC" or sha256(verified) != review["sha256"]):
            raise ValueError("Expected the exact publisher candidate")
        files.pop(HNN)
        exact.pop(HNN)
        files[verified.name] = verified
        exact[verified.name] = review["sha256"]
    for name, source in files.items():
        shutil.copy2(source, instance / "mods" / name)
    shutil.copy2(FIXTURE, instance / "kubejs/server_scripts/atmx_hnn_data_center_test_only.js")
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        f"server-ip=127.0.0.1\nserver-port={PORT}\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nlevel-seed=8621266\n"
        "view-distance=5\nsimulation-distance=4\n", encoding="ascii",
    )
    (instance / "user_jvm_args.txt").write_text(
        "-Xms512M\n-Xmx1536M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii",
    )
    return exact


def observe(console, token, timeout=55):
    line = console.wait_for(rf"ATMX_CENTER_{token}|ATMX_CENTER_FAIL|Error in 'ServerEvents.tick'", timeout)
    if f"ATMX_CENTER_{token}" not in line:
        raise AssertionError(line)
    return line


def run(instance, evidence, result, keep_legacy_shell=False, startup_timeout=150, verify_restart=False, extra=None):
    console = Console(instance, evidence / "server.console.log")
    try:
        result["ready"] = console.wait_for(READY, startup_timeout)
        with socket.create_connection(("127.0.0.1", int(settings(instance)["server-port"])), timeout=5):
            result["loopback_socket_connected"] = True
        console.command("execute in minecraft:overworld run forceload add 13 0 19 6")
        for x in (13, 19):
            poll_fixture(console, f"ATMX_CENTER_CHUNK_{x}", f"if loaded {x} 201 0")
        for command in (
            "fill 13 200 0 19 200 6 minecraft:obsidian",
            "fill 13 201 0 19 205 0 minecraft:black_stained_glass",
            "fill 13 201 6 19 205 6 minecraft:black_stained_glass",
            "fill 13 201 1 13 205 5 minecraft:black_stained_glass",
            "fill 19 201 1 19 205 5 minecraft:black_stained_glass",
            "fill 13 206 0 19 206 6 minecraft:black_stained_glass",
            "setblock 13 202 0 minecraft:air",
            "setblock 16 201 0 hostilenetworks:data_center[facing=north]",
        ):
            console.command(command)
        result["incomplete"] = observe(console, "EXPECT_SHELL")
        console.command("setblock 13 202 0 minecraft:black_stained_glass")
        result["unpowered_tickets"] = json.loads(observe(console, "UNPOWERED").split("ATMX_CENTER_UNPOWERED ", 1)[1])
        result["saturated"] = observe(console, "BACKPRESSURE")
        result["concurrent"] = observe(console, "ACTIVE")
        result["production"] = json.loads(observe(console, "PRODUCTION").split("ATMX_CENTER_PRODUCTION ", 1)[1])
        if not keep_legacy_shell:
            console.command("setblock 13 202 0 minecraft:air")
            result["released_tickets"] = json.loads(observe(console, "RELEASE").split("ATMX_CENTER_RELEASE ", 1)[1])
        if keep_legacy_shell or verify_restart:
            if verify_restart:
                console.command("setblock 13 202 0 minecraft:black_stained_glass")
            console.command("setblock 20 201 8 minecraft:diamond_block")
            poll_fixture(console, "ATMX_CENTER_MARKED_MIGRATION", "if block 20 201 8 minecraft:diamond_block")
        else:
            console.command("execute in minecraft:overworld run forceload remove 13 0 19 6")
        if extra is not None:
            result.update(extra(console, False))
        console.command("save-all flush")
        result["saved"] = console.wait_for(SAVE, 90)
        if keep_legacy_shell:
            saved_chunks = (instance / "world/data/chunks.dat").read_bytes()
            if b"hostilenetworks:data_center" not in gzip.decompress(saved_chunks):
                raise ValueError("The flushed legacy world lacks the loaded Data Center ticket")
            (instance / "legacy-live-save-chunks.dat").write_bytes(saved_chunks)
        console.stop()
        result["exit"] = 0
    finally:
        console.close()


def migrate(instance, target, evidence):
    world = instance / "world"
    legacy_snapshot = instance / "legacy-live-save-chunks.dat"
    expected = prepare(target, candidate=True)
    shutil.copytree(world, target / "world", ignore=shutil.ignore_patterns("session.lock"))
    if sha256(world / "level.dat") != sha256(target / "world/level.dat"):
        raise ValueError("The copied candidate world differs from the stopped source")
    # Recreate the ticket data from the verified live save. Graceful shutdown removes stock shell tickets.
    copied_chunks = target / "world/data/chunks.dat"
    shutil.copy2(legacy_snapshot, copied_chunks)
    if sha256(copied_chunks) != sha256(legacy_snapshot):
        raise ValueError("The isolated candidate ticket snapshot differs")
    result = {"candidate_mods": expected, "world_copy_leveldat_sha256": sha256(world / "level.dat"),
              "legacy_saved_tickets_sha256": sha256(legacy_snapshot),
              "legacy_saved_tickets_path": legacy_snapshot.relative_to(ROOT).as_posix()}
    result.update(resume_saved_center(target, evidence / "migration.console.log"))
    return result


def resume_saved_center(instance, log_path, startup_timeout=150, extra=None):
    console = Console(instance, log_path)
    try:
        result = {"ready": console.wait_for(READY, startup_timeout)}
        with socket.create_connection(("127.0.0.1", int(settings(instance)["server-port"])), timeout=5):
            result["loopback_socket_connected"] = True
        result["preserved_before"] = json.loads(observe(console, "MIGRATED").split("ATMX_CENTER_MIGRATED ", 1)[1])
        result["resumed"] = json.loads(observe(console, "RESUMED").split("ATMX_CENTER_RESUMED ", 1)[1])
        console.command("execute in minecraft:overworld run forceload remove 13 0 19 6")
        if extra is not None:
            result.update(extra(console, True))
        console.command("save-all flush")
        result["saved"] = console.wait_for(SAVE, 90)
        console.stop()
        result["exit"] = 0
        return result
    finally:
        console.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--candidate", action="store_true")
    modes.add_argument("--migration", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-hnn-center-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh expanded-hnn-center instance")
    instance, evidence = ROOT / "testing" / args.instance, ROOT / "benchmarks" / args.instance
    migration_target = ROOT / "testing" / f"{args.instance}-candidate"
    destinations = (instance, evidence, migration_target) if args.migration else (instance, evidence)
    if any(path.resolve() != path or path.exists() for path in destinations):
        raise ValueError("Expected fresh disposable paths in the workspace")
    with socket.socket() as port:
        port.bind(("127.0.0.1", PORT))
    evidence.mkdir()
    result = {"status": "FAILED", "authenticated_players": 0, "fixture_sha256": sha256(FIXTURE),
              "scope": "Stock HNN native Data Center. One hollow 7-by-7-by-7 shell spans two chunks."}
    try:
        result["locked_mods"] = prepare(instance, args.candidate)
        run(instance, evidence, result, keep_legacy_shell=args.migration)
        expected_ticket_count = 0 if args.candidate else 1
        if result["unpowered_tickets"] != {"nonTicking": expected_ticket_count, "ticking": 0}:
            raise AssertionError("The actual shell ticket tracker differs from the selected release")
        if args.migration:
            result["migration"] = migrate(instance, migration_target, evidence)
        result["status"] = "PASSED"
        print("PASSED: 25 native HNN Data Center jobs, full-output rejection and verified shell ticket behavior.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()