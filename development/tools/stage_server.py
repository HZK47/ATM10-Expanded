"""Prepare a fresh test server using the locked baseline and project-owned overlay."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "downloads" / "ServerFiles-8.6.zip"
SOURCE_SHA256 = "394e4b385e9e255eb031b2b9777235fea712360f8fe20965f1a85c754963c894"
BASELINE = ROOT / "testing" / "baseline-8.6"
OVERLAY = ROOT / "development" / "server-overlay"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--mod", action="append", default=[])
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-[a-z0-9-]+", args.name) or not 1024 <= args.port <= 65535:
        parser.error("Use an expanded-* test name and a nonprivileged local port")
    testing = ROOT / "testing"
    if testing.resolve(strict=True) != testing:
        parser.error("Testing must remain within the project workspace")
    instance = testing / args.name
    if instance.exists():
        parser.error("Use a fresh test instance")
    if sha256(SOURCE) != SOURCE_SHA256:
        raise ValueError("Original server ZIP does not match the locked baseline")
    loader = BASELINE / "libraries" / "net" / "neoforged" / "neoforge" / "21.1.266" / "win_args.txt"
    if not loader.is_file():
        raise FileNotFoundError("Install and verify the baseline NeoForge runtime first")

    extras = []
    for mod_id in args.mod:
        if not re.fullmatch(r"[a-z][a-z0-9_]+", mod_id):
            parser.error(f"Invalid mod ID: {mod_id}")
        ref = json.loads((ROOT / "reference" / "mods" / f"{mod_id}.json").read_text(encoding="utf-8"))
        artifact = ROOT / ref["path"]
        if artifact.parent != ROOT / "downloads" / "candidates" or sha256(artifact) != ref["sha256"]:
            raise ValueError(f"Invalid or unverified local candidate: {artifact}")
        extras.append(artifact)

    with ZipFile(SOURCE) as archive:
        archive.extractall(instance)
    shutil.copytree(BASELINE / "libraries", instance / "libraries")
    for path in OVERLAY.rglob("*"):
        if path.is_file():
            target = instance / path.relative_to(OVERLAY)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    for artifact in extras:
        target = instance / "mods" / artifact.name
        if target.exists():
            raise FileExistsError(f"Candidate would replace a baseline mod: {target.name}")
        shutil.copy2(artifact, target)
    shutil.copy2(BASELINE / "eula.txt", instance / "eula.txt")
    (instance / "whitelist.json").write_text("[]\n", encoding="utf-8")
    (instance / "tmp").mkdir()
    settings = {
        "server-ip": "127.0.0.1", "server-port": args.port, "online-mode": "true", "white-list": "true",
        "enforce-whitelist": "true", "enable-rcon": "false", "enable-query": "false", "max-players": 6,
        "view-distance": 8, "simulation-distance": 5, "allow-flight": "true", "max-tick-time": 180000,
        "level-name": "baseline-world", "level-seed": 8621266, "motd": f"ATM10 {args.name} local test",
    }
    (instance / "server.properties").write_text(
        "".join(f"{key}={value}\n" for key, value in settings.items()), encoding="utf-8"
    )
    print(f"Staged {instance} with {len(extras)} extra JARs and the project server overlay")


if __name__ == "__main__":
    main()
