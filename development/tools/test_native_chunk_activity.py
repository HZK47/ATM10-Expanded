"""Exercise real Mekanism billing and bounded native residency in a private server."""
import argparse
import hashlib
import importlib.util
import json
import re
import shutil
import socket
from pathlib import Path
from zipfile import ZipFile

from build_native_chunk_activity import ARTIFACT, INSTANCE
from build_release import locked_jars
from smoke_server import Console, LOADER_ARGS, READY, ROOT, SAVE, poll_fixture, settings

FIXTURE = Path(__file__).with_name("fixtures") / "powered_residency.js"
LOCKED_MODS = (
    "Mekanism-1.21.1-10.7.19.85.jar", "kubejs-neoforge-2101.7.2-build.381.jar", "rhino-2101.2.8-build.91.jar",
    "ftb-chunks-neoforge-2101.1.24.jar", "ftb-teams-neoforge-2101.1.12.jar",
    "ftb-library-neoforge-2101.1.39.jar", "architectury-13.0.12-neoforge.jar",
)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def seed_fixture_teams(instance, team_ids):
    players = instance / "baseline-world/ftbteams/player"
    players.mkdir(parents=True)
    for slot, uuid in enumerate(team_ids):
        team = {"id": uuid, "type": "player", "player_name": f"ATMXFixture{slot}",
                "ranks": {uuid: "owner"}, "properties": {}, "message_history": [], "extra": {}}
        (players / f"{uuid}.snbt").write_text(json.dumps(team) + "\n", encoding="utf-8")


def stage_full_payload(instance, lock):
    spec = importlib.util.spec_from_file_location("atmx_release_package", ROOT / "server/package/pack_runtime.py")
    package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)
    original = ROOT / "downloads/ServerFiles-8.6.zip"
    package.assert_digest(original, lock["upstream"]["server_sha256"])
    for mod in lock["additions"]:
        if mod["server"] and not mod.get("bundled"):
            package.assert_digest(ROOT / "downloads/candidates" / mod["filename"], mod["sha256"])
    with ZipFile(original) as archive:
        for member in archive.infolist():
            package.safe_member(member.filename)
        archive.extractall(instance)
    for relative, source in package.package_overlay(lock):
        destination = package.project_path(instance, instance / package.safe_member(relative))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as output, source.open("rb") as stream:
            shutil.copyfileobj(stream, output)
    if lock.get("replacements"):
        for relative, content in package.generated_hnn_overlay(lock, original).items():
            destination = package.project_path(instance, instance / package.safe_member(relative))
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as output:
                output.write(content)
    package.install_mods(lock, ROOT, instance, "server")
    expected = locked_jars(lock)
    actual = {jar.name: sha256(jar) for jar in (instance / "mods").glob("*.jar")}
    if actual != expected:
        raise ValueError("The offline full pack differs from the locked server release")
    return actual


def case_paths(name, prefix):
    if not re.fullmatch(re.escape(prefix) + r"[a-z0-9-]+", name):
        raise ValueError("Use a new disposable chunk activity instance")
    instance = ROOT / "testing" / name
    evidence = ROOT / "benchmarks" / name
    if instance.resolve() != instance or evidence.resolve() != evidence:
        raise ValueError("The disposable case path resolves outside its assigned directory")
    return instance, evidence


def prepared_full_case(name, prefix, fixture):
    instance, evidence = case_paths(name, prefix)
    if (instance / "baseline-world/level.dat").exists() or (evidence / "results.json").exists():
        raise ValueError("Preserve the previous world and use a new disposable case")
    result = json.loads((instance / "test-preflight.json").read_text(encoding="utf-8"))
    active = settings(instance)
    if (result.get("release_lock_sha256") != sha256(INSTANCE / "release-lock.json")
            or result["jar_sha256"] != sha256(instance / "mods" / ARTIFACT.name)
            or result["fixture_sha256"] != sha256(fixture)
            or result["fixture_sha256"] != sha256(instance / "kubejs/server_scripts/atmx_activity_test_only.js")
            or not (instance / LOADER_ARGS).is_file()
            or any(active.get(key) != value for key, value in {
                "server-ip": "127.0.0.1", "server-port": "25584", "online-mode": "true",
                "white-list": "true", "enforce-whitelist": "true", "enable-rcon": "false"}.items())):
        raise ValueError("The prepared full-pack fixture no longer matches its preflight")
    if {jar.name: sha256(jar) for jar in (instance / "mods").glob("*.jar")} != {
        **result["mods"], ARTIFACT.name: result["jar_sha256"]
    }:
        raise ValueError("The prepared full-pack mod set changed")
    if json.loads((instance / "whitelist.json").read_text(encoding="utf-8")) != []:
        raise ValueError("Expected a fresh empty isolated whitelist")
    return instance, evidence, result


