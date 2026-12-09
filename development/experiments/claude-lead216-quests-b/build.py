"""Render the Lead 216 Integrated.216 second quest chapter (SNBT + English lang) from the content below.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-lead216-quests-b/build.py [--check]

The content in CHAPTERS is the only authored source. IDs are deterministic
(sha256 of a stable key, first 8 bytes, top bit cleared). `verify.py` proves
they are unique against the packaged Integrated.214 tree plus the 215 and 216 components.
"""
import argparse
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPONENT = HERE / "component"
QUESTS = "config/ftbquests/quests/"
GROUP = "7151F58F79E0DD2D"  # "ATM10 Expanded Guides"


def stable_id(key):
    value = int.from_bytes(sha256(("atm10-expanded/lead216-quests-b/" + key).encode()).digest()[:8], "big") & 0x7FFFFFFFFFFFFFFF
    return f"{value:016X}"


def item(item_id, count=1):
    return {"type": "item", "item": item_id, "count": count}


CHECK = {"type": "checkmark"}

CHAPTERS = [
    {
        "file": "atmx_lead216_integrated_216_guides_b",
        "title": "Integrated.216 Guides II",
        "subtitle": "Optional guides to the Iron Furnaces gem fuel hold, the Simply Swords Iron-to-Diamond refits and the client render fast paths.",
        "icon": "simplyswords:diamond_cutlass",
        "order_index": 206,
        "links": [
            ("furnace_anchor", "2748ACEAB96A5F60", 0, 0),   # original: Iron Furnace (Generators)
        ],
        "quests": [
            {
                "key": "gem_fuel_hold", "x": 3, "y": 0, "icon": "minecraft:diamond",
                "deps": ["link:furnace_anchor"],
                "title": "Gems Are Not Generator Fuel", "subtitle": "Iron Furnaces hold",
                "desc": [
                    "Diamond, Emerald, Netherite Ingot and Nether Star no longer burn in an Iron Furnaces Blasting Generator. Farmed Mystical Agriculture essence turns into these items with no recurring input, so they could otherwise grow free fuel at 125,000 to 1,000,000 FE each.",
                    "Crafting, trade, other uses and the other generator fuels are unchanged. Fuel already inside a generator keeps its saved burn. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Understood", CHECK)],
            },
            {
                "key": "weapon_refit", "x": 3, "y": 3, "icon": "simplyswords:iron_cutlass",
                "deps": [],
                "title": "Refit an Iron Simply Swords Weapon", "subtitle": "Smithing Table upgrade",
                "desc": [
                    "At a vanilla Smithing Table, put an Immersive Engineering Steel Mechanical Component in the template slot, an Iron Simply Swords weapon in the base slot and a Block of Diamond in the addition slot. All three are consumed and you receive the matching Diamond weapon. This covers 13 weapon types, such as the Cutlass and Rapier. The Sai and the Backported Spears have their own refits.",
                    "The refit costs 6 or 7 diamonds more than a fresh craft. You pay that premium to keep the donor weapon's enchantments, wear, name and repair cost. Fresh recipes and the Netherite upgrades are unchanged. The Field Manual entry in Operations covers it too.",
                ],
                "tasks": [("Have an Iron Cutlass", item("simplyswords:iron_cutlass")), ("Have a Steel Mechanical Component", item("immersiveengineering:component_steel")),
                          ("Have a Block of Diamond", item("minecraft:diamond_block"))],
            },
            {
                "key": "weapon_done", "x": 6, "y": 3, "icon": "simplyswords:diamond_cutlass",
                "deps": ["weapon_refit"],
                "title": "Hold the Diamond Weapon", "subtitle": "Keep your enchantments",
                "desc": ["Take the finished weapon from the Smithing Table. A fresh diamond craft is cheaper if the donor is nearly spent."],
                "tasks": [("Have a Diamond Cutlass", item("simplyswords:diamond_cutlass"))],
            },
            {
                "key": "render_fast", "x": 3, "y": 6, "icon": "minecraft:lantern",
                "deps": [],
                "title": "Faster Lanterns, Hooks and Buntings", "subtitle": "Client render options",
                "desc": [
                    "Three client options are now on: Amendments fast lanterns and fast hooks, and Supplementaries fast buntings. Wall lanterns, tripwire hooks and buntings draw as plain block models, which removes animated block-entity render cost in large builds.",
                    "The cost is that lanterns lose their swing, hooks show held items static and buntings lose their sway. Nothing else changes, and you can switch them back in the mod config screens. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Understood", CHECK)],
            },
        ],
    },
]


