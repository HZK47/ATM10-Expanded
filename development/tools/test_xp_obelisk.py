"""Measure whole-point XP conservation through the locked Ender IO obelisk."""
import argparse
import json
import re
import shutil
import socket
from pathlib import Path

from build_xp_conservation import ARTIFACT, CLUMPS_MOD, ENDER_IO, HOPPER_ARTIFACT, HOPPER_MOD, ROUTER_ARTIFACT, ROUTER_MODS
from promote_additive_preview import existing_jars, locked_jars
from smoke_server import Console, READY, ROOT, SAVE, poll_fixture, settings
from stage_server import sha256

RUNTIME = ROOT / "server/runtime"
FIXTURE = Path(__file__).with_name("fixtures") / "xp_obelisk.js"
DEPENDENCIES = (
    ENDER_IO,
    "kubejs-neoforge-2101.7.2-build.381.jar",
    "rhino-2101.2.8-build.91.jar",
)
PORT = 25585


def prepare_lean(instance, artifact):
    if artifact is not None and not artifact.is_file():
        raise FileNotFoundError("Build the isolated fix with build_xp_conservation.py")
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    locked = {Path(entry["path"]).name: entry["sha256"] for entry in lock["baseline_server_jars"]}
    needed = DEPENDENCIES
    if artifact in (ROUTER_ARTIFACT, HOPPER_ARTIFACT):
        needed = (*needed, *(file for file, _ in ROUTER_MODS.values()))
    if artifact == HOPPER_ARTIFACT:
        needed = (*needed, HOPPER_MOD[0], CLUMPS_MOD[0])
    installed = {name: sha256(RUNTIME / "mods" / name) for name in needed}
    if installed != {name: locked[name] for name in needed}:
        raise ValueError("The installed test dependencies differ from the release lock")

    for name in ("mods", "tmp", "kubejs/server_scripts"):
        (instance / name).mkdir(parents=True)
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    for name in needed:
        shutil.copy2(RUNTIME / "mods" / name, instance / "mods" / name)
    if artifact is not None:
        shutil.copy2(artifact, instance / "mods" / artifact.name)
        installed[artifact.name] = sha256(artifact)
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        f"server-ip=127.0.0.1\nserver-port={PORT}\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nlevel-seed=8621266\n"
        "view-distance=5\nsimulation-distance=4\n", encoding="ascii",
    )
    (instance / "user_jvm_args.txt").write_text(
        "-Xms512M\n-Xmx1536M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii"
    )
    return installed


