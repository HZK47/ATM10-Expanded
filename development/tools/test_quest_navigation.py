"""Verify the four quest navigation sections in an isolated FTB server."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile

from build_hnn_wildlife import RUNTIME
from build_release import ROOT, SERVER, locked_jars, sha256
from render_hnn_quest_tutorial import BASE, CHAPTER
from smoke_server import Console, READY, SAVE
from stage_quest_navigation import CONTENT, GROUPS, render_navigation, source_index, write_navigation
from test_hnn_quest_tutorial import prepare

FIXTURE = Path(__file__).with_name("fixtures") / "quest_navigation.js"


def stage(instance, audit, expected_jars):
    installed = prepare(instance, expected_jars)
    original_ids, targets = source_index((audit / "records.tsv").read_text(encoding="utf-8"))
    content = json.loads(CONTENT.read_text(encoding="utf-8"))
    needed = {chapter for page in content["chapters"] for chapter, _ in page["targets"]}
    with ZipFile(SERVER) as archive:
        for name in sorted(needed):
            chapter_path = f"{BASE}/chapters/{name}.snbt"
            if chapter_path != CHAPTER:
                (instance / chapter_path).write_bytes(archive.read(chapter_path))
        groups = (instance / GROUPS).read_bytes()
    generated, expected = render_navigation(groups, original_ids, targets)
    expected["title"] = content["group"]
    write_navigation(instance, generated)
    witness = f'const navigationExpectedGroup = "{expected["group"]}"\n' + FIXTURE.read_text(encoding="utf-8")
    with (instance / "kubejs/server_scripts/atmx_quest_navigation_test_only.js").open("x", encoding="utf-8") as output:
        output.write(witness)
    return expected, installed, sorted(needed), {name: sha256(instance / name) for name in generated}


MARKER = "ATMX_QUEST_NAVIGATION "


def read_navigation(log, required=True):
    with log.open("r", encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if MARKER in line:
                return json.loads(line.split(MARKER, 1)[1])
            if "ATMX_QUEST_NAVIGATION_FAIL " in line:
                raise ValueError(line.strip())
    if required:
        raise ValueError(f"The native navigation witness is missing: {log}")
    return None


def verify_navigation(log, expected):
    observed = read_navigation(log)
    chapters = [{"id": key, "title": item["title"], "visible_at_start": True,
                 "original_links": item["links"], "quests": 0}
                for key, item in expected["chapters"].items()]
    if observed != {"group": expected["group"], "title": expected["title"], "chapters": chapters}:
        raise ValueError(f"Unexpected native navigation state: {observed}")
    return observed


def exercise(instance, evidence, expected, label):
    log = evidence / f"{label}.console.log"
    server = Console(instance, log)
    try:
        ready = server.wait_for(READY, 170)
        if read_navigation(log, required=False) is None:
            server.wait_for("ATMX_QUEST_NAVIGATION(?: |_(?:FAIL))", 30)
        observed = verify_navigation(log, expected)
        server.command("save-all flush")
        saved = server.wait_for(SAVE, 90)
        server.stop()
        return {"ready": ready, "saved": saved, "result": observed, "exit": 0}
    finally:
        server.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    parser.add_argument("audit")
    args = parser.parse_args()
    if not (re.fullmatch(r"expanded-quest-navigation-[a-z0-9-]+", args.instance)
            and re.fullmatch(r"original-quest-tree-audit-[a-z0-9-]+", args.audit)):
        parser.error("Use named isolated navigation and baseline audit directories")
    instance = ROOT / "testing" / args.instance
    evidence = ROOT / "benchmarks" / args.instance
    audit = ROOT / "testing" / args.audit
    if any(path.resolve() != path or path.exists() for path in (instance, evidence)) or audit.resolve() != audit:
        raise ValueError("Use fresh isolated navigation directories and a local original archive audit")
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    result = {"status": "FAILED", "base_release": lock["version"], "auth_players": 0, "runs": {}}
    evidence.mkdir()
    try:
        expected, result["verified_jars"], result["original_chapters"], result["installed_sha256"] = stage(
            instance, audit, locked_jars(lock),
        )
        result["content_sha256"] = sha256(CONTENT)
        result["fixture_sha256"] = sha256(FIXTURE)
        for label in ("first-boot", "restart"):
            result["runs"][label] = exercise(instance, evidence, expected, label)
        result["status"] = "PASSED"
        print("PASSED: four native navigation chapters link to their existing quest objects across restart.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