def task_id(chapter, quest, index):
    return stable_id(f"task/{chapter['file']}/{quest['key']}/{index}")


def snbt_task(chapter, quest, index, task):
    ident = task_id(chapter, quest, index)
    if task["type"] == "checkmark":
        return f'{{ id: "{ident}", type: "checkmark" }}'
    return (f'{{ id: "{ident}", type: "item", item: {{ id: "{task["item"]}" }}, count: {task["count"]}L, '
            "consume_items: false, only_from_crafting: false }")


def render_chapter(chapter):
    chapter["id"] = stable_id("chapter/" + chapter["file"])
    ids = {q["key"]: stable_id(f"quest/{chapter['file']}/{q['key']}") for q in chapter["quests"]}
    link_ids = {k: stable_id(f"link/{chapter['file']}/{k}") for k, *_ in chapter["links"]}
    original = {k: target for k, target, *_ in chapter["links"]}
    out = ["{", f'  filename: "{chapter["file"]}"', f'  group: "{GROUP}"', f'  id: "{chapter["id"]}"',
           f'  icon: {{ id: "{chapter["icon"]}" }}', f'  order_index: {chapter["order_index"]}',
           '  progression_mode: "flexible"', "  quest_links: ["]
    for key, target, x, y in chapter["links"]:
        out.append(f'    {{ id: "{link_ids[key]}", linked_quest: "{target}", x: {x}.0d, y: {y}.0d }}')
    out += ["  ]", "  quests: ["]
    for quest in chapter["quests"]:
        deps = [original[d[5:]] if d.startswith("link:") else ids[d] for d in quest["deps"]]
        out += ["    {", f'      id: "{ids[quest["key"]]}"', f'      icon: {{ id: "{quest["icon"]}" }}',
                f'      x: {quest["x"]}.0d', f'      y: {quest["y"]}.0d', "      optional: true",
                "      dependencies: [" + ", ".join(f'"{d}"' for d in deps) + "]", "      tasks: ["]
        out += ["        " + snbt_task(chapter, quest, i, t) for i, (_, t) in enumerate(quest["tasks"])]
        out += ["      ]", "    }"]
    out += ["  ]", "}"]
    lang = [f'  chapter.{chapter["id"]}.title: {quote(chapter["title"])}',
            f'  chapter.{chapter["id"]}.chapter_subtitle: [{quote(chapter["subtitle"])}]']
    for quest in chapter["quests"]:
        qid = ids[quest["key"]]
        lang += [f"  quest.{qid}.title: {quote(quest['title'])}", f"  quest.{qid}.quest_subtitle: {quote(quest['subtitle'])}",
                 f"  quest.{qid}.quest_desc: ["] + ["    " + quote(p) for p in quest["desc"]] + ["  ]"]
        lang += [f"  task.{task_id(chapter, quest, i)}.title: {quote(name)}" for i, (name, _) in enumerate(quest["tasks"])]
    return "\n".join(out) + "\n", "{\n" + "\n".join(lang) + "\n}\n"


def quote(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def render_all():
    files = {}
    for chapter in CHAPTERS:
        body, lang = render_chapter(chapter)
        files[f"{QUESTS}chapters/{chapter['file']}.snbt"] = body
        files[f"{QUESTS}lang/en_us/chapters/{chapter['file']}.snbt"] = lang
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="fail if component/ differs from the rendered output")
    args = parser.parse_args()
    files = render_all()
    for name, text in files.items():
        path = COMPONENT / name
        if args.check:
            assert path.read_bytes() == text.encode("utf-8"), f"{name} differs"
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))
    print(("CHECKED " if args.check else "WROTE ") + f"{len(files)} files")


if __name__ == "__main__":
    main()
