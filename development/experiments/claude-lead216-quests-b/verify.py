"""Verify the Lead 216 quest component against the packaged Integrated.214 tree plus the 215 and 216 components (read-only).

    py -3.13 -B development/experiments/claude-lead216-quests-b/verify.py [--parser]

Checks: SNBT parses (analysis reader, plus the locked FTB Library parser with
--parser), every new ID is unique against all IDs in the effective 214 tree plus the 215 and 216 components and
the 4,893 original quests, links and dependencies resolve, no file collides
with an installed file, lang keys are unique, and component/ equals build.py.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/experiments/claude-wave-quests"))
sys.path.insert(0, str(HERE))
import quest_tree  # noqa: E402  (read-only loader owned by the quests lane)
import snbt  # noqa: E402
import build  # noqa: E402

quest_tree.OUTPUT = ROOT / "testing/claude-lead216-quests-b"
OUTPUT_DIR = quest_tree.OUTPUT
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT = ROOT / "reference/audits/integrated-development-candidate-214.json"
SERVER_ZIP = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214/ATM10-Expanded-Server.zip"
SERVER_SHA256 = "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd"
ORIGINAL_QUESTS = 4893
QUESTS = build.QUESTS


def all_ids(files):
    """Every object ID in a quest file set, by kind."""
    ids = {}
    def add(kind, value, where):
        if value is None:
            return
        assert value not in ids, f"duplicate ID {value} ({where} and {ids[value][1]})"
        ids[value] = (kind, where)
    for name, raw in sorted(files.items()):
        if name == QUESTS + "chapter_groups.snbt":
            for group in snbt.loads(raw.decode("utf-8"))["chapter_groups"]:
                add("group", group["id"], name)
        elif name.startswith(QUESTS + "chapters/") and name.endswith(".snbt"):
            data = snbt.loads(raw.decode("utf-8"))
            add("chapter", data["id"], name)
            for link in data.get("quest_links", []):
                add("link", link["id"], name)
            for quest in data.get("quests", []):
                add("quest", quest["id"], name)
                for kind in ("tasks", "rewards"):
                    for sub in quest.get(kind, []):
                        add(kind[:-1], sub["id"], name)
    return ids


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--parser", action="store_true", help="also parse with the locked FTB Library fixture")
    args = parser.parse_args()
    problems = []
    check = lambda ok, text: ok or problems.append(text)

    actual = hashlib.sha256(SERVER_ZIP.read_bytes()).hexdigest()
    check(actual == SERVER_SHA256, f"Integrated.214 server ZIP hash {actual} differs from the pin")
    check(json.loads(RECEIPT.read_text(encoding="utf-8"))["archive_sha256"]["ATM10-Expanded-Server.zip"] == SERVER_SHA256, "receipt server hash differs from the pin")
    tree = quest_tree.load(RECEIPT)
    # The 215 component counts as installed content on top of the 214 package (which already holds the 213 and 214 quest components).
    first = {}
    for sub, count in (("claude-lead211-quests-215", 2), ("claude-lead216-quests", 2)):
        root_dir = ROOT / "development/experiments" / sub / "component"
        part = {p.relative_to(root_dir).as_posix(): p.read_bytes() for p in root_dir.rglob("*") if p.is_file()}
        check(len(part) == count and not (set(part) & set(tree.files)) and not (set(part) & set(first)), f"{sub} component missing or already installed")
        first.update(part)
    first_ids = all_ids({n: r for n, r in first.items() if n.startswith(QUESTS)})
    first_counts = {k: sum(1 for v, _ in first_ids.values() if v == k) for k in ("chapter", "quest", "task", "link")}
    first_orders = [snbt.loads(r.decode("utf-8"))["order_index"] for n, r in first.items() if "/chapters/" in n and "/lang/" not in n]
    tree.files = {**tree.files, **first}
    mine = {name: text.encode("utf-8") for name, text in build.render_all().items()}
    for name, raw in mine.items():
        check((build.COMPONENT / name).read_bytes() == raw, f"component file differs from build.py output: {name}")
    check(set(mine) == {p.relative_to(build.COMPONENT).as_posix() for p in build.COMPONENT.rglob("*") if p.is_file()},
          "component/ holds files that build.py does not render")

    original = all_ids({n: r for n, r in tree.upstream_files.items() if n.startswith(QUESTS)})
    original_quests = {i for i, (k, _) in original.items() if k == "quest"}
    check(len(original_quests) == ORIGINAL_QUESTS, f"expected {ORIGINAL_QUESTS} original quests, found {len(original_quests)}")
    installed = all_ids({n: r for n, r in tree.files.items() if n.startswith(QUESTS)})
    check(original_quests <= {i for i, (k, _) in installed.items() if k == "quest"}, "an original quest is missing from the 214 package")
    check(not (set(mine) & set(tree.files)), f"file collision with installed files: {sorted(set(mine) & set(tree.files))}")
    check("quest-continuity" in [c if isinstance(c, str) else c.get("name") for c in tree.receipt["components"]],
          "quest-continuity (existing project quests) is not in the 214 receipt")

    new_chapters = {n: r for n, r in mine.items() if "/chapters/" in n and "/lang/" not in n}
    new_ids = {}
    for name, raw in new_chapters.items():
        data = snbt.loads(raw.decode("utf-8"))
        check(data["group"] in tree.groups, f"unknown group in {name}")
        group_max = max(c.order_index for c in tree.chapters.values() if c.group == data["group"])
        check(data["order_index"] > max([group_max] + first_orders), f"{name} order_index {data['order_index']} is not after {group_max}")
        local = all_ids({name: raw})
        check(not (set(local) & set(installed)), f"ID collision with the installed 214 tree and 215/216 components in {name}: {sorted(set(local) & set(installed))}")
        check(not (set(local) & set(new_ids)), f"ID collision between new chapters in {name}")
        check(all(re.fullmatch(r"[0-9A-F]{16}", i) for i in local), f"malformed ID in {name}")
        new_ids.update(local)
        links = {link["id"]: link["linked_quest"] for link in data["quest_links"]}
        project = set()  # no project quest is linked; every link targets an original quest
        installed_quests = {i for i, (k, _) in installed.items() if k == "quest"}
        check(all(t in original_quests or (t in project and t in installed_quests) for t in links.values()),
              f"a link in {name} targets neither an original quest nor an allowed installed project quest")
        check(any(t in original_quests for t in links.values()) or set(links.values()) <= project, f"{name} has no original link")
        check(len(set(links.values())) == len(links), f"duplicate link target in {name}")
        own = {q["id"] for q in data["quests"]}
        linked = set(links.values())
        for quest in data["quests"]:
            check(quest.get("optional") is True and not quest.get("rewards"), f"{quest['id']} must be optional with no rewards")
            check(all(d in own or d in linked for d in quest["dependencies"]), f"unresolved dependency in {quest['id']}")
        check(bool(own), f"{name} has no quests")
        check(len({(q["x"], q["y"]) for q in data["quests"]} | {(l["x"], l["y"]) for l in data["quest_links"]}) ==
              len(data["quests"]) + len(links), f"overlapping positions in {name}")

    # Language keys must exist for every new object and not clash with installed lang keys.
    installed_lang = quest_tree._lang(tree.files)
    lang_keys = {}
    for name, raw in mine.items():
        if "/lang/" in name:
            lang_keys.update(snbt.loads(raw.decode("utf-8")))
    check(not (set(lang_keys) & set(installed_lang)), "lang key collision with the 214 package and the 215/216 components")
    for ident, (kind, _) in new_ids.items():
        if kind in ("chapter", "quest"):
            check(f"{kind}.{ident}.title" in lang_keys, f"missing title for {kind} {ident}")
        if kind == "task":
            check(f"task.{ident}.title" in lang_keys, f"missing title for task {ident}")

    counts = {k: sum(1 for v, _ in new_ids.values() if v == k) for k in ("chapter", "quest", "task", "link")}
    report = {"first_component_counts": first_counts, "receipt": tree.version, "server_zip_sha256": actual, "original_quests": len(original_quests), "installed_object_ids": len(installed),
              "new_objects": counts, "new_ids": len(new_ids)}

    if args.parser and not problems:
        sys.path.insert(0, str(ROOT / "development/tools"))
        from audit_original_quests import read_records, run_parser
        work = quest_tree.OUTPUT / "parser-216b" / tree.version
        if work.exists():
            raise SystemExit(f"Remove the previous parser run first: {work}")
        work.mkdir(parents=True)
        sample = work / "composed-quests.zip"
        with ZipFile(sample, "x", ZIP_DEFLATED) as archive:
            for name, raw in sorted({**tree.files, **mine}.items()):
                if name.startswith(QUESTS):
                    archive.writestr(name, raw)
        run_parser(work / "run", archive=sample)
        rows = read_records(work / "run")
        parsed = {kind: sum(r[0] == kind for r in rows) for kind in ("group", "chapter", "quest", "link", "task", "reward")}
        ids = [r[1] for r in rows]
        check(len(ids) == len(set(ids)), "locked parser saw duplicate object IDs")
        check(parsed["quest"] == len(tree.quests) + first_counts["quest"] + counts["quest"], "locked parser quest count differs")
        check(parsed["chapter"] == len(tree.chapters) + first_counts["chapter"] + counts["chapter"], "locked parser chapter count differs")
        check(parsed["link"] == len(tree.links) + first_counts["link"] + counts["link"], "locked parser link count differs")
        report["locked_parser"] = parsed

    report["problems"] = [p for p in problems if p]
    out = quest_tree.OUTPUT / "verify-report-216b.json"
    out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    print("PASSED" if not report["problems"] else "FAILED")
    sys.exit(1 if report["problems"] else 0)


if __name__ == "__main__":
    main()
