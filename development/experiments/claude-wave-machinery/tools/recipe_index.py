"""Build a read-only recipe and registry index for the exact Integrated.205 mobility server package.

The index lists every JSON recipe and every item, block and fluid asset in the server JARs
pinned by the package's release-lock.json. It also covers the overlay data packs in the
server ZIP. It reads the upstream ATM10 server files under downloads/ and the cached
candidate JARs. Nothing is written outside the output directory.

Usage (from the workspace root):
    py -3.13 -B development/experiments/claude-wave-machinery/tools/recipe_index.py

KubeJS server scripts (JavaScript) are not evaluated. Their recipe IDs are only collected
from `.id("...")` calls so that a new recipe ID can be checked for collisions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
PACKAGE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.205-mobility.1/ATM10-Expanded-Server.zip"
PACKAGE_SHA256 = None  # filled from the receipt below
RECEIPT = ROOT / "reference/audits/integrated-development-candidate-205-mobility-1.json"
BASELINE_ROOT = ROOT / "downloads/ServerFiles-8.6"
CANDIDATE_CACHE = ROOT / "downloads/candidates"
OUTPUT = ROOT / "testing/claude-wave-machinery/recipe-index.json"
# Platform data from the existing installed Integrated.21 server profile (same Minecraft and NeoForge pins).
LIBRARIES = ROOT / "testing/release-server-0.1.0-dev.integrated.21/libraries"
NEOFORGE_UNIVERSAL = LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar"
VANILLA_DATA = LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-extra.jar"

RECIPE_PATH = re.compile(r"^data/([^/]+)/recipes?/(.+)\.json$")
ASSET_PATH = re.compile(r"^assets/([^/]+)/(?:models/item|items)/([^/]+)\.json$")
BLOCKSTATE_PATH = re.compile(r"^assets/([^/]+)/blockstates/([^/]+)\.json$")
TAG_PATH = re.compile(r"^data/([^/]+)/tags/(item|items|fluid|fluids|block|blocks)/(.+)\.json$")
KUBE_ID = re.compile(r"\.id\(\s*['\"]([a-z0-9_.\-]+:[a-z0-9_./\-]+)['\"]\s*\)")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def stacks(node, found: set[str], tags: set[str]) -> None:
    """Collect item or fluid IDs and tags anywhere in a recipe JSON value."""
    if isinstance(node, dict):
        for key in ("item", "id", "fluid"):
            value = node.get(key)
            if isinstance(value, str) and ":" in value:
                found.add(value)
        tag = node.get("tag")
        if isinstance(tag, str):
            tags.add(tag)
        for key, value in node.items():
            if key not in ("type",):
                stacks(value, found, tags)
    elif isinstance(node, list):
        for value in node:
            stacks(value, found, tags)


def summarize(recipe: dict) -> dict:
    results: set[str] = set()
    result_tags: set[str] = set()
    for key in ("result", "results", "output", "outputs", "itemOutput", "fluidOutput"):
        if key in recipe:
            stacks(recipe[key], results, result_tags)
    inputs: set[str] = set()
    input_tags: set[str] = set()
    for key, value in recipe.items():
        if key not in ("result", "results", "output", "outputs", "type", "itemOutput", "fluidOutput"):
            stacks(value, inputs, input_tags)
    return {"type": recipe.get("type"), "results": sorted(results), "inputs": sorted(inputs),
            "input_tags": sorted(input_tags)}


def index_archive(name: str, archive: zipfile.ZipFile, prefix: str, index: dict) -> None:
    for entry in archive.namelist():
        if not entry.startswith(prefix):
            continue
        path = entry[len(prefix):]
        match = RECIPE_PATH.match(path)
        if match:
            try:
                recipe = json.loads(archive.read(entry).decode("utf-8-sig"))
            except (ValueError, UnicodeDecodeError):
                continue
            if isinstance(recipe, dict):
                recipe_id = f"{match.group(1)}:{match.group(2)}"
                row = summarize(recipe)
                row["source"] = name
                index["recipes"].setdefault(recipe_id, []).append(row)
            continue
        match = ASSET_PATH.match(path)
        if match:
            index["items"].add(f"{match.group(1)}:{match.group(2)}")
            continue
        match = BLOCKSTATE_PATH.match(path)
        if match:
            index["blocks"].add(f"{match.group(1)}:{match.group(2)}")
            continue
        match = TAG_PATH.match(path)
        if match:
            kind = "item" if match.group(2).startswith("item") else ("fluid" if match.group(2).startswith("fluid") else "block")
            try:
                values = json.loads(archive.read(entry).decode("utf-8-sig")).get("values", [])
            except (ValueError, UnicodeDecodeError, AttributeError):
                values = []
            key = f"{kind}:{match.group(1)}:{match.group(3)}"
            members = index["tags"].setdefault(key, [])
            for value in values:
                members.append(value if isinstance(value, str) else value.get("id"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT)
    options = parser.parse_args()

    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    expected = receipt["archive_sha256"]["ATM10-Expanded-Server.zip"]
    actual = sha256_file(PACKAGE)
    if actual != expected:
        print(f"FAIL package hash {actual} != receipt {expected}")
        return 1
    index = {"package": str(PACKAGE.relative_to(ROOT)), "package_sha256": actual, "recipes": {}, "items": set(),
             "blocks": set(), "tags": {}, "kubejs_recipe_ids": [], "jars": [], "missing_jars": []}
    with zipfile.ZipFile(PACKAGE) as package:
        lock = json.loads(package.read("release-lock.json"))
        for row in lock["baseline_server_jars"]:
            jar = BASELINE_ROOT / row["path"]
            if not jar.exists() or jar.stat().st_size != row["bytes"]:
                index["missing_jars"].append(row["path"])
                continue
            with zipfile.ZipFile(jar) as archive:
                index_archive(row["path"], archive, "", index)
            index["jars"].append({"path": row["path"], "sha256": row["sha256"], "verified": "size"})
        for row in lock["additions"]:
            if not row.get("server", True):
                continue
            overlay_name = "overlay/mods/" + row["filename"]
            if overlay_name in package.namelist():
                import io
                with zipfile.ZipFile(io.BytesIO(package.read(overlay_name))) as archive:
                    index_archive(overlay_name, archive, "", index)
                index["jars"].append({"path": overlay_name, "sha256": row["sha256"], "verified": "packaged"})
                continue
            cached = CANDIDATE_CACHE / row["filename"]
            if cached.exists() and sha256_file(cached) == row["sha256"]:
                with zipfile.ZipFile(cached) as archive:
                    index_archive(str(cached.relative_to(ROOT)), archive, "", index)
                index["jars"].append({"path": str(cached.relative_to(ROOT)), "sha256": row["sha256"], "verified": "sha256"})
            else:
                index["missing_jars"].append(row["filename"])
        # Overlay data packs and KubeJS data shipped inside the package.
        for prefix in ("overlay/kubejs/", ):
            index_archive("package:" + prefix, package, prefix, index)
        for entry in package.namelist():
            match = re.match(r"^(overlay/config/openloader/packs/[^/]+/)", entry)
            if match and entry.endswith("pack.mcmeta"):
                index_archive("package:" + match.group(1), package, match.group(1), index)
            if entry.startswith("overlay/kubejs/server_scripts/") and entry.endswith(".js"):
                index["kubejs_recipe_ids"] += KUBE_ID.findall(package.read(entry).decode("utf-8", "replace"))
    # NeoForge common tags and vanilla data. The vanilla server JAR has no item assets, so every
    # minecraft: ID named by a vanilla recipe or tag is recorded as an item.
    for platform in (NEOFORGE_UNIVERSAL, VANILLA_DATA):
        with zipfile.ZipFile(platform) as archive:
            index_archive(str(platform.relative_to(ROOT)), archive, "", index)
        index["jars"].append({"path": str(platform.relative_to(ROOT)), "sha256": sha256_file(platform),
                              "verified": "platform"})
    for rows in index["recipes"].values():
        for row in rows:
            for value in row["results"] + row["inputs"]:
                if value.startswith("minecraft:"):
                    index["items"].add(value)
    for key, members in index["tags"].items():
        if key.startswith("item:"):
            index["items"].update(m for m in members if m and m.startswith("minecraft:"))
    kube = BASELINE_ROOT / "kubejs"
    for script in kube.rglob("*.js"):
        index["kubejs_recipe_ids"] += KUBE_ID.findall(script.read_text(encoding="utf-8", errors="replace"))
    for data in (kube / "data").rglob("*.json"):
        relative = "data/" + data.relative_to(kube / "data").as_posix()
        match = RECIPE_PATH.match(relative)
        if match:
            try:
                recipe = json.loads(data.read_text(encoding="utf-8-sig"))
            except ValueError:
                continue
            if isinstance(recipe, dict):
                row = summarize(recipe)
                row["source"] = "baseline:kubejs/" + relative
                index["recipes"].setdefault(f"{match.group(1)}:{match.group(2)}", []).append(row)

    index["items"] = sorted(index["items"])
    index["blocks"] = sorted(index["blocks"])
    index["kubejs_recipe_ids"] = sorted(set(index["kubejs_recipe_ids"]))
    options.output.parent.mkdir(parents=True, exist_ok=True)
    options.output.write_text(json.dumps(index, indent=1, sort_keys=True), encoding="utf-8")
    print(f"recipes={len(index['recipes'])} items={len(index['items'])} blocks={len(index['blocks'])} "
          f"tags={len(index['tags'])} jars={len(index['jars'])} missing={len(index['missing_jars'])}")
    if index["missing_jars"]:
        print("missing:", ", ".join(index["missing_jars"][:20]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