def prepare_case(name, prefix, fixture, full_pack=False):
    instance, evidence = case_paths(name, prefix)
    if instance.exists() or evidence.exists():
        raise ValueError("Preserve existing test evidence and use a fresh instance name")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 25584))
    if not ARTIFACT.is_file():
        raise ValueError("Build the experiment with build_native_chunk_activity.py")

    lock = json.loads((INSTANCE / "release-lock.json").read_text(encoding="utf-8"))
    if full_pack:
        deployed = json.loads((ROOT / "reference/audits/dedicated-runtime.json").read_text(encoding="utf-8"))
        if (lock["version"] != deployed["version"]
                or (INSTANCE / "release-lock.json").read_bytes()
                != (ROOT / "server/package/release-lock.json").read_bytes()):
            raise ValueError("Expected the currently verified dedicated release lock")
        instance.mkdir()
        mods = stage_full_payload(instance, lock)
    else:
        locked = {Path(mod["path"]).name: mod["sha256"] for mod in lock["baseline_server_jars"]}
        mods = {filename: sha256(INSTANCE / "mods" / filename) for filename in LOCKED_MODS}
        if any(locked[filename] != digest for filename, digest in mods.items()):
            raise ValueError("The installed witness dependencies differ from the pack lock")
        instance.mkdir()

    for directory in ("mods", "config", "tmp", "kubejs/server_scripts"):
        (instance / directory).mkdir(parents=True, exist_ok=True)
    shutil.copytree(INSTANCE / "libraries", instance / "libraries")
    if not full_pack:
        shutil.copytree(INSTANCE / "config/Mekanism", instance / "config/Mekanism")
        for filename in LOCKED_MODS:
            shutil.copy2(INSTANCE / "mods" / filename, instance / "mods" / filename)
    shutil.copy2(ARTIFACT, instance / "mods" / ARTIFACT.name)
    shutil.copy2(fixture, instance / "kubejs/server_scripts/atmx_activity_test_only.js")
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        "server-ip=127.0.0.1\nserver-port=25584\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nlevel-name=baseline-world\n"
        "level-seed=8621266\nview-distance=8\nsimulation-distance=5\n", encoding="ascii")
    if full_pack:
        # The exact server package supplies its heap and loader settings. These overrides affect only fixture log language.
        with (instance / "user_jvm_args.txt").open("a", encoding="utf-8", newline="\n") as arguments:
            arguments.write("\n-Duser.language=en\n-Duser.country=US\n")
    else:
        (instance / "user_jvm_args.txt").write_text(
            "-Xms512M\n-Xmx1792M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii")
    evidence.mkdir()
    scope = (f"Complete locked {lock['version']} server pack plus the isolated experiment" if full_pack
             else "Reduced exact locked dependencies and real block entities")
    result = {"authenticated_players": 0, "scope": scope,
              "mods": mods, "jar_sha256": sha256(ARTIFACT), "fixture_sha256": sha256(fixture),
              "minecraft": lock["minecraft"], "neoforge": lock["neoforge"], "native_config": {
                  path.name: sha256(path) for path in (instance / "config/Mekanism").glob("*.toml")}}
    if full_pack:
        result.update(release_version=lock["version"], release_lock_sha256=sha256(INSTANCE / "release-lock.json"))
        (instance / "test-preflight.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return instance, evidence, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    instance, evidence, result = prepare_case(args.instance, "expanded-powered-residency-", FIXTURE)
    log = evidence / "server.console.log"
    server = Console(instance, log)
    try:
        result["ready"] = server.wait_for(READY, 135)
        server.command("execute in minecraft:overworld run forceload add 1024 0 1040 0")
        poll_fixture(server, "ATMX_POWERED_RESIDENCY_READY", "if loaded 1040 200 0")
        for x in (1028, 1040, 1042):
            server.command(f"execute in minecraft:overworld run setblock {x} 200 0 mekanism:dimensional_stabilizer")
        server.command("execute in minecraft:overworld run setblock 1025 200 0 minecraft:gold_block")
        authority = server.wait_for(r"ATMX_POWERED_RESIDENCY_(AUTHORITY|FAIL)|Error in 'ServerEvents.tick'", 30)
        if "ATMX_POWERED_RESIDENCY_AUTHORITY" not in authority:
            raise AssertionError(authority)
        result["live_claim_authority"] = authority
        legacy = server.wait_for(r"ATMX_POWERED_RESIDENCY_(LEGACY|FAIL)|Error in 'ServerEvents.tick'", 30)
        if "ATMX_POWERED_RESIDENCY_LEGACY" not in legacy:
            raise AssertionError(legacy)
        result["legacy_isolation"] = legacy
        server.command("execute in minecraft:overworld run forceload remove 1040 0")
        marker = server.wait_for(r"ATMX_POWERED_RESIDENCY_(PASS|FAIL)|Error in 'ServerEvents.tick'", 65)
        result["witness"] = marker
        if "ATMX_POWERED_RESIDENCY_PASS" not in marker:
            raise AssertionError(marker)
        server.command("execute in minecraft:overworld run forceload remove 1024 0")
        server.command("save-all flush")
        result["save"] = server.wait_for(SAVE, 100)
        server.stop()
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        for phase in ("BILLING", "DEPLETED"):
            label = f"ATMX_POWERED_RESIDENCY_{phase} "
            result[phase.lower()] = json.loads(next(line.split(label, 1)[1] for line in lines if label in line))
        result["status"] = "PASSED"
        print(marker)
    except Exception as error:
        result.update(status="FAILED", reason=str(error))
        raise
    finally:
        server.close()
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
