"""Promote a verified preview from its exact staged packages and a stopped-world backup."""
import argparse
import hashlib
import json
import msvcrt
import os
import re
import socket
import tempfile
from pathlib import Path

from build_release import ROOT, locked_jars, sha256
from build_xp_conservation import HOPPER_ARTIFACT, ROUTER_ARTIFACT
from check_staged_release import PREFIX, inspect_zip
from migrate_hnn_quest_tutorial import COMBINED_LANG, migrate_router_translation, migrate_translation
from migrate_quest_navigation import NAVIGATION_MERGED, prepare_table
from navigation_groups import GROUPS, GROUPS_HELPER
from preserve_hnn_mimic import PACK_NAME
from render_hnn_quest_tutorial import LANG, MERGED_LANG, RENDERER, TUTORIAL_ASSET
import render_router_xp_tutorial as router_tutorial
from smoke_server import settings
from stage_quest_navigation import TRANSLATION
from test_xp_hopper_transfer import check as verify_hopper

VERSION = r"\d+\.\d+\.\d+-preview\.\d+"
ARTIFACTS = ("ATM10-Expanded-Client.zip", "ATM10-Expanded-Server.zip")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def ensure_stopped(port):
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        listener.bind(("127.0.0.1", port))


def write_atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".atmx-", delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def existing_jars(directory, expected):
    actual = {entry.name: entry for entry in directory.glob("*.jar")}
    if actual.keys() != expected.keys():
        raise ValueError(f"Installed JAR names differ from the lock: {directory}")
    for name, checksum in expected.items():
        if actual[name].resolve() != actual[name] or sha256(actual[name]) != checksum:
            raise ValueError(f"Installed JAR differs from the lock: {actual[name]}")


def xp_bundle_replacement(old, new):
    prior = next((row for row in old["additions"] if row["mod_id"] == "atmxpconservation"), None)
    updated = next((row for row in new["additions"] if row["mod_id"] == "atmxpconservation"), None)
    if prior == updated or prior is None:
        return None
    transitions = {("atm10-xp-conservation-0.1.0.jar", ROUTER_ARTIFACT.name),
                   (ROUTER_ARTIFACT.name, HOPPER_ARTIFACT.name)}
    if (
        updated is None or (prior["filename"], updated["filename"]) not in transitions
        or any(not row.get("bundled") or row["source"] != "project-owned" or not (row["client"] and row["server"])
               for row in (prior, updated))
    ):
        raise ValueError("Unexpected change to the installed project-owned XP module")
    return prior


