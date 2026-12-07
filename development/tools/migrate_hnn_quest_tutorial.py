"""Apply the verified tutorial to an already merged FTB English quest table."""
import json
import re

from render_hnn_quest_tutorial import ARRAY, BASE, STRING

COMBINED_LANG = BASE + "/lang/en_us.snbt"


def fields(text, quest, optional=()):
    for suffix, value_pattern in (("title", STRING), ("quest_subtitle", STRING), ("quest_desc", ARRAY)):
        key = re.escape(f"quest.{quest}.{suffix}")
        matches = list(re.finditer(rf"(?m)^\s*{key}:\s*({value_pattern})", text))
        if not matches and suffix in optional:
            yield None
            continue
        if len(matches) != 1:
            raise ValueError(f"Expected one installed quest translation field: {key}")
        match = matches[0]
        strings = [json.loads(token) for token in re.findall(STRING, match[1])]
        yield match.span(1), match[1], strings


def migrate_translation(original, translated, active, tested, quest):
    active_text = active.decode("utf-8")
    prior = list(fields(original.decode("utf-8"), quest))
    authored = list(fields(translated.decode("utf-8"), quest))
    installed = list(fields(active_text, quest))
    runtime = list(fields(tested.decode("utf-8"), quest))
    changes = []
    for (_, _, baseline), (_, _, desired), (span, _, current), (_, canonical, observed) in zip(
        prior, authored, installed, runtime, strict=True
    ):
        if baseline != current:
            raise ValueError("The live Data Center quest has local edits")
        if desired != observed:
            raise ValueError("The tested FTB table differs from the verified tutorial")
        changes.append((span, canonical))
    for (start, end), replacement in sorted(changes, reverse=True):
        active_text = active_text[:start] + replacement + active_text[end:]
    return active_text.encode("utf-8")


def migrate_router_translation(original, translated, active, tested, quest):
    optional = ("title", "quest_subtitle")
    active_text = active.decode("utf-8")
    title, subtitle, description = fields(original.decode("utf-8"), quest, optional)
    installed_title, installed_subtitle, installed_desc = fields(active_text, quest, optional)
    if any(field is not None for field in (title, subtitle, installed_title, installed_subtitle)):
        raise ValueError("The XP Vacuum quest already has an explicit title or subtitle")
    if description[2] != installed_desc[2]:
        raise ValueError("The live XP Vacuum description has local edits")
    authored = list(fields(translated.decode("utf-8"), quest))
    runtime = list(fields(tested.decode("utf-8"), quest))
    if [field[2] for field in authored] != [field[2] for field in runtime]:
        raise ValueError("The tested FTB table differs from the verified XP guide")
    (start, end), _, _ = installed_desc
    title, subtitle, description = (field[1] for field in runtime)
    namespace = f"quest.{quest}"
    newline = "\r\n" if "\r\n" in active_text else "\n"
    replacement = newline.join((description, f"\t{namespace}.quest_subtitle: {subtitle}", f"\t{namespace}.title: {title}"))
    return (active_text[:start] + replacement + active_text[end:]).encode("utf-8")
