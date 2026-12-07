"""Render the authored Modular Routers quest translation from the original ATM10 file."""
import hashlib
import json
import re

from render_hnn_quest_tutorial import ARRAY, BASE

CHAPTER = BASE + "/chapters/modular_router.snbt"
LANG = BASE + "/lang/en_us/chapters/modular_router.snbt"
RENDERER = "render_router_xp_tutorial.py"
ASSET = "router-xp.en_us.json"
MERGED_LANG = LANG + "_merged"
LANG_SHA256 = "df4a9f0baf04fb1fb76ac0e04842ded2121461f353a09fef13a5c441e48c0b94"
CHAPTER_SHA256 = "6acfad1effa00eb07cf3614cf11bd67f11eca79a302055aa121441c3366018f9"


def render_tutorial(lang, chapter, tutorial):
    if hashlib.sha256(lang).hexdigest() != LANG_SHA256 or hashlib.sha256(chapter).hexdigest() != CHAPTER_SHA256:
        raise ValueError("The exact original Modular Routers quest data is required")
    data = json.loads(tutorial)
    quest = data["quest_id"]
    if not re.fullmatch(r"[0-9A-F]{16}", quest) or chapter.count(f'id: "{quest}"'.encode()) != 1:
        raise ValueError("The XP Vacuum Augment quest does not resolve uniquely")
    pages = []
    for page in data["pages"]:
        if pages:
            pages.append("{@pagebreak}")
        pages.extend(page)
    original = lang.decode("utf-8")
    namespace = f"quest.{quest}"
    if any(f"{namespace}.{field}:" in original for field in ("title", "quest_subtitle")):
        raise ValueError("The original quest already has an explicit title or subtitle")
    replacement = ("\t" + f"{namespace}.quest_desc: {json.dumps(pages)}\n"
                   + "\t" + f"{namespace}.quest_subtitle: {json.dumps(data['subtitle'])}\n"
                   + "\t" + f"{namespace}.title: {json.dumps(data['title'])}")
    key = re.escape(f"{namespace}.quest_desc")
    translated, count = re.subn(rf"(?m)^\t{key}:\s*{ARRAY}", lambda match: replacement, original)
    if count != 1:
        raise ValueError("Expected one original XP Vacuum Augment quest description")
    return translated.encode("utf-8")
