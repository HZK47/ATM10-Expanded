"""Verify the HNN wildlife policy through NeoForge and the native machines."""
import argparse
import json
import re
import shutil
import socket
from pathlib import Path
from zipfile import ZipFile

from build_hnn_wildlife import ARTIFACT, HNN, RUNTIME, SOURCE
from smoke_server import Console, READY, ROOT, SAVE, poll_fixture
from stage_server import sha256

FIXTURE = Path(__file__).with_name("fixtures") / "hnn_wildlife.js"
PORT = 25588
DEPENDENCIES = (
    HNN, "Placebo-1.21.1-9.9.4.jar", "deeperdarker-neoforge-1.21.1-1.4.1.jar",
    "eternalstarlight-0.9.1+1.21.1+neoforge.jar", "L_Ender's Cataclysm 1.21.1-3.33.jar",
    "lionfishapi-3.1.jar", "curios-neoforge-9.5.1+1.21.1.jar", "kubejs-neoforge-2101.7.2-build.381.jar",
    "rhino-2101.2.8-build.91.jar",
)
PROVIDERS = {
    "deeperdarker": "deeperdarker-neoforge-1.21.1-1.4.1.jar",
    "eternal_starlight": "eternalstarlight-0.9.1+1.21.1+neoforge.jar",
    "cataclysm": "L_Ender's Cataclysm 1.21.1-3.33.jar",
}


def direct_item_ids(value):
    if isinstance(value, list):
        for child in value:
            yield from direct_item_ids(child)
    if isinstance(value, dict):
        if value.get("type") == "minecraft:item" and isinstance(value.get("name"), str):
            yield value["name"]
        for child in value.values():
            yield from direct_item_ids(child)


def overlay_evidence():
    overlays = {path.relative_to(SOURCE).as_posix(): sha256(path) for path in sorted((SOURCE / "kubejs").rglob("*.json"))}
    witnesses = {}
    for path in sorted((SOURCE / "kubejs/data/atm10expanded/data_models/wildlife").glob("*.json")):
        model = json.loads(path.read_text(encoding="utf-8"))
        namespace, entity = model["entity"].split(":", 1)
        name = f"data/{namespace}/loot_table/entities/{entity}.json"
        with ZipFile(RUNTIME / "mods" / PROVIDERS[namespace]) as archive:
            loot = set(direct_item_ids(json.loads(archive.read(name))))
        outputs = {data["id"]: data["count"] for data in model["fabricator_drops"]}
        if not outputs.keys() <= loot:
            raise ValueError(f"Wildlife outputs absent from the exact publisher loot table: {path.name}")
        witnesses[model["entity"]] = {"publisher_jar": PROVIDERS[namespace], "loot_table": name, "outputs": outputs}
    return overlays, witnesses


def prepare(instance, full_pack):
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    expected = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    expected.update({row["filename"]: row["sha256"] for row in lock["additions"] if row["server"]})
    if full_pack and lock["version"] != "0.1.0-preview.10":
        raise ValueError("The full witness expects exact Preview.10")
    dependencies = tuple(sorted(expected)) if full_pack else DEPENDENCIES
    hashes = {name: sha256(RUNTIME / "mods" / name) for name in dependencies}
    if hashes != {name: expected[name] for name in dependencies}:
        raise ValueError("Installed JARs differ from the release lock")
    for name in ("mods", "tmp", "kubejs/server_scripts"):
        (instance / name).mkdir(parents=True, exist_ok=True)
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    for name in dependencies:
        shutil.copy2(RUNTIME / "mods" / name, instance / "mods" / name)
    if full_pack:
        # Reuse the clean package installation, without copying a saved world or test fixture.
        clean = ROOT / "testing/release-server-0.1.0-preview.10"
        if sha256(clean / "release-lock.json") != sha256(RUNTIME / "release-lock.json"):
            raise ValueError("Clean test installation differs from the live lock")
        for folder in ("config", "kubejs", "defaultconfigs", "datapacks", "patchouli_books", "moonlight-global-datapacks"):
            if (clean / folder).is_dir():
                shutil.copytree(clean / folder, instance / folder, dirs_exist_ok=True)
        for relative, checksum in lock["overlay_sha256"].items():
            if relative not in {"config/ftbchunks-world.snbt", "config/lightmanscurrency-common.txt"} and sha256(instance / relative) != checksum:
                raise ValueError(f"Full witness overlay differs from lock: {relative}")
    with (instance / "mods" / ARTIFACT.name).open("xb") as out, ARTIFACT.open("rb") as source:
        shutil.copyfileobj(source, out)
    overlays, witnesses = overlay_evidence()
    for relative, checksum in overlays.items():
        destination = instance / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as output:
            output.write((SOURCE / relative).read_bytes())
        if sha256(destination) != checksum:
            raise ValueError(f"Staged overlay differs from source: {relative}")
    shutil.copy2(FIXTURE, instance / "kubejs/server_scripts/atmx_hnn_wildlife_test_only.js")
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        f"server-ip=127.0.0.1\nserver-port={PORT}\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nlevel-seed=8621266\n"
        "view-distance=5\nsimulation-distance=4\n", encoding="ascii",
    )
    heap = "-Xms4G\n-Xmx8G\n" if full_pack else "-Xms512M\n-Xmx2304M\n"
    (instance / "user_jvm_args.txt").write_text(heap + "-Duser.language=en\n-Duser.country=US\n", encoding="ascii")
    return hashes, overlays, witnesses


