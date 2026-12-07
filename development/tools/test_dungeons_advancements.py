"""Verify the exploration advancement repair in a disposable native server."""
import argparse
import json
import re
import shutil
from pathlib import Path
from zipfile import ZipFile

from smoke_server import Console, READY, ROOT, SAVE
from stage_server import sha256

RUNTIME = ROOT / "server/runtime"
FIXTURE = Path(__file__).with_name("fixtures") / "dungeons_advancement_tree.js"
OVERLAY = ROOT / "development/experiments/dungeons-advancements/config/openloader/packs/atmx_dungeons_advancements"
DUNGEONS = "DungeonsArise-1.21.1-2.1.68-release.jar"
DEPENDENCIES = (
    DUNGEONS, "cristellib-neoforge-1.21.1-3.1.7.jar", "OpenLoader-neoforge-1.21.1-21.1.5.jar",
    "prickle-neoforge-1.21.1-21.1.11.jar", "kubejs-neoforge-2101.7.2-build.381.jar", "rhino-2101.2.8-build.91.jar",
)
PORT = 25587
ROOT_ADVANCEMENT = "dungeons_arise:wda_root"
LEGACY_PARENT = "dungeons_arise:find_small_prairie_house"
DISCOVERIES = {
    "find_fishing_hut": "dungeons_arise:fishing_hut",
    "find_thornborn_towers": "dungeons_arise:thornborn_towers",
}


def validate_overlay():
    with ZipFile(RUNTIME / "mods" / DUNGEONS) as publisher:
        if "data/dungeons_arise/advancement/find_small_prairie_house.json" in publisher.namelist():
            raise ValueError("The publisher parent exists in this build")
        for name, structure in DISCOVERIES.items():
            relative = f"data/dungeons_arise/advancement/{name}.json"
            original = json.loads(publisher.read(relative))
            fixed = json.loads((OVERLAY / relative).read_text(encoding="utf-8"))
            if original["parent"] != LEGACY_PARENT or fixed["parent"] != ROOT_ADVANCEMENT:
                raise ValueError(f"Unexpected parent for {name}")
            for key in ("criteria", "requirements"):
                if original[key] != fixed[key]:
                    raise ValueError(f"The original discovery predicate changed for {name}")
            if original.get("rewards") != fixed.get("rewards"):
                raise ValueError(f"Discovery rewards changed for {name}")
            structure_path = structure.replace(":", "/worldgen/structure/")
            if f"data/{structure_path}.json" not in publisher.namelist():
                raise ValueError(f"The publisher structure is missing for {name}")


def exercise(instance, evidence, phase):
    log = evidence / f"{phase}.console.log"
    console = Console(instance, log)
    try:
        ready = console.wait_for(READY, 160)
        marker = "ATMX_DUNGEONS_TREE "
        # The fixture can run before the ready line reaches the console reader.
        log_content = log.read_text(encoding="utf-8", errors="replace")
        line = next((entry for entry in log_content.splitlines() if marker in entry), None)
        if line is None:
            line = console.wait_for(r"ATMX_DUNGEONS_(TREE|FAIL)", 35)
        if marker not in line:
            raise AssertionError(line)
        nodes = json.loads(line.split(marker, 1)[1])
        console.command("save-all flush")
        saved = console.wait_for(SAVE, 75)
        console.stop()
        return {"ready": ready, "nodes": nodes, "saved": saved}
    finally:
        console.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-dungeons-advancements-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh expanded-dungeons-advancements-* instance")
    instance, evidence = ROOT / "testing" / args.instance, ROOT / "benchmarks" / args.instance
    if instance.exists() or evidence.exists() or instance.resolve() != instance or evidence.resolve() != evidence:
        raise ValueError("Use a fresh isolated test instance and evidence path")

    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    expected = {Path(entry["path"]).name: entry["sha256"] for entry in lock["baseline_server_jars"]}
    dependencies = {name: sha256(RUNTIME / "mods" / name) for name in DEPENDENCIES}
    if dependencies != {name: expected[name] for name in DEPENDENCIES}:
        raise ValueError("The installed dependencies differ from the live build lock")
    validate_overlay()

    for name in ("mods", "tmp", "kubejs/server_scripts"):
        (instance / name).mkdir(parents=True, exist_ok=True)
    evidence.mkdir()
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    for name in DEPENDENCIES:
        shutil.copy2(RUNTIME / "mods" / name, instance / "mods" / name)
    shutil.copy2(FIXTURE, instance / "kubejs/server_scripts/atmx_dungeons_test_only.js")
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        f"server-ip=127.0.0.1\nserver-port={PORT}\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nlevel-seed=8621266\n"
        "view-distance=5\nsimulation-distance=4\n", encoding="ascii",
    )
    (instance / "user_jvm_args.txt").write_text(
        "-Xms512M\n-Xmx1536M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii"
    )
    result = {"locked_dependencies": dependencies, "authenticated_players": 0,
              "scope": "Native advancement tree with the original criteria and no fabricated discoveries."}
    try:
        result["baseline"] = exercise(instance, evidence, "baseline")
        before = result["baseline"]["nodes"]
        if not before[ROOT_ADVANCEMENT]["inTree"] or any(
            before[f"dungeons_arise:{name}"]["inTree"] for name in DISCOVERIES
        ):
            raise ValueError("Expected the two original orphaned advancements")
        patch = instance / "config/openloader/packs" / OVERLAY.name
        shutil.copytree(OVERLAY, patch)
        result["patched"] = exercise(instance, evidence, "patched")
        after = result["patched"]["nodes"]
        for name in DISCOVERIES:
            value = after[f"dungeons_arise:{name}"]
            if not value["inTree"] or value["parent"] != ROOT_ADVANCEMENT or value["criteria"] != 1:
                raise AssertionError(f"Unexpected registered node {name}: {value}")
        result["status"] = "PASSED"
        print(f"PASSED: {len(DISCOVERIES)} restored discovery nodes with their original criteria.")
    except Exception as error:
        result.update(status="FAILED", reason=str(error))
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
