"""Check both staged ZIPs and exercise their normal Windows install commands."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from build_release import CLIENT, ROOT, SERVER, expected_client_files, locked_jars, sha256
from navigation_groups import GROUPS, GROUPS_HELPER
from preserve_hnn_mimic import PACK_NAME
from render_hnn_quest_tutorial import RENDERER, TUTORIAL_ASSET
import render_router_xp_tutorial as router_tutorial
from smoke_server import JAVA, LOADER_ARGS, settings

PREFIX = "overrides/atm10-expanded/"


def inspect_zip(path, prefix):
    with ZipFile(path) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names) or archive.testzip() is not None:
            raise ValueError(f"Bad ZIP integrity or duplicate entries: {path}")
        payload = {}
        for name in names:
            if name == "manifest.json" and prefix:
                continue
            if not name.startswith(prefix):
                raise ValueError(f"Unexpected package member: {name}")
            relative = name.removeprefix(prefix)
            member = PurePosixPath(relative)
            if (
                not relative or member.is_absolute() or member.as_posix() != relative
                or ".." in member.parts or "\\" in relative or ":" in relative
            ):
                raise ValueError(f"Invalid package member path: {name}")
            if not (
                relative in ("README.md", "pack_runtime.py", "release-lock.json", "preserve_hnn_mimic.py",
                             RENDERER, TUTORIAL_ASSET, GROUPS_HELPER, router_tutorial.RENDERER, router_tutorial.ASSET)
                or relative.startswith("overlay/")
            ):
                raise ValueError(f"Unexpected package contents: {name}")
            payload[relative] = archive.read(name)
        return payload


def unpack(payload, destination):
    destination.mkdir()
    for relative, data in payload.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def verify_overlay(lock, instance):
    generated = {
        f"config/openloader/packs/{PACK_NAME}/{entry}": checksum
        for row in lock.get("replacements", [])
        for entry, checksum in row["preservation_overlay_sha256"].items()
    }
    for feature in ("quest_tutorial", "xp_quest_tutorial"):
        if tutorial := lock.get(feature):
            for name, checksum in tutorial["installed_sha256"].items():
                if (instance / (name + "_merged")).exists():
                    raise ValueError("The first boot must load the authored split quest translation")
                generated[name] = checksum
    if navigation := lock.get("quest_navigation"):
        generated[GROUPS] = navigation["installed_groups_sha256"]
    for relative, checksum in {**lock["overlay_sha256"], **generated}.items():
        if sha256(instance / relative) != checksum:
            raise ValueError(f"Installed overlay hash mismatch: {relative}")


def run_installer(package, *args):
    subprocess.run([sys.executable, "-B", str(package / "pack_runtime.py"), *args, "--root", str(ROOT)], check=True)


def recover_neoforge(instance, lock, lock_bytes, cached_server):
    cached_server = cached_server.resolve(strict=True)
    if not cached_server.is_relative_to(ROOT) or lock["minecraft"] != "1.21.1":
        raise ValueError("Expected a project-local Minecraft 1.21.1 server JAR")
    with cached_server.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha1").hexdigest()
    if digest != "59353fb40c36d304f2035d51e7d6e6baa98dc05c":
        raise ValueError("Cached Minecraft server JAR differs from the official Mojang checksum")
    installer = instance / "neoforge-21.1.266-installer.jar"
    original_log = installer.with_suffix(".jar.log")
    if (
        instance.resolve() != instance or (instance / "release-lock.json").exists()
        or (instance / "baseline-world").exists()
        or sha256(installer) != lock["upstream"]["neo_installer_sha256"]
        or "Downloading minecraft server failed, invalid checksum." not in original_log.read_text(encoding="utf-8", errors="replace")
    ):
        raise ValueError("Expected a fresh installation interrupted at the vanilla server download")
    target = instance / "libraries/net/minecraft/server/1.21.1/server-1.21.1.jar"
    target.parent.mkdir(parents=True, exist_ok=True)
    with cached_server.open("rb") as stream, target.open("xb") as output:
        shutil.copyfileobj(stream, output)
    failed_log = instance / "neoforge-download-failed.log"
    with original_log.open("rb") as stream, failed_log.open("xb") as output:
        shutil.copyfileobj(stream, output)
    trace = instance / "install.recovery.log"
    with trace.open("xb") as output:
        subprocess.run([str(JAVA), "-Djava.io.tmpdir=tmp", "-jar", str(installer), "--installServer"],
                       cwd=instance, stdout=output, stderr=subprocess.STDOUT, check=True, timeout=420)
    if not (instance / LOADER_ARGS).is_file():
        raise ValueError("Recovered NeoForge installation did not generate Windows loader arguments")
    with (instance / "release-lock.json").open("xb") as output:
        output.write(lock_bytes)
    return {"vanilla_sha1": digest, "source": cached_server.relative_to(ROOT).as_posix(),
            "failed_log": failed_log.relative_to(ROOT).as_posix(), "recovery_log": trace.relative_to(ROOT).as_posix()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--port", required=True, type=int)
    parser.add_argument("--recover-neoforge", type=Path, metavar="CACHED_MINECRAFT_SERVER_JAR",
                        help="Complete a fresh install interrupted at the vanilla download using the verified local JAR")
    args = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+-preview\.\d+", args.version):
        parser.error("Use a preview release version")
    if not 1024 <= args.port <= 65535 or args.port == 25565:
        parser.error("Use a private test port distinct from the dedicated server")
    stage = ROOT / "releases" / "staging" / args.version
    client = stage / "ATM10-Expanded-Client.zip"
    server = stage / "ATM10-Expanded-Server.zip"
    client_files = inspect_zip(client, PREFIX)
    server_files = inspect_zip(server, "")
    lock = json.loads(server_files["release-lock.json"])
    if lock["version"] != args.version or server_files["release-lock.json"] != client_files["release-lock.json"]:
        raise ValueError("Package locks do not match")
    if lock.get("replacements") and (
        server_files.get("preserve_hnn_mimic.py") is None
        or server_files.get("preserve_hnn_mimic.py") != client_files.get("preserve_hnn_mimic.py")
    ):
        raise ValueError("Packages lack the same local overlay generator")
    quest_sources = {**lock.get("quest_tutorial", {}).get("package_sha256", {}),
                     **lock.get("xp_quest_tutorial", {}).get("package_sha256", {}),
                     **lock.get("quest_navigation", {}).get("package_sha256", {})}
    for payload in (client_files, server_files):
        actual = {name: hashlib.sha256(payload[name]).hexdigest()
                  for name in (RENDERER, TUTORIAL_ASSET, GROUPS_HELPER, router_tutorial.RENDERER, router_tutorial.ASSET)
                  if name in payload}
        if actual != quest_sources:
            raise ValueError("Quest sources differ from the release lock")
    bundled = {f"mods/{entry['filename']}": entry["sha256"] for entry in lock["additions"] if entry.get("bundled")}
    if bundled != {name: value for name, value in lock["overlay_sha256"].items() if name.startswith("mods/")}:
        raise ValueError("Bundled JAR overlays and the dependency lock differ")
    expected_members = {f"overlay/{name}" for name in lock["overlay_sha256"]}
    for payload in (client_files, server_files):
        overlay_names = {name for name in payload if name.startswith("overlay/")}
        if overlay_names != expected_members:
            raise ValueError("Packaged overlay list differs from lock")
        for relative, checksum in lock["overlay_sha256"].items():
            if hashlib.sha256(payload[f"overlay/{relative}"]).hexdigest() != checksum:
                raise ValueError(f"Packaged overlay hash mismatch: {relative}")

    with ZipFile(client) as archive, ZipFile(CLIENT) as original:
        manifest = json.loads(archive.read("manifest.json"))
        baseline = json.loads(original.read("manifest.json"))
    if (
        manifest["version"] != args.version or baseline["files"] != lock["baseline_client_files"]
        or manifest["files"] != expected_client_files(lock)
        or any(manifest[key] != baseline[key] for key in ("minecraft", "manifestType", "manifestVersion", "overrides"))
    ):
        raise ValueError("CurseForge manifest does not preserve the original supported schema")

    test = ROOT / "testing"
    client_package = test / f"package-client-{args.version}"
    server_package = test / f"package-server-{args.version}"
    profile = test / f"profile-client-{args.version}"
    instance = test / f"release-server-{args.version}"
    if args.recover_neoforge:
        for package, payload in ((client_package, client_files), (server_package, server_files)):
            if package.resolve() != package or any((package / name).read_bytes() != data for name, data in payload.items()):
                raise ValueError("Prior extracted package differs from the exact staged ZIP")
    else:
        unpack(client_files, client_package)
        unpack(server_files, server_package)
        profile.mkdir()
    for _ in range(2):
        run_installer(client_package, "apply-client", "--original", str(CLIENT), "--profile", str(profile))
        verify_overlay(lock, profile)
        for row in lock.get("replacements", []):
            if (
                (profile / "mods" / row["baseline_filename"]).exists()
                or sha256(profile / "mods" / row["filename"]) != row["sha256"]
            ):
                raise ValueError("Client supplement installed a different publisher replacement")
    recovery = None
    if args.recover_neoforge:
        recovery = recover_neoforge(instance, lock, server_files["release-lock.json"], args.recover_neoforge)
    else:
        run_installer(
            server_package, "install-server", "--instance", str(instance), "--port", str(args.port),
            "--seed", "102621586", "--java", str(JAVA), "--accept-eula", "--original", str(SERVER),
        )
    verify_overlay(lock, instance)
    jars = {path.name: sha256(path) for path in (instance / "mods").glob("*.jar")}
    expected = locked_jars(lock)
    if jars != expected:
        raise ValueError("Clean server JAR list differs from lock")
    config = settings(instance)
    if any(config.get(key) != value for key, value in {
        "server-ip": "127.0.0.1", "server-port": str(args.port),
        "online-mode": "true", "white-list": "true", "enforce-whitelist": "true",
    }.items()):
        raise ValueError("Clean server security or port configuration is incorrect")

    result = {
        "version": args.version,
        "distribution": "staging only",
        "zip_crc": "PASSED",
        "curseforge_manifest_structure": "PASSED",
        "client_curseforge_file_count": len(manifest["files"]),
        "override_install_and_repeat": "PASSED",
        "server_and_client_lock_match": "PASSED",
        "curseforge_client_import_and_launch": "BLOCKED",
        "client_blocker": "Windows Computer Use requires action-time installation confirmation for the CurseForge profile dependencies.",
        "clean_server_install": "PASSED",
        "clean_installed_server_lifecycle": "NOT TESTED",
        "exact_locked_jars_in_test_instance": len(jars),
        "server_instance": instance.relative_to(ROOT).as_posix(),
        "profile": profile.relative_to(ROOT).as_posix(),
        "artifacts": {path.relative_to(ROOT).as_posix(): sha256(path) for path in (client, server)},
        "verified_overlay_entries": sorted(lock["overlay_sha256"]),
        "verified_replacements": lock.get("replacements", []),
        "verified_quest_tutorial": lock.get("quest_tutorial", {}).get("installed_sha256", {}),
        "verified_xp_quest_tutorial": lock.get("xp_quest_tutorial", {}).get("installed_sha256", {}),
        "verified_quest_navigation": lock.get("quest_navigation", {}),
    }
    if recovery:
        result["neoforge_install_recovery"] = recovery
    evidence = ROOT / "reference" / "audits" / f"staged-{args.version}-package.json"
    with evidence.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(f"Verified both staged packages and installed {len(jars)} exact server JARs.")


if __name__ == "__main__":
    main()