def verify_package(instance, version):
    package_audit = ROOT / "reference/audits" / f"staged-{version}-package.json"
    evidence = json.loads(package_audit.read_text(encoding="utf-8"))
    lockfile = instance / "release-lock.json"
    lock = json.loads(lockfile.read_text(encoding="utf-8"))
    expected = locked_jars(lock)
    if (evidence["clean_server_install"] != "PASSED" or evidence["version"] != version
            or evidence["server_instance"] != instance.relative_to(ROOT).as_posix()
            or lock["version"] != version or ARTIFACT.name not in expected
            or (instance / "baseline-world/level.dat").exists()):
        raise ValueError("Expected a fresh, checked package installation with the XP fix")
    for name, digest in evidence["artifacts"].items():
        if sha256(ROOT / name) != digest:
            raise ValueError(f"The tested package differs from its recorded hash: {name}")
    existing_jars(instance / "mods", expected)
    for name, digest in lock["overlay_sha256"].items():
        if sha256(instance / name) != digest:
            raise ValueError(f"The installed overlay differs from its lock: {name}")
    return {name: expected[name] for name in (*DEPENDENCIES, ARTIFACT.name)}, len(expected), sha256(lockfile)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--fix", action="store_true")
    mode.add_argument("--router-fix", action="store_true")
    mode.add_argument("--hopper-fix", action="store_const", const=HOPPER_ARTIFACT)
    mode.add_argument("--installed-package", action="store_true")
    args = parser.parse_args()
    name_pattern = (r"release-server-\d+\.\d+\.\d+-preview\.\d+" if args.installed_package
                    else r"expanded-xp-obelisk-[a-z0-9-]+")
    if not re.fullmatch(name_pattern, args.instance):
        parser.error("Use an isolated XP instance or a checked release-server preview")

    instance = ROOT / "testing" / args.instance
    evidence = ROOT / "benchmarks" / args.instance
    if instance.resolve() != instance or evidence.resolve() != evidence or evidence.exists():
        raise ValueError("Expected isolated paths confined to the project workspace")
    if args.installed_package:
        version = args.instance.removeprefix("release-server-")
        installed, exact_jars, lock_sha = verify_package(instance, version)
    else:
        if instance.exists():
            raise ValueError("Use a fresh instance")
        artifact = args.hopper_fix or (ROUTER_ARTIFACT if args.router_fix else ARTIFACT if args.fix else None)
        installed = prepare_lean(instance, artifact)
    config = settings(instance)
    protected = {
        "server-ip": "127.0.0.1", "online-mode": "true", "white-list": "true",
        "enforce-whitelist": "true", "enable-rcon": "false", "enable-query": "false",
    }
    port = int(config["server-port"])
    if port == 25565 or any(config.get(key) != value for key, value in protected.items()):
        raise ValueError("Expected an isolated authenticated loopback instance")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", port))

    evidence.mkdir()
    fixture = instance / "kubejs/server_scripts/atmx_obelisk_test_only.js"
    if args.installed_package:
        fixture.parent.mkdir(parents=True, exist_ok=True)
    with fixture.open("xb") as handle:
        handle.write(FIXTURE.read_bytes())
    ready_timeout = 520 if args.installed_package else 150
    result = {
        "fixture_sha256": sha256(FIXTURE), "mods": installed, "authenticated_players": 0,
        "scope": "Native Ender IO XP Obelisks and isolated synthetic player objects. No client connections.",
    }
    if args.installed_package:
        result.update(package_version=version, exact_locked_jars=exact_jars, release_lock_sha256=lock_sha)
    lifecycle = {"test": "T-RELEASE-02", "instance": instance.relative_to(ROOT).as_posix(),
                 "settings": config, "runs": [], "workload": result["scope"]}
    console = None
    try:
        console = Console(instance, evidence / "first-boot.console.log")
        result["ready"] = console.wait_for(READY, ready_timeout)
        with socket.create_connection(("127.0.0.1", port), timeout=5):
            pass
        console.command("execute in minecraft:overworld run forceload add 0 0")
        poll_fixture(console, "ATMX_OBELISK_CHUNK_READY", "if loaded 1 200 1")
        console.command("setblock 1 200 1 enderio:xp_obelisk")
        console.command("setblock 2 200 1 enderio:xp_obelisk")
        console.command("setblock 3 200 1 minecraft:gold_block")
        line = console.wait_for(r"ATMX_OBELISK_(OBSERVED|ERROR)|Error in 'ServerEvents.tick'", 60)
        marker = "ATMX_OBELISK_OBSERVED "
        if marker not in line:
            raise AssertionError(line)
        result["measurements"] = json.loads(line.split(marker, 1)[1])
        console.command("setblock 3 200 1 minecraft:diamond_block")
        console.command("save-all flush")
        result["saved"] = console.wait_for(SAVE, 60)
        console.stop()
        lifecycle["runs"].append({
            "name": "first-boot", "ready_line": result["ready"], "save_line": result["saved"],
            "loopback_socket_connected": True, "graceful_exit_code": 0,
        })
        console.close()
        console = None

        console = Console(instance, evidence / "restart.console.log")
        result["restart_ready"] = console.wait_for(READY, ready_timeout)
        with socket.create_connection(("127.0.0.1", port), timeout=5):
            pass
        marker = "ATMX_OBELISK_RESTART "
        # The forced fixture chunk may be ticking before the ready log is printed.
        raw_log = console.log_path.read_text(encoding="utf-8", errors="replace")
        saved_probe = next((entry for entry in raw_log.splitlines() if marker in entry), None)
        if saved_probe is None:
            saved_probe = console.wait_for(r"ATMX_OBELISK_(RESTART|ERROR)|Error in 'ServerEvents.tick'", 60)
        if marker not in saved_probe:
            raise AssertionError(saved_probe)
        result["after_restart"] = json.loads(saved_probe.split(marker, 1)[1])
        console.command("execute in minecraft:overworld run forceload remove 0 0")
        console.command("save-all flush")
        result["restart_saved"] = console.wait_for(SAVE, 120)
        console.stop()
        lifecycle["runs"].append({
            "name": "restart", "ready_line": result["restart_ready"], "save_line": result["restart_saved"],
            "loopback_socket_connected": True, "graceful_exit_code": 0,
            "persisted_xp_fluid_evidence": result["after_restart"],
        })

        measurements = result["measurements"]
        xp_cases = ("stored", "recovered", "deposit", "withdrawal", "depositWhole", "withdrawalWhole")
        conserved = all(measurements[key]["valueDeltaMb"] == 0 for key in xp_cases)
        persisted = all(result["after_restart"][key] == measurements["raw"][key]
                        for key in ("sourceMb", "destinationMb"))
        result["status"] = "PASSED" if conserved and persisted else "FAILED"
        print(line)
    except Exception as error:
        result.update(status="FAILED", reason=str(error))
        raise
    finally:
        if console is not None:
            console.close()
        if args.installed_package:
            fixture.unlink()
            lifecycle["status"] = result["status"]
            (evidence / "lifecycle.json").write_text(json.dumps(lifecycle, indent=2) + "\n", encoding="utf-8")
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result["status"] == "PASSED"


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
