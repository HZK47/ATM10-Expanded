"""Install and operate an offline-delivered ATM10 Expanded package on Windows."""
import argparse
import hashlib
import json
import msvcrt
import os
import re
import shutil
import socket
import subprocess
from datetime import datetime
from io import BytesIO
from pathlib import Path, PurePosixPath
from tempfile import NamedTemporaryFile
from urllib.parse import urlparse
from zipfile import ZipFile

PACKAGE = Path(__file__).resolve().parent
DEFAULT_ROOT = Path(r"C:\ATM10-Expanded")
LOADER_ARGS = "libraries/net/neoforged/neoforge/21.1.266/win_args.txt"
PROTECTED_SETTINGS = {
    "server-ip": "127.0.0.1", "online-mode": "true", "white-list": "true",
    "enforce-whitelist": "true", "enable-rcon": "false", "enable-query": "false",
    "max-players": "6",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def assert_digest(path, expected):
    if digest(path) != expected:
        raise ValueError(f"SHA-256 mismatch: {path}")


def project_path(root, path):
    path = path.resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError(f"Expected a path inside {root}: {path}")
    return path


def safe_member(name):
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or ".." in path.parts or "\\" in name or ":" in name:
        raise ValueError(f"Unsafe archive member: {name}")
    return Path(*path.parts)


def package_overlay(lock):
    for relative, checksum in lock["overlay_sha256"].items():
        source = PACKAGE / "overlay" / safe_member(relative)
        assert_digest(source, checksum)
        yield relative, source


def generated_hnn_overlay(lock, original):
    if not lock.get("replacements"):
        return {}
    from preserve_hnn_mimic import PACK_NAME, mimic_overlay_from_jar

    replacement, = lock["replacements"]
    if replacement["mod_id"] != "hostilenetworks":
        raise ValueError("Unexpected local overlay source")
    assert_digest(original, lock["upstream"]["server_sha256"])
    with ZipFile(original) as archive:
        packed = mimic_overlay_from_jar(archive.read(f"mods/{replacement['baseline_filename']}"))
    expected = replacement["preservation_overlay_sha256"]
    if {name: hashlib.sha256(data).hexdigest() for name, data in packed.items()} != expected:
        raise ValueError("Generated mimic overlay differs from the release lock")
    return {f"config/openloader/packs/{PACK_NAME}/{name}": data for name, data in packed.items()}


def quest_tutorial_overlay(lock, archive, prefix=""):
    generated = {}
    if tutorial := lock.get("quest_tutorial"):
        from render_hnn_quest_tutorial import CHAPTER, LANG, TUTORIAL_ASSET, render_tutorial
        generated[LANG] = render_quest(tutorial, archive, prefix, LANG, CHAPTER, TUTORIAL_ASSET, render_tutorial)
    if tutorial := lock.get("xp_quest_tutorial"):
        from render_router_xp_tutorial import ASSET, CHAPTER, LANG, render_tutorial
        generated[LANG] = render_quest(tutorial, archive, prefix, LANG, CHAPTER, ASSET, render_tutorial)
    return generated


def render_quest(tutorial, archive, prefix, lang, chapter, asset, renderer):
    for name, checksum in tutorial["package_sha256"].items():
        assert_digest(PACKAGE / safe_member(name), checksum)
    original = archive.read(prefix + lang)
    if hashlib.sha256(original).hexdigest() != tutorial["source_sha256"]:
        raise ValueError("Quest translation source differs from the lock")
    split = renderer(original, archive.read(prefix + chapter), (PACKAGE / asset).read_bytes())
    if {lang: hashlib.sha256(split).hexdigest()} != tutorial["installed_sha256"]:
        raise ValueError("Generated quest translation differs from the lock")
    return split


def navigation_group_overlay(lock, archive, prefix=""):
    navigation = lock.get("quest_navigation")
    if navigation is None:
        return {}
    for name, checksum in navigation["package_sha256"].items():
        assert_digest(PACKAGE / safe_member(name), checksum)
    from navigation_groups import GROUPS, append_group

    original = archive.read(prefix + GROUPS)
    if hashlib.sha256(original).hexdigest() != navigation["original_groups_sha256"]:
        raise ValueError("The original quest groups differ from the release lock")
    groups = append_group(original, navigation["group"])
    if hashlib.sha256(groups).hexdigest() != navigation["installed_groups_sha256"]:
        raise ValueError("The generated quest groups differ from the release lock")
    return {GROUPS: groups}


def install_mods(lock, root, instance, side):
    cache = project_path(root, root / "downloads" / "candidates")
    mods = project_path(instance, instance / "mods")
    mods.mkdir(exist_ok=True)
    replacements = lock.get("replacements", [])
    retired = []
    for row in replacements:
        old_name = row["baseline_filename"]
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+\.jar", old_name) or old_name == row["filename"]:
            raise ValueError("Invalid baseline replacement filename")
        old_path = project_path(mods, mods / old_name)
        if side == "client":
            if old_path.exists():
                raise ValueError("Install the upgraded CurseForge manifest in a fresh client profile")
        else:
            assert_digest(old_path, row["baseline_sha256"])
            retired.append(old_path)
    for mod in (*lock["additions"], *replacements):
        if not mod[side]:
            continue
        filename = mod["filename"]
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+\.jar", filename):
            raise ValueError("Invalid pinned mod filename")
        target = project_path(mods, mods / filename)
        if mod.get("bundled"):
            relative = f"mods/{filename}"
            if not (mod["client"] and mod["server"]) or lock["overlay_sha256"].get(relative) != mod["sha256"]:
                raise ValueError(f"Bundled mod is missing its exact shared overlay lock: {filename}")
            assert_digest(PACKAGE / "overlay" / safe_member(relative), mod["sha256"])
            continue
        if target.exists():
            assert_digest(target, mod["sha256"])
            continue
        cache.mkdir(parents=True, exist_ok=True)
        cached = cache / filename
        if not cached.exists():
            url = urlparse(mod["source"])
            expected_prefix = f"/data/{mod['project_id']}/versions/{mod['release_id']}/"
            if url.scheme != "https" or url.netloc != "cdn.modrinth.com" or not url.path.startswith(expected_prefix):
                raise ValueError(f"Unexpected publisher file location: {filename}")
            with NamedTemporaryFile(dir=cache, prefix=".download-", delete=False) as stream:
                temporary = Path(stream.name)
            try:
                curl = Path(os.environ["SystemRoot"]) / "System32" / "curl.exe"
                subprocess.run(
                    [str(curl), "--fail", "--silent", "--show-error", "--location", "--max-redirs", "1",
                     "--proto", "=https", "--proto-redir", "=https", "--max-time", "90",
                     "--output", str(temporary), mod["source"]],
                    check=True,
                )
                assert_digest(temporary, mod["sha256"])
                temporary.rename(cached)
            finally:
                temporary.unlink(missing_ok=True)
        assert_digest(cached, mod["sha256"])
        with cached.open("rb") as source, target.open("xb") as destination:
            shutil.copyfileobj(source, destination)
    for path in retired:
        path.unlink()


def java21(supplied):
    java = supplied or shutil.which("java.exe")
    if not java and os.environ.get("JAVA_HOME"):
        java = Path(os.environ["JAVA_HOME"]) / "bin" / "java.exe"
    if not java:
        raise ValueError("Pass the full path to Java 21 with --java.")
    java = Path(java).resolve(strict=True)
    info = subprocess.run([str(java), "--version"], capture_output=True, text=True, check=True)
    if not re.match(r"^(openjdk|java) 21(?:[.\s]|$)", info.stdout):
        raise ValueError(f"Expected Java 21: {java}")
    return java


def install_server(args, lock, root, instance):
    if instance.exists() and any(instance.iterdir()):
        raise ValueError(f"Use an empty server instance and preserve previous worlds: {instance}")
    java = java21(args.java)
    assert_digest(args.original, lock["upstream"]["server_sha256"])
    overlay = list(package_overlay(lock))
    generated = generated_hnn_overlay(lock, args.original)
    with ZipFile(args.original) as archive:
        quests = {**quest_tutorial_overlay(lock, archive), **navigation_group_overlay(lock, archive)}
        generated.update(quests)
        members = [item for item in archive.infolist() if item.filename not in quests]
        for member in members:
            safe_member(member.filename)
        instance.mkdir(parents=True, exist_ok=True)
        archive.extractall(instance, members)
    for relative, source in overlay:
        destination = project_path(instance, instance / safe_member(relative))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as stream, destination.open("xb") as output:
            shutil.copyfileobj(stream, output)
    for relative, payload in generated.items():
        destination = project_path(instance, instance / safe_member(relative))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as output:
            output.write(payload)
    install_mods(lock, root, instance, "server")
    installer = instance / "neoforge-21.1.266-installer.jar"
    assert_digest(installer, lock["upstream"]["neo_installer_sha256"])
    settings = {
        **PROTECTED_SETTINGS, "server-port": args.port, "view-distance": 8, "simulation-distance": 5,
        "allow-flight": "true", "max-tick-time": 180000, "level-name": "baseline-world", "motd": "ATM10 Expanded",
    }
    if args.seed is not None:
        settings["level-seed"] = args.seed
    (instance / "server.properties").write_text(
        "".join(f"{key}={value}\n" for key, value in settings.items()), encoding="ascii", newline="\n",
    )
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "eula.txt").write_text(f"eula={str(args.accept_eula).lower()}\n", encoding="ascii")
    (instance / "tmp").mkdir()
    log = instance / "install.stdout.log"
    with log.open("xb") as output:
        result = subprocess.run(
            [str(java), "-Djava.io.tmpdir=tmp", "-jar", str(installer), "--installServer"],
            cwd=instance, stdout=output, stderr=subprocess.STDOUT, timeout=420,
        )
    if result.returncode != 0 or not (instance / LOADER_ARGS).is_file():
        raise RuntimeError(f"NeoForge installation failed. See {log}")
    shutil.copyfile(PACKAGE / "release-lock.json", instance / "release-lock.json")
    print(f"Installed {lock['version']} at {instance}")