def exercise(instance, evidence, phase, timeout):
    log = evidence / f"{phase}.console.log"
    console = Console(instance, log)
    try:
        ready = console.wait_for(READY, timeout)
        with socket.create_connection(("127.0.0.1", PORT), timeout=5):
            pass
        console.command("execute in minecraft:overworld run forceload add 0 0")
        poll_fixture(console, "ATMX_WILDLIFE_LOADED", "if loaded 2 200 1")
        if phase == "first-boot":
            console.command("fill 2 200 1 2 200 6 hostilenetworks:sim_chamber")
            console.command("fill 3 200 1 3 200 6 hostilenetworks:loot_fabricator")
            token = "ATMX_WILDLIFE_PASS"
        else:
            token = "ATMX_WILDLIFE_RESTART"
        observation = console.wait_for(rf"{token}|ATMX_WILDLIFE_FAIL|Error in 'ServerEvents.tick'", 75)
        if token not in observation:
            raise AssertionError(observation)
        if phase == "first-boot":
            console.command("setblock 4 200 4 minecraft:diamond_block")
            poll_fixture(console, "ATMX_WILDLIFE_SAVE_MARKER", "if block 4 200 4 minecraft:diamond_block")
        console.command("save-all flush")
        saved = console.wait_for(SAVE, 90)
        console.stop()
        return {"ready": ready, "observed": observation, "saved": saved, "graceful_exit": 0}
    finally:
        console.close()


def corroborate(log, outputs):
    expected = {item: count for entry in outputs.values() for item, count in entry["outputs"].items()}
    discovery = re.findall(r"ATMX_WILDLIFE_DISCOVERY (\S+) natural=true command=false unknown=false restore=true fake=false", log)
    rows = re.findall(r"ATMX_WILDLIFE_OUTPUT (\S+) (\d+) (\d+) (\d+)", log)
    actual = {item: {"count": int(count), "inference_fe": int(infer), "fabrication_fe": int(fab)}
              for item, count, infer, fab in rows}
    if (len(discovery) != len(outputs) or set(discovery) != outputs.keys() or len(rows) != len(expected)
        or {item: row["count"] for item, row in actual.items()} != expected
        or not all(row["inference_fe"] > 0 and row["fabrication_fe"] > 0 for row in actual.values())):
        raise ValueError("Incomplete or inconsistent attunement and fabrication evidence")
    return discovery, actual


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    parser.add_argument("--full-pack", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-hnn-wildlife-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh expanded-hnn-wildlife instance")
    instance = ROOT / "testing" / args.instance
    evidence = ROOT / "benchmarks" / args.instance
    if instance.resolve() != instance or evidence.resolve() != evidence or instance.exists() or evidence.exists():
        raise ValueError("Expected fresh test paths confined to the workspace")
    with socket.socket() as port:
        port.bind(("127.0.0.1", PORT))
    evidence.mkdir()
    result = {"status": "FAILED", "authenticated_players": 0, "scope": "Native provenance and fake-player rejection. "
              "Machine stage seeds mature models only inside this isolated fixture."}
    try:
        hashes, overlays, outputs = prepare(instance, args.full_pack)
        result.update(locked_dependencies=len(hashes), selected_mod_sha256={name: hashes[name] for name in DEPENDENCIES},
                      discovery_artifact_sha256=sha256(ARTIFACT), overlay_sha256=overlays,
                      publisher_rewards=outputs, fixture_sha256=sha256(FIXTURE))
        if args.full_pack:
            result["baseline_release"] = "0.1.0-preview.10"
            result["baseline_release_lock_sha256"] = sha256(RUNTIME / "release-lock.json")
        timeout = 520 if args.full_pack else 150
        result["first_boot"] = exercise(instance, evidence, "first-boot", timeout)
        first_log = (evidence / "first-boot.console.log").read_text(encoding="utf-8", errors="replace")
        result["discovery"], result["fabrication"] = corroborate(first_log, outputs)
        result["restart"] = exercise(instance, evidence, "restart", timeout)
        result["status"] = "PASSED"
        print("PASSED: four native discovery cases and six paid HNN outputs, including restart.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()