"""Verify the Data Center tutorial through the actual FTB server quest loader."""
import argparse
import json
import re
import shutil
from pathlib import Path
from zipfile import ZipFile

from build_release import ROOT, SERVER, TUTORIAL, locked_jars, sha256
from build_hnn_wildlife import RUNTIME
from smoke_server import Console, READY, SAVE
from render_hnn_quest_tutorial import BASE, CHAPTER, LANG, MERGED_LANG
from stage_hnn_quest_tutorial import generated_tutorial

PORT = 25593
FIXTURE = Path(__file__).with_name("fixtures") / "hnn_quest_tutorial.js"
MODS = (
    "ftb-quests-neoforge-2101.1.38.jar", "ftb-library-neoforge-2101.1.39.jar",
    "ftb-teams-neoforge-2101.1.12.jar", "ftbquestslangsplitter-1.0.7.jar",
    "ftb-filter-system-neoforge-21.1.4.jar", "architectury-13.0.12-neoforge.jar",
    "HostileNeuralNetworks-1.21.1-6.6.0.jar", "Placebo-1.21.1-9.9.4.jar",
    "kubejs-neoforge-2101.7.2-build.381.jar", "rhino-2101.2.8-build.91.jar",
)


WITNESS = "ATMX_HNN_QUEST "


def read_witness(log, required=True, marker=WITNESS):
    with log.open("r", encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if marker in line:
                return json.loads(line.split(marker, 1)[1])
            if marker.rstrip() + "_FAIL " in line:
                raise AssertionError(line.strip())
    if required:
        raise ValueError(f"The native tutorial witness is missing: {log}")
    return None


def verify_witness(log, expected, marker=WITNESS):
    observed = read_witness(log, marker=marker)
    if observed != expected:
        raise ValueError(f"The native quest state differs from the verified tutorial: {observed}")
    return observed


def expected_quest():
    tutorial = json.loads(TUTORIAL.read_text(encoding="utf-8"))
    lines = []
    for page in tutorial["pages"]:
        if lines:
            lines.append("{@pagebreak}")
        lines.extend(page)
    return {"id": tutorial["quest_id"], "title": tutorial["title"], "tasks": 4, "rewards": 1, "lines": lines}


def prepare(instance, expected):
    actual = {name: sha256(RUNTIME / "mods" / name) for name in MODS}
    if actual != {name: expected[name] for name in MODS}:
        raise ValueError("The dedicated mods differ from their locked release")
    for relative in ("mods", "tmp", "kubejs/server_scripts"):
        (instance / relative).mkdir(parents=True)
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    for name in MODS:
        shutil.copy2(RUNTIME / "mods" / name, instance / "mods" / name)
    translation, chapter = generated_tutorial()
    with ZipFile(SERVER) as original:
        metadata = {f"{BASE}/{name}": original.read(f"{BASE}/{name}") for name in ("data.snbt", "chapter_groups.snbt")}
    for relative, content in {CHAPTER: chapter, LANG: translation, **metadata}.items():
        path = instance / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as asset:
            asset.write(content)
    shutil.copy2(FIXTURE, instance / "kubejs/server_scripts/atmx_hnn_quest_tutorial_test_only.js")
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        f"server-ip=127.0.0.1\nserver-port={PORT}\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nlevel-seed=102621586\n",
        encoding="ascii",
    )
    (instance / "user_jvm_args.txt").write_text(
        "-Xms512M\n-Xmx1536M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii",
    )
    return actual


def exercise(instance, evidence, label, expected):
    log = evidence / f"{label}.console.log"
    console = Console(instance, log)
    try:
        ready = console.wait_for(READY, 150)
        if read_witness(log, required=False) is None:
            console.wait_for(r"ATMX_HNN_QUEST(?: |_(?:FAIL))", 30)
        data = verify_witness(log, expected)
        console.command("save-all flush")
        saved = console.wait_for(SAVE, 90)
        console.stop()
        return {"ready": ready, "saved": saved, "quest": data, "exit": 0}
    finally:
        console.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-quest-tutorial-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh isolated quest tutorial instance")
    instance = ROOT / "testing" / args.instance
    evidence = ROOT / "benchmarks" / args.instance
    if any(path.resolve() != path or path.exists() for path in (instance, evidence)):
        raise ValueError("Use a fresh test instance and evidence directory")
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    expected = expected_quest()
    evidence.mkdir()
    result = {"status": "FAILED", "authenticated_players": 0, "base_release": lock["version"], "runs": {}}
    try:
        result["verified_jars"] = prepare(instance, locked_jars(lock))
        result["fixtures_sha256"] = {"tutorial": sha256(TUTORIAL), "witness": sha256(FIXTURE),
                                      "original_chapter": sha256(instance / CHAPTER)}
        for phase in ("first-boot", "restart"):
            result["runs"][phase] = exercise(instance, evidence, phase, expected)
        result["merged_sha256"] = sha256(instance / MERGED_LANG)
        result["status"] = "PASSED"
        print("PASSED: FTB loaded the five-page tutorial under the same four-task, one-reward quest on both boots.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()