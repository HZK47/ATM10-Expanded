"""Load the exact effective quest tree of one packaged integrated candidate.

The installed files come from development/tools/audit_candidate_quests.py,
which checks the two archives against the build receipt and composes upstream
files, the overlay and installer-generated files the same way the installers
do. This module only indexes the result.
"""
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

import snbt

LANE = Path(__file__).resolve().parent
ROOT = LANE.parents[2]
TOOLS = ROOT / "development/tools"
OUTPUT = ROOT / "testing/claude-wave-quests"
QUESTS = "config/ftbquests/quests/"
LANG = QUESTS + "lang/en_us/"


@dataclass
class Chapter:
    id: str
    file: str
    group: str
    order_index: int
    title: str = ""
    quests: list = field(default_factory=list)
    links: list = field(default_factory=list)


@dataclass
class Quest:
    id: str
    chapter: str
    title: str
    dependencies: list
    optional: bool
    tasks: list
    rewards: list
    x: float
    y: float


@dataclass
class Tree:
    version: str
    groups: list
    group_titles: dict
    chapters: dict
    quests: dict
    links: dict
    files: dict

    def chapter_by_file(self, name):
        for chapter in self.chapters.values():
            if chapter.file == name:
                return chapter
        raise KeyError(name)


def load_installed(receipt_path):
    """Return (upstream, installed) quest files keyed by archive path."""
    sys.path.insert(0, str(TOOLS))
    from audit_candidate_quests import installed_quest_resources

    receipt = json.loads(Path(receipt_path).read_bytes())
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="tree-", dir=OUTPUT) as folder:
        upstream, installed, _library = installed_quest_resources(receipt, Path(folder))
    return receipt, upstream, installed


def _lang(installed):
    entries = {}
    for name, raw in installed.items():
        if name.startswith(LANG) and name.endswith(".snbt"):
            data = snbt.loads(raw.decode("utf-8"))
            for key, value in data.items():
                entries[key] = " ".join(value) if isinstance(value, list) else value
    return entries


def _task_summary(task):
    kind = task.get("type", "")
    item = task.get("item")
    if isinstance(item, dict):
        item = item.get("id")
    target = item or task.get("entity") or task.get("advancement") or task.get("dimension") or task.get("structure")
    return {"id": task.get("id"), "type": kind, "target": target, "count": task.get("count", 1)}


def index(version, installed):
    lang = _lang(installed)
    groups_file = snbt.loads(installed[QUESTS + "chapter_groups.snbt"].decode("utf-8"))
    groups = [group["id"] for group in groups_file["chapter_groups"]]
    chapters, quests, links = {}, {}, {}
    for name, raw in sorted(installed.items()):
        if not (name.startswith(QUESTS + "chapters/") and name.endswith(".snbt")):
            continue
        data = snbt.loads(raw.decode("utf-8"))
        chapter = Chapter(
            id=data["id"], file=name.rsplit("/", 1)[1], group=data.get("group", ""),
            order_index=int(data.get("order_index", 0)), title=lang.get(f"chapter.{data['id']}.title", ""),
        )
        if chapter.id in chapters:
            raise ValueError(f"Duplicate chapter ID {chapter.id}")
        chapters[chapter.id] = chapter
        for link in data.get("quest_links", []):
            links[link["id"]] = {"chapter": chapter.id, "target": link["linked_quest"],
                                 "x": link.get("x", 0.0), "y": link.get("y", 0.0)}
            chapter.links.append(link["id"])
        for raw_quest in data.get("quests", []):
            tasks = [_task_summary(task) for task in raw_quest.get("tasks", [])]
            title = lang.get(f"quest.{raw_quest['id']}.title", "")
            if not title and tasks:
                title = f"[{tasks[0]['type']}] {tasks[0]['target']}"
            quest = Quest(
                id=raw_quest["id"], chapter=chapter.id, title=title,
                dependencies=list(raw_quest.get("dependencies", [])),
                optional=bool(raw_quest.get("optional", False)), tasks=tasks,
                rewards=[reward.get("type", "") for reward in raw_quest.get("rewards", [])],
                x=float(raw_quest.get("x", 0.0)), y=float(raw_quest.get("y", 0.0)),
            )
            if quest.id in quests:
                raise ValueError(f"Duplicate quest ID {quest.id}")
            quests[quest.id] = quest
            chapter.quests.append(quest.id)
    group_titles = {group: lang.get(f"chapter_group.{group}.title", "") for group in groups}
    return Tree(version, groups, group_titles, chapters, quests, links, installed)


def load(receipt_path):
    receipt, upstream, installed = load_installed(receipt_path)
    tree = index(receipt["version"], installed)
    tree.upstream_files = upstream
    tree.receipt = receipt
    return tree


def is_quest_id(value):
    return bool(re.fullmatch(r"[0-9A-F]{16}", value))