def apply_client(args, lock, root):
    assert_digest(args.original, lock["upstream"]["client_sha256"])
    profile = args.profile.resolve(strict=True)
    overlay = dict(package_overlay(lock))
    generated = generated_hnn_overlay(lock, root / "downloads/ServerFiles-8.6.zip")
    with ZipFile(args.original) as archive:
        generated.update(quest_tutorial_overlay(lock, archive, "overrides/"))
        generated.update(navigation_group_overlay(lock, archive, "overrides/"))

        def open_source(source):
            if isinstance(source, bytes):
                return BytesIO(source)
            if isinstance(source, Path):
                return source.open("rb")
            return archive.open(source)

        sources = {
            member.filename.removeprefix("overrides/"): member
            for member in archive.infolist()
            if member.filename.startswith("overrides/") and not member.is_dir()
        }
        sources.update(overlay)
        sources.update(generated)
        plan = []
        for relative, source in sources.items():
            destination = project_path(profile, profile / safe_member(relative))
            if destination.exists():
                with open_source(source) as stream:
                    expected = hashlib.file_digest(stream, "sha256").hexdigest()
                assert_digest(destination, expected)
            else:
                plan.append((destination, source))
        install_mods(lock, root, profile, "client")
        for destination, source in plan:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with open_source(source) as stream:
                with destination.open("xb") as output:
                    shutil.copyfileobj(stream, output)
    print(f"Applied original overrides and project supplements to {profile}")