def build_plan(version, audit, backup):
    runtime = ROOT / "server" / "runtime"
    package = ROOT / "server" / "package"
    releases = ROOT / "releases"
    stage = releases / "staging" / version
    current_lock = runtime / "release-lock.json"
    installed = current_lock.read_bytes()
    old = json.loads(installed)
    old_package = inspect_zip(releases / ARTIFACTS[1], "")
    server = inspect_zip(stage / ARTIFACTS[1], "")
    client = inspect_zip(stage / ARTIFACTS[0], PREFIX)
    updated = server["release-lock.json"]
    new = json.loads(updated)
    if (
        not re.fullmatch(VERSION, old["version"]) or old["version"] == new["version"]
        or new["version"] != version or client["release-lock.json"] != updated
        or old_package["release-lock.json"] != installed or (backup / "release-lock.json").read_bytes() != installed
    ):
        raise ValueError("Existing, staged, or backed-up release lock differs")
    mutable = {"version", "overlay_sha256", "additions", "replacements", "quest_tutorial",
               "quest_navigation", "xp_quest_tutorial"}
    if {key: value for key, value in old.items() if key not in mutable} != {
        key: value for key, value in new.items() if key not in mutable
    }:
        raise ValueError("The original baseline changed")
    old_tutorial = old.get("quest_tutorial")
    tutorial = new.get("quest_tutorial")
    if old_tutorial is not None and old_tutorial != tutorial:
        raise ValueError("The previous quest tutorial lock changed")
    add_tutorial = tutorial is not None and old_tutorial is None
    old_xp_tutorial = old.get("xp_quest_tutorial")
    xp_tutorial = new.get("xp_quest_tutorial")
    if old_xp_tutorial is not None and old_xp_tutorial != xp_tutorial:
        raise ValueError("The previous XP Vacuum tutorial lock changed")
    add_xp_tutorial = xp_tutorial is not None and old_xp_tutorial is None
    prior_navigation = old.get("quest_navigation")
    navigation = new.get("quest_navigation")
    if prior_navigation is not None and prior_navigation != navigation:
        raise ValueError("The previously installed quest navigation lock changed")
    add_navigation = navigation is not None and prior_navigation is None
    old_replacements = old.get("replacements", [])
    new_replacements = new.get("replacements", [])
    if not all(row in new_replacements for row in old_replacements):
        raise ValueError("A prior publisher replacement differs")
    introduced = [row for row in new_replacements if row not in old_replacements]
    obsolete_xp = xp_bundle_replacement(old, new)
    if not all(entry == obsolete_xp or entry in new["additions"] for entry in old["additions"]):
        raise ValueError("An existing publisher addition changed")
    before_jars = locked_jars(old)
    after_jars = locked_jars(new)
    removed = {row["baseline_filename"]: row["baseline_sha256"] for row in introduced}
    retired_overlay = set()
    if obsolete_xp:
        removed[obsolete_xp["filename"]] = obsolete_xp["sha256"]
        retired_overlay.add(f"mods/{obsolete_xp['filename']}")
    if (
        any(row["mod_id"] != "hostilenetworks" for row in introduced)
        or any(before_jars.get(name) != checksum or name in after_jars for name, checksum in removed.items())
        or any(after_jars.get(name) != checksum for name, checksum in before_jars.items() if name not in removed)
    ):
        raise ValueError("The JAR change differs from the verified publisher replacement")
    runtime_mods = runtime / "mods"
    test = ROOT / "testing" / f"release-server-{version}"
    if (test / "release-lock.json").read_bytes() != updated:
        raise ValueError("The tested installation has a different lock")
    existing_jars(runtime_mods, before_jars)
    existing_jars(test / "mods", after_jars)
    package_updates = {"release-lock.json", "pack_runtime.py"}
    package_additions = {"preserve_hnn_mimic.py"} if introduced else set()
    if add_tutorial:
        new_files = tutorial["package_sha256"]
        if new_files.keys() != {RENDERER, TUTORIAL_ASSET} or any(
            key not in server or digest(server[key]) != checksum for key, checksum in new_files.items()
        ):
            raise ValueError("The staged quest tutorial sources differ from their lock")
        package_additions.update(new_files)
    if add_xp_tutorial:
        files = xp_tutorial["package_sha256"]
        if files.keys() != {router_tutorial.RENDERER, router_tutorial.ASSET} or any(
            key not in server or digest(server[key]) != checksum for key, checksum in files.items()
        ):
            raise ValueError("The staged XP Vacuum tutorial sources differ from their lock")
        package_additions.update(files)
    if add_navigation:
        if navigation["package_sha256"] != {GROUPS_HELPER: digest(server[GROUPS_HELPER])}:
            raise ValueError("The staged quest group helper differs from its lock")
        package_additions.add(GROUPS_HELPER)
    retired_package_files = {f"overlay/{relative}" for relative in retired_overlay}
    if any(server.get(path) != value for path, value in old_package.items()
           if path not in package_updates and path not in retired_package_files):
        raise ValueError("A previously installed package entry changed")
    if any(key not in server or server[key] != client.get(key) for key in package_updates | package_additions):
        raise ValueError("Shared installer or lock entries differ between packages")
    for key, data in old_package.items():
        if (package / key).read_bytes() != data:
            raise ValueError(f"Installed package content differs: {key}")
    before = old["overlay_sha256"]
    after = new["overlay_sha256"]
    if any(after.get(name) != checksum for name, checksum in before.items() if name not in retired_overlay):
        raise ValueError("The previously shipped overlay changed")
    for relative in before:
        effective = NAVIGATION_MERGED if prior_navigation and relative == TRANSLATION else relative
        installed_file = runtime / effective
        if relative.startswith("config/"):
            if (backup / effective).read_bytes() != installed_file.read_bytes():
                raise ValueError(f"Runtime config changed after backup: {relative}")
        elif sha256(installed_file) != before[relative]:
            raise ValueError(f"Existing runtime overlay differs: {relative}")

    additions = sorted(after.keys() - before.keys())
    expected = {f"overlay/{item}" for item in additions}
    if ((not additions and not introduced and not add_tutorial and not add_xp_tutorial and not add_navigation)
        or server.keys() - old_package.keys() != expected | package_additions
        or old_package.keys() - server.keys() != retired_package_files):
        raise ValueError("The staged package additions differ from the verified lock")
    plan = {runtime_mods / name: None for name in sorted(removed)}
    for relative in retired_package_files:
        plan[package / relative] = None
    for name in sorted(after_jars.keys() - before_jars.keys()):
        destination = runtime_mods / name
        if destination.exists():
            raise ValueError(f"New publisher JAR already exists: {destination}")
        plan[destination] = (test / "mods" / name).read_bytes()
    navigation_files = set()
    if add_navigation:
        chapter_prefix = "config/ftbquests/quests/chapters/atmx_navigation_"
        navigation_files = {relative for relative in additions if relative.startswith(chapter_prefix)}
        if len(navigation_files) != len(navigation["expected_chapters"]) or TRANSLATION not in additions:
            raise ValueError("The staged overlays lack the verified navigation chapters")
        navigation_files.add(TRANSLATION)
    for relative in additions:
        key = f"overlay/{relative}"
        data = server[key]
        if (
            digest(data) != after[relative] or client.get(key) != data
            or (runtime / relative).exists() or (package / key).exists()
        ):
            raise ValueError(f"Unverified or conflicting new overlay file: {relative}")
        installed_path = runtime / relative
        if installed_path in plan and plan[installed_path] != data:
            raise ValueError(f"Bundled JAR differs from the verified installed copy: {relative}")
        if relative not in navigation_files:
            plan[installed_path] = data
        plan[package / key] = data
    for row in new_replacements:
        for entry, checksum in row["preservation_overlay_sha256"].items():
            relative = Path("config/openloader/packs") / PACK_NAME / entry
            installed_path = runtime / relative
            tested = (test / relative).read_bytes()
            if digest(tested) != checksum:
                raise ValueError(f"The tested generated overlay differs from its lock: {relative}")
            if row in introduced:
                if installed_path.exists():
                    raise ValueError(f"The generated overlay already exists: {relative}")
                plan[installed_path] = tested
            elif sha256(installed_path) != checksum:
                raise ValueError(f"An existing generated overlay differs from its lock: {relative}")
    if tutorial:
        installed_translation = runtime / MERGED_LANG
        tested = (test / MERGED_LANG).read_bytes()
        if (
            (runtime / LANG).exists() or (test / LANG).exists()
            or tutorial["installed_sha256"] != {LANG: digest(tested)}
        ):
            raise ValueError("The previously split or tested quest translation differs from the lock")
        expected = tutorial["source_sha256"] if add_tutorial else tutorial["installed_sha256"][LANG]
        if sha256(installed_translation) != expected or (backup / MERGED_LANG).read_bytes() != installed_translation.read_bytes():
            raise ValueError("The active quest translation differs from the grounded source or stopped backup")
        if add_tutorial:
            table = runtime / COMBINED_LANG
            table_bytes = table.read_bytes()
            if table_bytes != (backup / COMBINED_LANG).read_bytes():
                raise ValueError("The merged English quest table changed after backup")
            quest = json.loads(server[TUTORIAL_ASSET])["quest_id"]
            plan[table] = migrate_translation(installed_translation.read_bytes(), tested,
                                              table_bytes, (test / COMBINED_LANG).read_bytes(), quest)
            plan[installed_translation] = tested
    if add_navigation:
        if add_tutorial:
            raise ValueError("Apply navigation after the first verified Data Center tutorial deployment")
        original_groups = (runtime / GROUPS).read_bytes()
        if (digest(original_groups) != navigation["original_groups_sha256"]
            or original_groups != (backup / GROUPS).read_bytes()):
            raise ValueError("The active chapter groups differ from the original archive or stopped backup")
        if ((runtime / NAVIGATION_MERGED).exists()
            or sha256(test / NAVIGATION_MERGED) != new["overlay_sha256"][TRANSLATION]
            or (test / TRANSLATION).exists()):
            raise ValueError("The tested navigation translation differs from the native archive")
        plan[runtime / GROUPS] = (test / GROUPS).read_bytes()
        for relative in navigation_files - {TRANSLATION}:
            plan[runtime / relative] = (test / relative).read_bytes()
        plan[runtime / NAVIGATION_MERGED] = (test / NAVIGATION_MERGED).read_bytes()
        plan[runtime / COMBINED_LANG] = prepare_table(runtime, test, backup, navigation["group"])
    if xp_tutorial:
        relative = router_tutorial.MERGED_LANG
        installed = runtime / relative
        tested = (test / relative).read_bytes()
        checksum = xp_tutorial["installed_sha256"][router_tutorial.LANG]
        if (
            (runtime / router_tutorial.LANG).exists() or (test / router_tutorial.LANG).exists()
            or digest(tested) != checksum
        ):
            raise ValueError("The previously split or tested XP Vacuum translation differs from the lock")
        original = installed.read_bytes()
        expected = xp_tutorial["source_sha256"] if add_xp_tutorial else checksum
        if digest(original) != expected or original != (backup / relative).read_bytes():
            raise ValueError("The active XP Vacuum translation differs from the grounded source or stopped backup")
        if add_xp_tutorial:
            table = runtime / COMBINED_LANG
            active = table.read_bytes()
            if active != (backup / COMBINED_LANG).read_bytes():
                raise ValueError("The merged English quest table changed after backup")
            plan[table] = migrate_router_translation(
                original, tested, plan.get(table, active), (test / COMBINED_LANG).read_bytes(), xp_tutorial["quest_id"]
            )
            plan[installed] = tested
    plan[current_lock] = updated
    for key in sorted(package_additions):
        plan[package / key] = server[key]
    for key in sorted(package_updates):
        if old_package[key] != server[key]:
            plan[package / key] = server[key]
    lines = []
    for name in ARTIFACTS:
        artifact = stage / name
        data = artifact.read_bytes()
        checksum = digest(data)
        if checksum != audit["artifacts"][artifact.relative_to(ROOT).as_posix()]:
            raise ValueError(f"Staging ZIP differs from the clean install evidence: {name}")
        lines.append(f"{checksum}  {name}\n")
        plan[releases / name] = data
    sums = "".join(lines).encode("ascii")
    if (stage / "SHA256SUMS.txt").read_bytes() != sums:
        raise ValueError("Staged checksum file differs from the two ZIPs")
    plan[releases / "SHA256SUMS.txt"] = sums
    if any(not path.resolve().is_relative_to(ROOT) or path.resolve() != path for path in plan):
        raise ValueError("A project destination resolves outside its declared path")
    return plan


