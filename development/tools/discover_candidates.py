"""Resolve approved candidate names using the public Modrinth API."""
import concurrent.futures
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "reference"
API = "https://api.modrinth.com/v2"
HEADERS = {"User-Agent": "ATM10-Expanded/1.0 (private Windows pack compatibility audit)"}


def normalized(name):
    return re.sub(r"[^a-z0-9]", "", name.casefold())


def get(route, **params):
    query = urllib.parse.urlencode(params)
    url = API + route + ("?" + query if query else "")
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=12) as response:
        return json.load(response)


def candidate_matches(entry, installed):
    name = entry["name"]
    matches = installed.get(normalized(name), [])
    if matches:
        return {"number": entry["number"], "name": name, "baseline_matches": matches}
    result = {"number": entry["number"], "name": name}
    try:
        facets = [["project_type:datapack"]] if entry.get("kind") == "datapack" else [["project_type:mod"]]
        response = get("/search", query=name, limit=8, facets=json.dumps(facets))
        hits = response["hits"]
        result["search_results"] = [
            {key: hit[key] for key in ("project_id", "slug", "title", "author", "latest_version", "project_type")}
            for hit in hits
        ]
        exact = [hit for hit in hits if normalized(hit["title"]) == normalized(name)]
        if len(exact) != 1:
            result["identity_status"] = "NO_UNIQUE_EXACT_TITLE"
            return result
        identity = exact[0]
        project = get(f"/project/{identity['project_id']}")
        result["identity_status"] = "EXACT_TITLE_MATCH_REVIEW_SOURCE"
        result["project"] = {
            "id": project["id"], "slug": project["slug"], "title": project["title"],
            "license": project["license"], "client_side": project["client_side"],
            "server_side": project["server_side"], "source_url": project.get("source_url"),
        }
        filters = {"game_versions": '["1.21.1"]'}
        if entry.get("kind") != "datapack":
            filters["loaders"] = '["neoforge"]'
        versions = get(f"/project/{project['id']}/version", **filters)
        releases = [version for version in versions if version["version_type"] == "release"]
        result["compatible_version_count"] = len(versions)
        result["compatible_release_count"] = len(releases)
        if releases:
            latest = max(releases, key=lambda release: release["date_published"])
            result["candidate_file"] = {
                key: latest[key]
                for key in ("id", "version_number", "game_versions", "loaders", "dependencies", "files")
            }
    except (urllib.error.URLError, TimeoutError, ValueError) as error:
        result["identity_status"] = "LOOKUP_ERROR"
        result["error"] = str(error)
    return result


def main():
    output = REF / "manifests" / "candidate_mods.json"
    if output.exists():
        raise FileExistsError(f"Existing candidate evidence: {output}")
    original = json.loads((REF / "manifests" / "original_mods.json").read_text(encoding="utf-8"))
    installed = {}
    for artifact in original["artifacts"]:
        for mod in artifact["mods"]:
            if mod["name"]:
                installed.setdefault(normalized(mod["name"]), []).append({
                    "mod_id": mod["id"], "version": mod["version"], "artifact": artifact["path"],
                    "sha256": artifact["sha256"], "license_declaration": mod["license_declaration"],
                })
    status = json.loads((REF / "MOD_STATUS.json").read_text(encoding="utf-8"))
    entries = [*status["candidates"], {"number": 58, "name": "Extra Data Models", "kind": "datapack"}]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as worker:
        results = list(worker.map(lambda entry: candidate_matches(entry, installed), entries))
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump({"source": API, "purpose": "Discovery evidence. Confirm author and exact release before acquisition.", "candidates": results},
                  stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    for record in results:
        status = record.get("identity_status", "INSTALLED_METADATA_MATCH")
        release = record.get("candidate_file", {}).get("version_number")
        slug = record.get("project", {}).get("slug")
        print(f"{record['number']:02} {record['name']}: {status}" + (f" [{slug}, {release}]" if slug else ""))


if __name__ == "__main__":
    main()