def get_settings(instance):
    config = {}
    properties = (instance / "server.properties").read_text(encoding="utf-8").splitlines()
    for number, line in enumerate(properties, start=1):
        if not line or line.startswith(("#", "!")):
            continue
        if not re.fullmatch(r"[A-Za-z0-9_.-]+=.*", line):
            raise ValueError(f"Unsupported property syntax at line {number}")
        key, value = line.split("=", 1)
        if key in config:
            raise ValueError(f"Duplicate server property: {key}")
        config[key] = value
    for key, value in PROTECTED_SETTINGS.items():
        if config.get(key) != value:
            raise ValueError(f"Expected private server setting {key}={value}")
    return config


def start_server(args, instance):
    get_settings(instance)
    if (instance / "eula.txt").read_text(encoding="ascii").strip() != "eula=true":
        raise ValueError("The authorized owner must accept the applicable EULA before startup.")
    if not (instance / "release-lock.json").is_file():
        raise ValueError("Install the package before startup.")
    command = [str(java21(args.java)), "-Djava.io.tmpdir=tmp", "@user_jvm_args.txt", f"@{LOADER_ARGS}", "nogui"]
    return subprocess.run(command, cwd=instance).returncode


def status(instance):
    port = int(get_settings(instance)["server-port"])
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=2):
            print(f"Loopback port {port} is reachable. Use list in the server console to inspect its players.")
    except OSError:
        print(f"Loopback port {port} is closed.")
    log = instance / "logs" / "latest.log"
    if log.is_file():
        with log.open(encoding="utf-8", errors="replace") as stream:
            last = [line.rstrip() for line in stream if "Done (" in line or "All dimensions are saved" in line]
        if last:
            print(f"Last relevant server log entry: {last[-1]}")


