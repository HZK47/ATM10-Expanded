"""Build FTB quest-book navigation from existing ATM10 quest IDs."""
import hashlib
import json
import re
from pathlib import Path

from navigation_groups import GROUPS, append_group
from render_hnn_quest_tutorial import BASE

CONTENT = Path(__file__).resolve().parents[1] / "content/quests/navigation.en_us.json"
TRANSLATION = BASE + "/lang/en_us/chapters/atmx_navigation.snbt"


def navigation_id(key):
    raw = hashlib.sha256(f"atm10-expanded/navigation/{key}".encode()).digest()[:8]
    return f"{int.from_bytes(raw) & ((1 << 63) - 1):016X}"


def source_index(records):
    kinds = {"group", "chapter", "quest", "link", "task", "reward"}
    entries = [entry.split("\t") for entry in records.splitlines() if entry.partition("\t")[0] in kinds]
    chapters = {row[1]: row[2].removesuffix(".snbt") for row in entries if row[0] == "chapter"}
    targets = {row[1]: chapters[row[2]] for row in entries if row[0] == "quest"}
    return {row[1] for row in entries}, targets


def render_navigation(groups, original_ids, targets):
    content = json.loads(CONTENT.read_text(encoding="utf-8"))
    group = navigation_id("group")
    selected_ids = {group}
    translations = {f"chapter_group.{group}.title": content["group"]}
    group_file = append_group(groups, group)
    generated = {}
    expected = {"group": group, "chapters": {}}

    for order, chapter in enumerate(content["chapters"]):
        key = chapter["key"]
        if not re.fullmatch(r"[a-z_]+", key) or not re.fullmatch(r"minecraft:[a-z_]+", chapter["icon"]):
            raise ValueError(f"Invalid navigation chapter or icon: {key}")
        filename = "atmx_navigation_" + key
        identifier = navigation_id(key)
        if identifier in selected_ids:
            raise ValueError(f"Duplicate navigation chapter ID: {identifier}")
        selected_ids.add(identifier)
        translations[f"chapter.{identifier}.title"] = chapter["title"]
        translations[f"chapter.{identifier}.chapter_subtitle"] = chapter["subtitle"]
        links = {}
        layout = []
        for index, (source, quest) in enumerate(chapter["targets"]):
            if targets.get(quest) != source or quest in links.values():
                raise ValueError(f"Invalid or repeated navigation target: {source}/{quest}")
            link = navigation_id(f"{key}/{quest}")
            if link in selected_ids:
                raise ValueError(f"Duplicate navigation link ID: {link}")
            selected_ids.add(link)
            links[link] = quest
            x, y = (index % 4) * 2, (index // 4) * 2
            layout.append(f'\t\t{{ id: "{link}", linked_quest: "{quest}", x: {x}.0d, y: {y}.0d }}')
        if not layout:
            raise ValueError(f"Navigation chapter {key} has no links")
        generated[f"{BASE}/chapters/{filename}.snbt"] = (
            '{\n' + f'\tfilename: "{filename}"\n\tgroup: "{group}"\n\tid: "{identifier}"\n'
            + f'\ticon: {{ id: "{chapter["icon"]}" }}\n\torder_index: {order}\n'
            + '\tprogression_mode: "flexible"\n\tquest_links: [\n' + "\n".join(layout)
            + '\n\t]\n\tquests: []\n}\n'
        )
        expected["chapters"][identifier] = {"title": chapter["title"], "links": links, "index": order}
    if selected_ids & original_ids:
        raise ValueError("Generated navigation IDs collide with the original FTB quest tree")

    generated[TRANSLATION] = "{\n" + "\n".join(
        f"\t{key}: {json.dumps(value)}" for key, value in sorted(translations.items())
    ) + "\n}\n"
    return {GROUPS: group_file, **{name: text.encode("utf-8") for name, text in generated.items()}}, expected


def write_navigation(instance, generated):
    for relative, data in generated.items():
        target = instance / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if relative == GROUPS:
            target.write_bytes(data)
        else:
            with target.open("xb") as output:
                output.write(data)
