"""Inventory exact ATM10 8.6 inputs without loading any mod classes."""
import hashlib
import io
import json
import re
import tomllib
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / "reference"
SERVER = ROOT / "downloads" / "ServerFiles-8.6.zip"
CLIENT = ROOT / "downloads" / "All-the-Mods-10-8.6.zip"
SOURCE = "https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/9620727"
CLIENT_SOURCE = "https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/9620701"
METADATA = ("META-INF/neoforge.mods.toml", "META-INF/mods.toml")
JARJAR = "META-INF/jarjar/metadata.json"
MOD_ID = re.compile(r"[a-z][a-z0-9_]{1,63}")
CHAPTER_PATH = "config/ftbquests/quests/chapters/"
SECTION = re.compile(r'^\t(quests|quest_links): \[$')
DIRECT_ID = re.compile(r'^\t{3}id: "([0-9A-Fa-f]{16})"\s*$')


def write_json(path, record):
    path = REFERENCE / path
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, indent=2, ensure_ascii=False, default=str)
        stream.write("\n")


def resolve_version(version, manifest):
    if version != "${file.jarVersion}":
        return version
    unfolded = re.sub(r"\r?\n ", "", manifest)
    match = re.search(r"^Implementation-Version: ([^\r\n]+)", unfolded, re.MULTILINE)
    return match[1] if match else None


def describe(content, archive_path, nesting=None, depth=0):
    with ZipFile(io.BytesIO(content)) as jar:
        names = frozenset(jar.namelist())
        metadata_file = next((key for key in METADATA if key in names), None)
        manifest_path = "META-INF/MANIFEST.MF"
        manifest = jar.read(manifest_path).decode("utf-8", errors="replace") if manifest_path in names else ""
        failures = []
        if metadata_file:
            try:
                metadata = tomllib.loads(jar.read(metadata_file).decode("utf-8-sig"))
            except (ValueError, UnicodeError) as error:
                failures.append(f"{metadata_file}: {error}")
                metadata = {}
        else:
            metadata = {}
        dependencies = metadata.get("dependencies", {})
        if not isinstance(dependencies, dict):
            failures.append("Nonstandard dependencies table; see the original metadata")
            dependencies = {}
        entries = []
        for record in metadata.get("mods", []):
            declared_id = record.get("modId")
            entries.append({
                "id": declared_id,
                "name": record.get("displayName"),
                "version": resolve_version(record.get("version"), manifest),
                "version_declaration": record.get("version"),
                "license_declaration": record.get("license", metadata.get("license")),
                "maintainer_declaration": record.get("authors"),
                "display_url": record.get("displayURL") or record.get("modUrl"),
                "issue_tracker": metadata.get("issueTrackerURL"),
                "display_test": record.get("displayTest", metadata.get("displayTest")),
                "declared_dependencies": dependencies.get(declared_id, []),
                "side_evidence": "Included in the upstream dedicated server ZIP; full client/server classification remains open.",
            })

        license_files = sorted(
            name for name in names if re.search(r"(^|/)(license|licence|copying|notice)([._-]|$)", name, re.I)
        )
        data_types = Counter(
            fragments[2] for name in names if not name.endswith("/")
            and len(fragments := name.split("/")) >= 4 and fragments[0] == "data"
        )
        record = {
            "path": archive_path, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
            "source_ref": SOURCE, "metadata_file": metadata_file, "mod_loader": metadata.get("modLoader"),
            "loader_version": metadata.get("loaderVersion"), "mods": entries, "license_files": license_files,
            "data_entry_counts": dict(sorted(data_types.items())), "metadata_errors": failures,
        }
        if nesting is not None:
            record["embedding"] = nesting
        children = []
        if JARJAR in names:
            try:
                embedded = json.loads(jar.read(JARJAR)).get("jars", [])
            except (ValueError, UnicodeError) as error:
                failures.append(f"{JARJAR}: {error}")
                embedded = []
            for child in embedded:
                child_path = child["path"]
                if child_path not in names or depth >= 3:
                    failures.append(f"Nested artifact not inspected: {child_path}")
                    continue
                children.extend(describe(jar.read(child_path), f"{archive_path}!/{child_path}", child, depth + 1))
        return [record, *children]


def inspect_chapter(chapter):
    ids = defaultdict(list)
    section = None
    for line in chapter.splitlines():
        if match := SECTION.fullmatch(line):
            section = match[1]
        elif line == "\t]":
            section = None
        elif section and (match := DIRECT_ID.fullmatch(line)):
            ids[section].append(match[1])
    return dict(ids)


