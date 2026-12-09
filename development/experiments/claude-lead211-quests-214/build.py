"""Render the Lead 211 Integrated.214 quest chapter (SNBT + English lang) from the content below.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-lead211-quests/build.py [--check]

The content in CHAPTERS is the only authored source. IDs are deterministic
(sha256 of a stable key, first 8 bytes, top bit cleared). `verify.py` proves
they are unique against the packaged Integrated.211 tree.
"""
import argparse
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPONENT = HERE / "component"
QUESTS = "config/ftbquests/quests/"
GROUP = "7151F58F79E0DD2D"  # "ATM10 Expanded Guides"


def stable_id(key):
    value = int.from_bytes(sha256(("atm10-expanded/lead211-quests-214/" + key).encode()).digest()[:8], "big") & 0x7FFFFFFFFFFFFFFF
    return f"{value:016X}"


def item(item_id, count=1):
    return {"type": "item", "item": item_id, "count": count}


CHECK = {"type": "checkmark"}

CHAPTERS = [
    {
        "file": "atmx_lead211_integrated_214_guides",
        "title": "Integrated.214 Guides",
        "subtitle": "Optional guides to the Knightmetal Axe refit, Shock Ward, the CraftOS stress monitor and the boss Masher guards.",
        "icon": "twilightforest:knightmetal_axe",
        "order_index": 203,
        "links": [
            ("knight_anchor", "607D592CE102C82E", 0, 0),    # original: Knightmetal Tools (Twilight Forest)
            ("armor_anchor", "074EC1E636CD6605", 0, 3),     # original: Netherite Armor (Basic Armor)
            ("stress_anchor", "48BE7DAC5082044D", 0, 6),    # original: Stress (Create)
            ("spawner_anchor", "39E822440E7D2E04", 0, 9),   # original: Entity Spawner (Mob Grinding Utils)
            ("duplicator_anchor", "15551AC6C68E12E0", 0, 12),  # original: Mob Duplicator (Industrial Foregoing)
        ],
        "quests": [
            {
                "key": "axe_refit", "x": 3, "y": 0, "icon": "twilightforest:knightmetal_ring",
                "deps": ["link:knight_anchor"],
                "title": "Refit an Ironwood Axe", "subtitle": "Smithing Table upgrade",
                "desc": [
                    "At a Smithing Table, put an Armor Shard Cluster in the template slot, your Ironwood Axe in the base slot and one Knightmetal Loop in the addition slot. All three are consumed and you receive a Knightmetal Axe.",
                    "The refit costs five Knightmetal ingot-equivalents plus the donor axe, two more than crafting a fresh axe. You pay that premium to keep the donor's existing work. Nine Armor Shards make a cluster, and four Knightmetal Ingots make a Loop.",
                ],
                "tasks": [("Have an Ironwood Axe", item("twilightforest:ironwood_axe")), ("Have an Armor Shard Cluster", item("twilightforest:armor_shard_cluster")),
                          ("Have a Knightmetal Loop", item("twilightforest:knightmetal_ring"))],
            },
            {
                "key": "axe_done", "x": 6, "y": 0, "icon": "twilightforest:knightmetal_axe",
                "deps": ["axe_refit"],
                "title": "Hold the Knightmetal Axe", "subtitle": "Mid-tier heavy weapon",
                "desc": ["Take the finished axe from the Smithing Table. The ordinary Knightmetal Axe craft and the Loop's other uses are unchanged."],
                "tasks": [("Have a Knightmetal Axe", item("twilightforest:knightmetal_axe"))],
            },
            {
                "key": "ward_book", "x": 3, "y": 3, "icon": "minecraft:lightning_rod",
                "deps": ["link:armor_anchor"],
                "title": "Craft a Shock Ward Book", "subtitle": "Energy protection for Netherite Leggings",
                "desc": [
                    "Craft the book from one Book, one Trident, two Lightning Rods and one Netherite Scrap. Put the rods above and below the book, the Trident on the left and the Scrap on the right. All five items are consumed.",
                    "Tridents drop from Drowned equipment. Any Trident matches, including an enchanted one, so use a spare.",
                ],
                "tasks": [("Have a Trident", item("minecraft:trident")), ("Have two Lightning Rods", item("minecraft:lightning_rod", 2)),
                          ("Have a Netherite Scrap", item("minecraft:netherite_scrap"))],
            },
            {
                "key": "ward_apply", "x": 6, "y": 3, "icon": "minecraft:netherite_leggings",
                "deps": ["ward_book"],
                "title": "Ward Your Leggings", "subtitle": "Shock Ward I",
                "desc": [
                    "Apply the book to Netherite Leggings in an Iron Anvil or better and pay the XP quote. Rank I is the only rank. Protection, Blast Protection, Mending and Unbreaking stay compatible.",
                    "Worn on the legs, it adds protection against lightning and other warded shock damage. Tick the checkmark once the leggings carry it.",
                ],
                "tasks": [("Have Netherite Leggings", item("minecraft:netherite_leggings")), ("Shock Ward I applied", CHECK)],
            },
            {
                "key": "stress_attach", "x": 3, "y": 6, "icon": "create:stressometer",
                "deps": ["link:stress_anchor"],
                "title": "Attach a Stressometer to a Computer", "subtitle": "CraftOS monitor",
                "desc": [
                    "Place a Computer next to a Create Stressometer on your kinetic network. A Speedometer is optional. Attach at most one of each, using a Wired Modem if they are not adjacent.",
                ],
                "tasks": [("Have a Stressometer", item("create:stressometer")), ("Gauge attached to a computer", CHECK)],
            },
            {
                "key": "stress_run", "x": 6, "y": 6, "icon": "computercraft:computer_normal",
                "deps": ["stress_attach"],
                "title": "Run the Stress Monitor", "subtitle": "atmx_create_stress",
                "desc": [
                    "Run atmx_create_stress back 90 on the computer. It prints the stress and speed readout, raises a redstone signal on its back side at 90% load and drops it at 85%. Use none instead of a side to read without an alarm.",
                    "It only reads Create. An unreadable gauge turns the alarm on, and Ctrl+T drops it. Tick the checkmark once it runs.",
                ],
                "tasks": [("Monitor running", CHECK)],
            },
            {
                "key": "masher_guard", "x": 3, "y": 9, "icon": "mob_grinding_utils:entity_spawner",
                "deps": ["link:spawner_anchor"],
                "title": "Bosses Cannot Be Swabbed", "subtitle": "Mob Masher guard",
                "desc": [
                    "Bosses in the common boss tag can no longer be swabbed with a Mob Swab or spawned from an Entity Spawner, and earlier swabs of them are refused too. That keeps a Mob Masher with Looting from reproducing boss drops without a fight.",
                    "Ordinary mobs are unchanged. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Understood", CHECK)],
            },
            {
                "key": "duplicator_guard", "x": 3, "y": 12, "icon": "industrialforegoing:mob_duplicator",
                "deps": ["link:duplicator_anchor"],
                "title": "Bosses Cannot Be Duplicated", "subtitle": "Industrial Foregoing guard",
                "desc": [
                    "The Mob Imprisonment Tool already refuses bosses. The Mob Duplicator now also refuses any stored boss, even one that reached a tool by another route.",
                    "Ordinary mobs are unchanged. Tick the checkmark once you have read this.",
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
