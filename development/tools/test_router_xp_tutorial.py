"""Verify the XP Vacuum tutorial on both native FTB server boots."""
import argparse
import json
import re
import shutil

from build_hnn_wildlife import RUNTIME
from build_release import ROOT, locked_jars, sha256
from build_xp_conservation import ROUTER_MODS
from stage_router_xp_tutorial import CHAPTER, LANG, SOURCE, stage
from test_hnn_quest_tutorial import FIXTURE, exercise, prepare


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-router-xp-tutorial-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh isolated XP tutorial instance")
    instance, evidence = ROOT / "testing" / args.instance, ROOT / "benchmarks" / args.instance
    if any(path.exists() or path.resolve() != path for path in (instance, evidence)):
        raise ValueError("Use fresh disposable paths")
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    expected_jars = locked_jars(lock)
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    lines = []
    for page in data["pages"]:
        if lines:
            lines.append("{@pagebreak}")
        lines.extend(page)
    expected = {"id": data["quest_id"], "title": data["title"], "tasks": 1, "rewards": 1, "lines": lines}
    evidence.mkdir()
    result = {"status": "FAILED", "authenticated_players": 0, "runs": {}, "base_release": lock["version"]}
    try:
        jars = prepare(instance, expected_jars)
        filename, _ = ROUTER_MODS["modularrouters"]
        module = RUNTIME / "mods" / filename
        if sha256(module) != expected_jars[filename]:
            raise ValueError("The tutorial fixture has a different Modular Routers version")
        shutil.copy2(module, instance / "mods" / filename)
        jars[filename] = expected_jars[filename]
        stage(instance)
        script = instance / "kubejs/server_scripts/atmx_hnn_quest_tutorial_test_only.js"
        original = FIXTURE.read_text(encoding="utf-8")
        if original.count("3F3F3174BD9D03BD") != 1:
            raise ValueError("The shared native quest witness changed")
        script.write_text(original.replace("3F3F3174BD9D03BD", data["quest_id"]), encoding="utf-8", newline="\n")
        result["fixtures_sha256"] = {"tutorial":sha256(SOURCE), "witness":sha256(script),
                                     "chapter":sha256(instance/CHAPTER), "translation":sha256(instance/LANG)}
        result["verified_jars"] = jars
        for phase in ("first-boot", "restart"):
            result["runs"][phase] = exercise(instance, evidence, phase, expected)
        result["status"] = "PASSED"
        print("PASSED: the XP Vacuum tutorial loaded on both native FTB boots with the existing quest condition and reward.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