def backup(root, instance):
    world_name = get_settings(instance)["level-name"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", world_name):
        raise ValueError("Expected a plain world directory name")
    world = project_path(instance, instance / world_name)
    level = world / "level.dat"
    if not level.is_file():
        raise ValueError("Saved level.dat is missing")
    with (world / "session.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError("Stop the server gracefully before backing up its world.") from exc
        try:
            backup_dir = project_path(root, root / "backups" / datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
            backup_dir.mkdir(parents=True)
            shutil.copytree(world, backup_dir / world_name, ignore=shutil.ignore_patterns("session.lock"))
            for relative in ("config", "server.properties", "whitelist.json", "release-lock.json"):
                source = instance / relative
                if source.is_dir():
                    shutil.copytree(source, backup_dir / relative)
                elif source.is_file():
                    shutil.copyfile(source, backup_dir / relative)
            assert_digest(backup_dir / world_name / "level.dat", digest(level))
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
    print(f"Backup verified: {backup_dir}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("install-server", "start-server", "status", "backup", "apply-client"):
        config = sub.add_parser(action)
        config.add_argument("--root", type=Path, default=DEFAULT_ROOT)
        if action != "apply-client":
            config.add_argument("--instance", type=Path)
        if action in ("install-server", "start-server"):
            config.add_argument("--java", type=Path)
        if action in ("install-server", "apply-client"):
            config.add_argument("--original", type=Path, required=True)
        if action == "install-server":
            config.add_argument("--accept-eula", action="store_true")
            config.add_argument("--port", type=int, default=25565, metavar="PORT")
            config.add_argument("--seed", type=int)
        if action == "apply-client":
            config.add_argument("--profile", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "install-server" and not 1024 <= args.port <= 65535:
        parser.error("Choose an unprivileged port between 1024 and 65535.")
    root = args.root.resolve(strict=True)
    lock = json.loads((PACKAGE / "release-lock.json").read_text(encoding="utf-8"))
    if args.action == "apply-client":
        apply_client(args, lock, root)
        return 0
    instance = project_path(root, args.instance or root / "server" / "runtime")
    if args.action == "install-server":
        install_server(args, lock, root, instance)
    elif args.action == "start-server":
        return start_server(args, instance)
    elif args.action == "status":
        status(instance)
    else:
        backup(root, instance)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error
