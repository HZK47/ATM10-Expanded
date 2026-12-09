"""Static check of the colony equipment sector plans against the exact Integrated.215 server package.

Run from the workspace root:  py -3.13 -B development/experiments/claude-lead216-city01/verify.py
Needs build.py to have written testing/claude-lead216-city01/build. Reads only; nothing is written or launched.
It proves: the Integrated.215 server ZIP hash, that no planned overlay path collides with a path already in that
package, that every block ID in every plan (and every fitting item) exists in the packaged game and mods, and that
proposed-plan.json matches the built files byte for byte.
"""
import json
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUILD = ROOT / "testing/claude-lead216-city01/build"
SERVER_ZIP = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.215/ATM10-Expanded-Server.zip"
SERVER_SHA256 = "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6"   # reference/audits/integrated-development-candidate-215.json
LOCK_SHA256 = "138e9129f8ac9d5671a79ff5a30d3662cef75d23fdd1c95f14ff648a0753b90b"
EXTRA = ROOT / "testing/release-server-0.1.0-dev.integrated.21/libraries/net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-extra.jar"
EXTRA_SHA256 = "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
JARS = {"create": ("create-1.21.1-6.0.10.jar", "ef87fe5709f1ba1f5b8bb20a2925b5afb4669e178fd6d8bf10c167759eefe37a"),
        "mekanism": ("Mekanism-1.21.1-10.7.19.85.jar", "004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43"),
        "computercraft": ("cc-tweaked-1.21.1-forge-1.120.2.jar", "e8651fe24b384e925e563c9ad077644744474e2e7c0adb8e6d5b4757598dce9f")}
COMPONENT = "claude-lead216-city01-equipment-sectors"
STATE = re.compile(r"(?P<id>[a-z0-9_]+:[a-z0-9_]+)(?:\[.*\])?")


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def need(test, detail):
    if not test:
        raise SystemExit("FAIL " + detail)


def main():
    need(digest(SERVER_ZIP) == SERVER_SHA256, "Integrated.215 server ZIP hash changed")
    with ZipFile(SERVER_ZIP) as archive:
        raw = archive.read("release-lock.json")
    need(sha256(raw).hexdigest() == LOCK_SHA256, "Integrated.215 shared lock hash changed")
    lock = json.loads(raw)
    taken = set(lock["overlay_sha256"]) | set(lock["server_overlay_sha256"])
    need(COMPONENT not in lock["development_candidate"]["components"], "component key already packaged")
    need("field-manual" in lock["development_candidate"]["components"], "field-manual dependency missing")
    plan = json.loads((HERE / "proposed-plan.json").read_bytes())
    overlays = plan["components"][COMPONENT]["overlays"]
    collisions = [row["destination"] for row in overlays if row["destination"] in taken]
    need(not collisions, f"destination already used in Integrated.215: {collisions}")
    pack = [path for path in taken if path.startswith("blueprints/atmx_colony_equipment_sectors/")]
    need(not pack, "Structurize pack folder already used")
    for row in overlays:
        need(digest(ROOT / row["source"]) == row["sha256"], f"overlay differs from build output: {row['destination']}")
    need(len({row["destination"] for row in overlays}) == len(overlays), "duplicate destination")

    need(digest(EXTRA) == EXTRA_SHA256, "vanilla data jar changed")
    vanilla = {name for name in ZipFile(EXTRA).namelist() if name.startswith("data/minecraft/loot_table/blocks/")}
    blocks, fittings = set(), set()
    for path in sorted((HERE / "layouts").glob("*.plan.json")):
        data = json.loads(path.read_bytes())
        blocks |= {STATE.fullmatch(state)["id"] for state in data["palette"].values()}
        fittings |= {station["item"] for station in data["stations"]}
    for block in sorted(blocks):
        namespace, name = block.split(":")
        need(namespace == "minecraft" and f"data/minecraft/loot_table/blocks/{name}.json" in vanilla, f"unknown vanilla block {block}")
    for item in sorted(fittings):
        namespace, name = item.split(":")
        if namespace == "minecraft":
            need(f"data/minecraft/loot_table/blocks/{name}.json" in vanilla, f"unknown fitting {item}")
            continue
        filename, pin = JARS[namespace]
        need(digest(MODS / filename) == pin, f"mod jar changed: {filename}")
        locked = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
        locked.update({row["filename"]: row["sha256"] for row in lock["additions"] if row.get("filename")})
        need(locked.get(filename) == pin, f"Integrated.215 does not lock {filename}")
        with ZipFile(MODS / filename) as jar:
            names = set(jar.namelist())
        need(f"assets/{namespace}/blockstates/{name}.json" in names and f"assets/{namespace}/models/item/{name}.json" in names,
             f"fitting asset missing: {item}")
    print(f"OK {len(blocks)} block ids, {len(fittings)} fittings, {len(overlays)} overlays, no collisions in Integrated.215")


if __name__ == "__main__":
    main()
