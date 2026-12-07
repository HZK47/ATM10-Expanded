"""Acquire reviewed candidate files from their pinned official releases."""
import argparse
import hashlib
import json
import re
import tomllib
import urllib.parse
import urllib.request
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "reference"
REVIEWED = {
    27: ("rVUtrHuM", "XmobtMNK", "spears"),
    32: ("bK3Ubu9p", "nS0Yahr5", "simplyswords"),
    54: ("wvMc8AJt", "XMHRtEIk", "lightmanscurrency"),
}
HEADERS = {"User-Agent": "ATM10-Expanded/1.0 (private Windows pack verification)"}


def acquire(entry, identity):
    project_id, version_id, mod_id = identity
    release = entry["candidate_file"]
    if (entry["project"]["id"], release["id"]) != (project_id, version_id):
        raise ValueError("Catalog evidence differs from the reviewed release")
    if "1.21.1" not in release["game_versions"] or "neoforge" not in release["loaders"]:
        raise ValueError("The reviewed release lacks the required game and loader")
    artifact, = [file for file in release["files"] if file["primary"]]
    filename = artifact["filename"]
    if not re.fullmatch(r"[A-Za-z0-9_.+\-]+\.jar", filename):
        raise ValueError(f"Unexpected artifact filename: {filename}")
    expected_url = ("https://cdn.modrinth.com/data/" + project_id + "/versions/" + version_id + "/"
                    + urllib.parse.quote(filename))
    if urllib.parse.unquote(artifact["url"]) != urllib.parse.unquote(expected_url):
        raise ValueError("Unexpected official artifact URL")
    output = ROOT / "downloads" / "candidates" / filename
    output.parent.mkdir(exist_ok=True)
    if output.is_file():
        data = output.read_bytes()
    else:
        request = urllib.request.Request(artifact["url"], headers=HEADERS)
        with urllib.request.urlopen(request, timeout=35) as response:
            if urllib.parse.urlparse(response.geturl()).hostname != "cdn.modrinth.com":
                raise ValueError("Unexpected CDN redirect")
            data = response.read(artifact["size"] + 1)
    if len(data) != artifact["size"] or hashlib.sha512(data).hexdigest() != artifact["hashes"]["sha512"]:
        raise ValueError(f"Publisher hash or size mismatch for {filename}")
    if not output.exists():
        with output.open("xb") as stream:
            stream.write(data)
    with ZipFile(output) as jar:
        meta = tomllib.loads(jar.read("META-INF/neoforge.mods.toml").decode("utf-8-sig"))
        if mod_id not in {entry["modId"] for entry in meta["mods"]}:
            raise ValueError(f"Unexpected mod ID in {filename}")
        license_files = [name for name in jar.namelist() if "license" in name.lower()]
        model_examples = [
            name for name in jar.namelist()
            if name.startswith("assets/" + mod_id + "/models/item/")
            and ("coin_copper" in name or "iron_longsword" in name)
        ]
    return {
        "number": entry["number"], "name": entry["name"], "mod_id": mod_id,
        "release_version": release["version_number"], "release_id": version_id,
        "project_id": project_id, "project_side": {
            "client": entry["project"]["client_side"], "server": entry["project"]["server_side"],
        },
        "path": output.relative_to(ROOT).as_posix(), "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(), "sha512": artifact["hashes"]["sha512"],
        "source": artifact["url"], "license": entry["project"]["license"],
        "license_members": license_files, "mod_declaration": meta["mods"],
        "dependencies": meta.get("dependencies", {}).get(mod_id, []),
        "example_models": model_examples,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=int, nargs="+", choices=sorted(REVIEWED))
    args = parser.parse_args()
    discovery = json.loads((REF / "manifests" / "candidate_mods.json").read_text(encoding="utf-8"))
    catalog = {entry["number"]: entry for entry in discovery["candidates"]}
    for num in args.candidates:
        record = acquire(catalog[num], REVIEWED[num])
        status_path = REF / "mods" / (record["mod_id"] + ".json")
        if not status_path.exists():
            with status_path.open("x", encoding="utf-8", newline="\n") as stream:
                json.dump({"evidence_level": "VERIFIED_STATIC", **record}, stream, indent=2)
                stream.write("\n")
        print(f"Acquired {record['name']} {record['release_version']} with matching SHA-512")
        print(f"Declared dependencies: {record['dependencies']}")
        print(f"Item examples: {record['example_models']}")


if __name__ == "__main__":
    main()
