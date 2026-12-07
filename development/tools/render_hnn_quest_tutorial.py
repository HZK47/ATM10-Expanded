"""Render the authored HNN Data Center quest translation from the original ATM10 file."""
import hashlib
import json
import re

BASE = "config/ftbquests/quests"
CHAPTER = BASE + "/chapters/hostile_neural_networks.snbt"
LANG = BASE + "/lang/en_us/chapters/hostile_neural_networks.snbt"
ORIGINAL_LANG_SHA256 = "6206940ac81d15c7a55e1647cddb398790f0a9f158247eea7be0158425846c40"
MERGED_LANG = LANG + "_merged"
RENDERER = "render_hnn_quest_tutorial.py"
TUTORIAL_ASSET = "hnn-data-center.en_us.json"
STRING = r'"(?:[^"\\]|\\.)*"'
ARRAY = rf"\[(?:{STRING}|[\s,])*\]"


def render_tutorial(original, chapter, tutorial):
    if hashlib.sha256(original).hexdigest() != ORIGINAL_LANG_SHA256:
        raise ValueError("The upstream chapter language differs from the reviewed source")
    data = json.loads(tutorial)
    quest = data["quest_id"]
    if not re.fullmatch(r"[0-9A-F]{16}", quest) or chapter.count(f'id: "{quest}"'.encode()) != 1:
        raise ValueError("The Data Center quest is missing from its original chapter")
    namespace = f"quest.{quest}"
    pages = []
    for page in data["pages"]:
        if pages:
            pages.append("{@pagebreak}")
        pages.extend(page)
    original_text = original.decode("utf-8")
    text = original_text
    for suffix, pattern, value in (
        ("title", STRING, json.dumps(data["title"])),
        ("quest_subtitle", STRING, json.dumps(data["subtitle"])),
        ("quest_desc", ARRAY, json.dumps(pages, indent=2)),
    ):
        key = re.escape(f"{namespace}.{suffix}")
        text, count = re.subn(rf"(?m)^(\s*{key}:\s*){pattern}", lambda match: match[1] + value, text)
        if count != 1:
            raise ValueError(f"Expected a single translation field: {namespace}.{suffix}")
    return text.encode("utf-8")
