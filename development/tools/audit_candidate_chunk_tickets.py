"""Read exact installed JAR candidates from a locked ATM10 server package and inventory ticket references."""
import argparse
from collections import Counter
import hashlib
import io
import json
import re
import ntpath
from runpy import run_path
from zipfile import ZipFile

from audit_chunk_tickets import scan_archive
from build_release import JAR_FILENAME, PACKAGING, ROOT, SERVER, locked_jars, sha256


def pinned_jar(candidate, original, filename, checksum, lock_row=None):
    original_member = f"mods/{filename}"
    bundled_member = f"overlay/{original_member}"
    if bundled_member in candidate.NameToInfo:
        return candidate.read(bundled_member), "candidate overlay"
    if original_member in original.NameToInfo:
        payload = original.read(original_member)
        if hashlib.sha256(payload).hexdigest() == checksum:
            return payload, "original server archive"
    if lock_row is not None and lock_row.get("distribution") == "modrinth-supplement":
        runtime = run_path(str(PACKAGING / "pack_runtime.py"))
        runtime["validate_modrinth_supplement"](lock_row)
        cached, workspace = runtime["modrinth_supplement_paths"](ROOT, lock_row)
        selected = cached if cached.is_file() else workspace
        if selected is None:
            return None, "publisher cache and workspace artifact missing"
        runtime["assert_publisher_digest"](selected, lock_row)
        label = "workspace publisher cache" if selected == cached else "locked workspace artifact"
        return selected.read_bytes(), label
    cache_filename = lock_row.get("cache_filename", filename) if lock_row is not None else filename
    if not JAR_FILENAME.fullmatch(cache_filename):
        raise ValueError(f"Invalid publisher cache name: {cache_filename}")
    cache = ROOT / "downloads/candidates" / cache_filename
    if not cache.is_file():
        return None, "publisher cache missing"
    if cache.resolve(strict=True) != cache:
        raise ValueError(f"Linked publisher cache entry: {cache_filename}")
    return cache.read_bytes(), "workspace publisher cache"


def audit_candidate(version):
    directory = ROOT / "testing/packaged-candidates" / version
    package_path = directory / "ATM10-Expanded-Server.zip"
    if package_path.resolve(strict=True) != package_path:
        raise ValueError("Use an ordinary local development archive")
    with ZipFile(package_path) as package, ZipFile(SERVER) as original:
        lock = json.loads(package.read("release-lock.json"))
        if lock["version"] != version or sha256(SERVER) != lock["upstream"]["server_sha256"]:
            raise ValueError("Use the exact candidate and original named by the lock")
        required = locked_jars(lock)
        additions = {
            row["filename"]: row
            for row in (*lock["additions"], *lock.get("replacements", ())) if row["server"]
        }
        references = []
        missing = []
        sources = Counter()
        totals = Counter()
        for filename, checksum in sorted(required.items()):
            if (ntpath.basename(filename) != filename or ntpath.isreserved(filename)
                    or not filename.casefold().endswith(".jar")):
                raise ValueError(f"Invalid candidate JAR name: {filename}")
            payload, source = pinned_jar(package, original, filename, checksum, additions.get(filename))
            if payload is None:
                missing.append({"filename": filename, "sha256": checksum, "reason": source})
                continue
            if hashlib.sha256(payload).hexdigest() != checksum:
                raise ValueError(f"The selected JAR differs from its lock: {filename}")
            totals["root_jars_scanned"] += 1
            sources[source] += 1
            with ZipFile(io.BytesIO(payload)) as jar:
                scan_archive(jar, filename, references, totals)

    counts = Counter(row["artifact"].split("!/", 1)[0] for row in references)
    return {
        "status": "PARTIAL STATIC CANDIDATE INVENTORY" if missing else "STATIC CANDIDATE INVENTORY",
        "version": version,
        "candidate_sha256": sha256(package_path),
        "scope": "Named ticket API constant-pool references from exactly hash-pinned server JARs.",
        "open_scope": "References do not establish actual ticket lifecycle, configuration, runtime footprint or provider ownership.",
        "locked_server_jars": len(required),
        "counts": dict(totals),
        "jar_sources": dict(sorted(sources.items())),
        "unavailable_jars": missing,
        "artifacts_with_references": dict(sorted(counts.items())),
        "references": sorted(references, key=lambda row: (row["artifact"], row["class"], row["owner"],
                                                        row["method"], row["descriptor"])),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    args = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+-dev\.[a-z0-9.-]+", args.version):
        parser.error("Use an exact development release version")
    document = audit_candidate(args.version)
    path = ROOT / "reference/audits" / f"chunk-ticket-references-{args.version}.json"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(document, stream, indent=2)
        stream.write("\n")
    print(f"Scanned {document['counts'].get('root_jars_scanned', 0)} of {document['locked_server_jars']} locked JARs.")
    print(f"{len(document['artifacts_with_references'])} providers have traced references. Report: {path}")
    if document["unavailable_jars"]:
        parser.exit(1, "Some locked JARs were unavailable. See the inventory for exact missing files.\n")


if __name__ == "__main__":
    main()
