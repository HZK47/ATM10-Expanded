"""Snapshot required catalog dependencies of the discovered NeoForge candidate files."""
import concurrent.futures
import json
from collections import defaultdict
from datetime import datetime, timezone

from discover_candidates import REF, get, normalized


def main():
    manifest = REF / "manifests"
    original = json.loads((manifest / "original_mods.json").read_text(encoding="utf-8"))
    candidates = json.loads((manifest / "candidate_mods.json").read_text(encoding="utf-8"))
    available = defaultdict(list)
    for artifact in original["artifacts"]:
        for mod in artifact["mods"]:
            if mod["name"]:
                available[normalized(mod["name"])].append({
                    "mod_id": mod["id"], "version": mod["version"], "jar": artifact["path"],
                })

    required_by = defaultdict(list)
    for entry in candidates["candidates"]:
        version = entry.get("candidate_file")
        if version is None:
            continue
        for dep in version["dependencies"]:
            if dep["dependency_type"] == "required":
                required_by[dep.get("project_id"), dep.get("version_id"), dep.get("file_name")].append({
                    "candidate": entry["name"], "candidate_number": entry["number"],
                    "candidate_version": version["id"],
                })

    project_ids = sorted({project for project, _, _ in required_by if project})
    version_ids = sorted({version for _, version, _ in required_by if version})
    exact_versions = {row["id"]: row for row in get("/versions", ids=json.dumps(version_ids))} if version_ids else {}
    project_ids = sorted(set(project_ids) | {row["project_id"] for row in exact_versions.values()})
    projects = {row["id"]: row for row in get("/projects", ids=json.dumps(project_ids))}
    filters = {"game_versions": '["1.21.1"]', "loaders": '["neoforge"]'}

    def releases(project_id):
        return project_id, get(f"/project/{project_id}/version", **filters)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        compatible = dict(pool.map(releases, sorted(projects)))

    rows = []
    for (project_id, version_id, file_name), consumers in sorted(required_by.items(), key=lambda row: tuple(x or "" for x in row[0])):
        exact_version = exact_versions.get(version_id)
        resolved_id = project_id or (exact_version or {}).get("project_id")
        project = projects.get(resolved_id)
        release_versions = sorted(
            (v for v in compatible.get(resolved_id, []) if v["version_type"] == "release"),
            key=lambda v: v["date_published"], reverse=True,
        )
        latest = release_versions[0] if release_versions else None
        rows.append({
            "project_id": resolved_id,
            "project": {field: project.get(field) for field in (
                "title", "slug", "project_type", "license", "client_side", "server_side", "source_url",
            )} if project else None,
            "required_by": consumers,
            "catalog_pin": {"version_id": version_id, "file_name": file_name},
            "exact_version": {field: exact_version[field] for field in (
                "id", "project_id", "version_number", "game_versions", "loaders",
            )} if exact_version else None,
            "compatible_releases": len(release_versions),
            "newest_compatible_release": {"id": latest["id"], "version": latest["version_number"]} if latest else None,
            "baseline_title_matches": available.get(normalized(project["title"]), []) if project else [],
        })
    evidence = {
        "source": "https://api.modrinth.com/v2",
        "checked_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "purpose": "Catalog metadata only. Validate embedded NeoForge dependency ranges, side, exact file license and integration before adding to the pack.",
        "compatible_game": "1.21.1",
        "compatible_loader": "neoforge",
        "projects_resolved": len(projects),
        "unresolved_project_ids": sorted(set(project_ids) - set(projects)),
        "unresolved_version_ids": sorted(set(version_ids) - set(exact_versions)),
        "dependency_rows": rows,
    }
    output = manifest / "candidate_dependency_projects.json"
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(evidence, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(f"Resolved {len(projects)} projects and {len(exact_versions)} exact version pins for {len(rows)} required dependency records.")


if __name__ == "__main__":
    main()
