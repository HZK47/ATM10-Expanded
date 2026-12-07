"""Measure the original ATM10 quest tree with the installed FTB Library parser."""
import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from build_release import EXPECTED_SERVER, ROOT, SERVER, sha256
from smoke_server import JAVA

FIXTURE = Path(__file__).with_name("fixtures") / "AuditOriginalQuests.java"
LIBRARY = "ftb-library-neoforge-2101.1.39.jar"
RUNTIME = ROOT / "server/runtime"


def ftb_classpath(runtime):
    library = runtime / "mods" / LIBRARY
    libraries = runtime / "libraries"
    loader = libraries / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-server.jar"
    lock = json.loads((runtime / "release-lock.json").read_text(encoding="utf-8"))
    expected = next(row["sha256"] for row in lock["baseline_server_jars"] if Path(row["path"]).name == LIBRARY)
    if sha256(library) != expected:
        raise ValueError("FTB Library differs from its locked bytes")
    classpath = ";".join(path.as_posix() for path in (
        loader, library, *sorted(path for path in libraries.rglob("*.jar") if path != loader),
    ))
    return classpath, expected


def run_parser(instance):
    if sha256(SERVER) != EXPECTED_SERVER:
        raise ValueError("The original archive differs from its locked bytes")
    classpath, expected = ftb_classpath(RUNTIME)
    classes = instance / "classes"
    classes.mkdir(parents=True)
    compile_args = instance / "javac.args"
    compile_args.write_text(
        f'--release 21 -proc:none -encoding UTF-8 -d "{classes.as_posix()}" '
        f'-cp "{classpath}" "{FIXTURE.as_posix()}"\n', encoding="utf-8",
    )
    subprocess.run([str(JAVA.with_name("javac.exe")), "@" + str(compile_args)], cwd=instance, check=True)
    java_args = instance / "java.args"
    java_args.write_text(
        f'-Xms32M -Xmx128M -cp "{classes.as_posix()};{classpath}" '
        f'AuditOriginalQuests "{SERVER.as_posix()}"\n', encoding="utf-8",
    )
    with (instance / "records.tsv").open("xb") as output:
        subprocess.run([str(JAVA), "@" + str(java_args)], cwd=instance, stdout=output, check=True)
    source = {"archive_sha256": EXPECTED_SERVER, "ftb_library_sha256": expected, "fixture_sha256": sha256(FIXTURE)}
    return source


def summarize(instance, source):
    kinds = {"group", "chapter", "quest", "link", "task", "reward"}
    rows = [line.split("\t") for line in (instance / "records.tsv").read_text(encoding="utf-8").splitlines()
            if line.partition("\t")[0] in kinds]
    ids = {}
    for row in rows:
        kind, item_id, *_ = row
        if not re.fullmatch(r"[0-9A-F]{16}", item_id) or item_id in ids:
            raise ValueError(f"Duplicate or invalid original quest object ID: {kind} {item_id}")
        ids[item_id] = kind
    counts = Counter(ids.values())
    chapters = [row[1:] for row in rows if row[0] == "chapter"]
    quests = [row[1:] for row in rows if row[0] == "quest"]
    links = [row[1:] for row in rows if row[0] == "link"]
    chapter_quests = Counter(row[1] for row in quests)
    chapter_links = Counter(chapter for _, chapter, _ in links)
    chapter_names = {identifier: name for identifier, name, _ in chapters}
    task_parents = {row[1]: row[2] for row in rows if row[0] == "task"}
    dependency_types = Counter()
    dependent_modes = Counter()
    cross_chapter = 0
    task_dependencies = []
    unresolved = []
    quest_chapter = {quest: chapter for quest, chapter, *_ in quests}
    for quest, chapter, dependencies, mode, _minimum, *_ in quests:
        dependent_modes[mode or "default"] += 1
        for target in filter(None, dependencies.split(",")):
            kind = ids.get(target, "unresolved")
            dependency_types[kind] += 1
            if kind == "task":
                task_dependencies.append({"quest": quest, "target_task": target, "parent": task_parents[target],
                                          "chapter": chapter_names[chapter]})
            if kind == "unresolved":
                unresolved.append({"quest": quest, "target": target})
            if kind == "quest" and quest_chapter[target] != chapter:
                cross_chapter += 1
    bad_groups = [group for _, _, group in chapters if group and ids.get(group) != "group"]
    bad_links = [link for link, chapter, target in links if ids.get(chapter) != "chapter" or ids.get(target) != "quest"]
    if counts["quest"] == 0 or bad_groups or bad_links or unresolved:
        raise ValueError("Some original quest objects, groups, links or prerequisites did not resolve")
    return {
        "status": "PASSED", "scope": "Static original archive using the FTB Library SNBT parser.",
        "source": source, "objects": dict(counts),
        "quests_without_dependencies": sum(not row[2] for row in quests),
        "chapter_distribution": [
            {"file": filename, "id": item_id, "group": group,
             "quests": chapter_quests[item_id], "links": chapter_links[item_id]}
            for item_id, filename, group in sorted(chapters, key=lambda row: row[1])
        ],
        "dependency_targets": dict(dependency_types), "cross_chapter_quest_dependencies": cross_chapter,
        "dependency_modes": dict(dependent_modes), "task_dependencies": task_dependencies,
        "link_targets": [{"id": link, "chapter": chapter_names[chapter], "target": target}
                         for link, chapter, target in links],
        "limitation": "Structural references only. Does not measure in-game availability, task predicates or player progression.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    if not re.fullmatch(r"original-quest-tree-audit-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh named audit instance")
    instance = ROOT / "testing" / args.instance
    if instance.exists() or instance.resolve() != instance:
        raise ValueError("The disposable parser instance must be fresh")
    result = summarize(instance, run_parser(instance))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