def main():
    artifacts = []
    server_data = []
    chapters = {}
    with ZipFile(SERVER) as archive:
        for member in sorted(archive.infolist(), key=lambda member: member.filename.lower()):
            if member.is_dir():
                continue
            path = PurePosixPath(member.filename)
            if path.parts[0] == "mods" and path.suffix == ".jar":
                artifacts.extend(describe(archive.read(member), member.filename))
                continue
            server_data.append({"path": member.filename, "bytes": member.file_size, "crc32": f"{member.CRC:08x}"})
            if member.filename.startswith(CHAPTER_PATH) and path.suffix == ".snbt":
                chapters[path.name] = inspect_chapter(archive.read(member).decode("utf-8-sig"))

    with ZipFile(CLIENT) as archive:
        upstream = json.loads(archive.read("manifest.json"))
        client = {
            "source_ref": CLIENT_SOURCE,
            "manifest": upstream,
            "client_artifacts_observed": False,
            "override_files": [
                {"path": member.filename, "bytes": member.file_size, "crc32": f"{member.CRC:08x}"}
                for member in archive.infolist() if not member.is_dir() and member.filename != "manifest.json"
            ],
        }

    mods = defaultdict(list)
    declared_dependencies = []
    for artifact in artifacts:
        for mod in artifact["mods"]:
            mod_id = mod["id"]
            if mod_id and MOD_ID.fullmatch(mod_id):
                mods[mod_id].append({
                    **mod, "artifact": artifact["path"], "artifact_sha256": artifact["sha256"],
                    "source_ref": artifact["source_ref"],
                })
            for dependency in mod["declared_dependencies"]:
                declared_dependencies.append({"from": mod_id, "artifact": artifact["path"], **dependency})
    direct = [artifact for artifact in artifacts if "embedding" not in artifact]
    embedded = [artifact for artifact in artifacts if "embedding" in artifact]
    write_json("manifests/original_mods.json", {
        "server_source_ref": SOURCE, "server_top_level_jars": len(direct),
        "embedded_artifact_declarations": len(embedded), "unique_declared_server_mod_ids": len(mods),
        "artifacts": artifacts, "client": client,
    })
    write_json("manifests/dependencies.json", {
        "scope": "Baseline exact JAR declarations. Runtime resolver selected variants are a separate check.",
        "direct_dependencies": declared_dependencies,
        "embedded_dependencies": [
            {"artifact": artifact["path"], "sha256": artifact["sha256"], **artifact["embedding"]}
            for artifact in embedded
        ],
    })
    write_json("manifests/mods.lock.json", {
        "scope": "Upstream ATM10 8.6 baseline",
        "minecraft": upstream["minecraft"]["version"], "neoforge": "21.1.266",
        "client_curseforge_references": upstream["files"],
        "server_mods": [
            {"path": artifact["path"], "bytes": artifact["bytes"], "sha256": artifact["sha256"]}
            for artifact in direct
        ],
    })
    write_json("audits/baseline_data.json", {"server_non_mod_files": server_data})
    quest_ids = [quest_id.upper() for chapter in chapters.values() for quest_id in chapter.get("quests", [])]
    write_json("audits/baseline_quests.json", {
        "basis": "Direct ID fields in original FTB Quests chapter quests and quest_links arrays. Runtime validation pending.",
        "chapters": len(chapters), "quest_nodes": len(quest_ids), "unique_quest_ids": len(set(quest_ids)),
        "link_entries_with_ids": sum(len(chapter.get("quest_links", [])) for chapter in chapters.values()),
        "chapter_ids": chapters,
    })
    for mod_id, providers in sorted(mods.items()):
        write_json(Path("mods") / f"{mod_id}.json", {
            "id": mod_id, "evidence_level": "VERIFIED_STATIC", "providers": providers,
            "review_scope": "Artifact metadata and declared dependencies. Implementation and runtime tests are separate.",
        })

    errored = sum(bool(record["metadata_errors"]) for record in artifacts)
    print(f"Baseline: {len(direct)} mod JARs, {len(embedded)} embedded declarations, {len(mods)} unique declared mod IDs")
    print(f"Client: {len(upstream['files'])} exact CurseForge file references, JARs not installed here")
    print(f"Quests: {len(chapters)} chapters, {len(quest_ids)} direct quest nodes and {len(set(quest_ids))} unique IDs")
    print(f"Metadata artifacts requiring manual inspection: {errored}")


if __name__ == "__main__":
    main()