def apply(plan, recovery):
    recovery.mkdir()
    record = []
    for path, data in plan.items():
        relative = path.relative_to(ROOT).as_posix()
        prior = path.read_bytes() if path.exists() else None
        if prior is not None:
            write_atomic(recovery / "files" / relative, prior)
        record.append({
            "path": relative,
            "old_sha256": None if prior is None else digest(prior),
            "new_sha256": None if data is None else digest(data),
        })
    write_atomic(recovery / "changes.json", (json.dumps(record, indent=2) + "\n").encode("utf-8"))
    done = []
    try:
        for path, data in plan.items():
            if data is None:
                path.unlink()
            else:
                write_atomic(path, data)
            done.append(path)
        for entry in record:
            installed = ROOT / entry["path"]
            actual = sha256(installed) if installed.exists() else None
            if actual != entry["new_sha256"]:
                raise ValueError(f"Installed file differed after promotion: {installed}")
    except BaseException:
        for entry in reversed(record):
            path = ROOT / entry["path"]
            if path not in done:
                continue
            if entry["old_sha256"] is None:
                path.unlink()
            else:
                write_atomic(path, (recovery / "files" / entry["path"]).read_bytes())
        raise
    return len(record)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--backup", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(VERSION, args.version):
        parser.error("Use the verified staging version")
    backup = args.backup.resolve(strict=True)
    if backup.parent != ROOT / "backups":
        parser.error("Use a project-owned world backup directory")
    audit = read(ROOT / "reference" / "audits" / f"staged-{args.version}-package.json")
    test_dir = ROOT / "testing" / f"release-server-{args.version}"
    if audit["server_instance"] != test_dir.relative_to(ROOT).as_posix() or audit["clean_server_install"] != "PASSED":
        raise ValueError("The exact staging package has no verified clean installation")
    lifecycle = read(ROOT / "benchmarks" / test_dir.name / "lifecycle.json")
    if lifecycle["status"] != "PASSED" or lifecycle["instance"] != audit["server_instance"] or len(lifecycle["runs"]) != 2:
        raise ValueError("The exact staging package has no verified two-boot lifecycle")
    if not all(row["loopback_socket_connected"] and row["graceful_exit_code"] == 0 for row in lifecycle["runs"]):
        raise ValueError("The package test did not prove graceful boot and shutdown")
    candidate = read(test_dir / "release-lock.json")
    if candidate.get("quest_tutorial"):
        digest_expected = candidate["quest_tutorial"]["installed_sha256"][LANG]
        if (
            lifecycle.get("install_lock_sha256") != sha256(test_dir / "release-lock.json")
            or audit.get("quest_tutorial_runtime") != "PASSED"
            or lifecycle["runs"][-1].get("quest_table_sha256") != sha256(test_dir / COMBINED_LANG)
            or any(row.get("quest_translation_sha256") != digest_expected for row in lifecycle["runs"])
        ):
            raise ValueError("Staging did not verify the quest translation on both boots")
    if xp_tutorial := candidate.get("xp_quest_tutorial"):
        checksum = xp_tutorial["installed_sha256"][router_tutorial.LANG]
        if (
            lifecycle.get("install_lock_sha256") != sha256(test_dir / "release-lock.json")
            or audit.get("xp_quest_tutorial_runtime") != "PASSED"
            or any(row.get("xp_quest_translation_sha256") != checksum
                   or row.get("xp_quest", {}).get("id") != xp_tutorial["quest_id"]
                   or row["xp_quest"]["tasks"] != 1 or row["xp_quest"]["rewards"] != 1
                   for row in lifecycle["runs"])
        ):
            raise ValueError("Staging did not verify the XP Vacuum tutorial and its original task and reward on both boots")
    if candidate.get("quest_navigation"):
        expected = candidate["quest_navigation"]
        if audit.get("quest_navigation_runtime") != "PASSED" or any(
            run.get("navigation", {}).get("group") != expected["group"]
            or {chapter["id"]: chapter["original_links"] for chapter in run["navigation"]["chapters"]}
               != {key: chapter["links"] for key, chapter in expected["expected_chapters"].items()}
            for run in lifecycle["runs"]
        ):
            raise ValueError("Staging did not verify every existing quest link on both boots")
    runtime = ROOT / "server" / "runtime"
    previous = read(runtime / "release-lock.json")
    if xp_bundle_replacement(previous, candidate):
        if audit.get("xp_router_runtime") != "PASSED" or any(
            row.get("xp_router", {}).get("sophisticatedNativeXp") != 14
            or row["xp_router"].get("sophisticated", {}).get("mb") != 280 for row in lifecycle["runs"]
        ):
            raise ValueError("The XP module replacement needs both packaged router checks")
    if hopper_sha256 := locked_jars(candidate).get(HOPPER_ARTIFACT.name):
        if (
            audit.get("xp_hopper_runtime") != "PASSED"
            or lifecycle.get("xp_hopper_jar_sha256") != hopper_sha256
            or lifecycle.get("install_lock_sha256") != sha256(test_dir / "release-lock.json")
        ):
            raise ValueError("The hopper repair needs both packaged checks from the exact locked JAR")
        first, restarted = lifecycle["runs"]
        verify_hopper(first["xp_hopper"], restarted["xp_hopper"], corrected=True)
    existing = settings(runtime)
    if existing["server-ip"] != "127.0.0.1" or any(
        existing[key] != "true" for key in ("online-mode", "white-list", "enforce-whitelist")
    ):
        raise ValueError("Local authenticated server settings are required")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", existing["level-name"]):
        raise ValueError("Unsafe world directory")
    world = runtime / existing["level-name"]
    ensure_stopped(int(existing["server-port"]))
    ensure_stopped(int(settings(test_dir)["server-port"]))
    with (world / "session.lock").open("r+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            saved_world = backup / existing["level-name"] / "level.dat"
            if sha256(saved_world) != sha256(world / "level.dat"):
                raise ValueError("The stopped live world differs from its verified backup")
            for name in ("server.properties", "whitelist.json"):
                if (runtime / name).read_bytes() != (backup / name).read_bytes():
                    raise ValueError(f"Active settings changed after backup: {name}")
            promotion = backup / f"before-{args.version}-promotion"
            plan = build_plan(args.version, audit, backup)
            count = apply(plan, promotion)
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    print(f"Promoted {args.version} using {count} verified file changes.")
    print(f"Recovery files: {promotion}")


if __name__ == "__main__":
    main()