"""Add one new FTB chapter group while preserving the original entries."""
import re

GROUPS = "config/ftbquests/quests/chapter_groups.snbt"
GROUPS_HELPER = "navigation_groups.py"


def append_group(groups, group):
    text = groups.decode("utf-8")
    last = re.search(r"(?m)^\s*\]\s*\}\s*\Z", text)
    if last is None or group in text or not re.fullmatch(r"[0-7][0-9A-F]{15}", group):
        raise ValueError("Expected the original FTB group list and an unused positive group ID")
    new_entry = f'\n\t\t{{ id: "{group}" }}\n\t]\n}}\n'
    return (text[:last.start()].rstrip() + new_entry).encode("utf-8")
