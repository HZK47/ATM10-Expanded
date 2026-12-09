"""Render the Lead 211 quest chapters (SNBT + English lang) from the content below.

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
    value = int.from_bytes(sha256(("atm10-expanded/lead211-quests/" + key).encode()).digest()[:8], "big") & 0x7FFFFFFFFFFFFFFF
    return f"{value:016X}"


def item(item_id, count=1):
    return {"type": "item", "item": item_id, "count": count}


CHECK = {"type": "checkmark"}

CHAPTERS = [
    {
        "file": "atmx_lead211_plague_weapon_routes",
        "title": "Plague Bringer Weapon Routes",
        "subtitle": "Optional guide to the Seeker Bow, Wyvern Bow and Cataclysm Laser Gatling delivery rules.",
        "icon": "twilightforest:seeker_bow",
        "order_index": 200,
        "links": [
            ("seeker_anchor", "7509E4093010EA4C", 0, 0),   # original: Seeker Bow (Twilight Forest)
            ("wyvern_anchor", "0AE930BA037DC565", 0, 3),   # original: Wyvern Bow (Draconic Evolution)
            ("gatling_anchor", "5EDB5A2D744CE415", 0, 6),  # original: Laser Gatling (Cataclysm)
        ],
        "quests": [
            {
                "key": "seeker_refit", "x": 3, "y": 0, "icon": "twilightforest:seeker_bow",
                "deps": ["link:seeker_anchor"],
                "title": "Refit a Plague Seeker Bow", "subtitle": "Twilight Forest Seeker Bow",
                "desc": [
                    "Take the native Seeker Bow from a Snow Queen, or refit your Triple Bow at a Smithing Table with an Ice Bomb and Alpha Yeti Fur. Then apply Plague Bringer through the normal supported bow enchanting path.",
                    "Triple, Ice and Ender bows keep their previous Plague behavior. Tick the checkmark once the Seeker Bow carries Plague Bringer.",
                ],
                "tasks": [("Have a Seeker Bow", item("twilightforest:seeker_bow")), ("Plague Bringer applied", CHECK)],
            },
            {
                "key": "seeker_fire", "x": 6, "y": 0, "icon": "minecraft:arrow",
                "deps": ["seeker_refit"],
                "title": "Draw Fully, Then Fire", "subtitle": "One use per eligible arrow",
                "desc": [
                    "Hold the bow in the main hand and draw it for at least 20 ticks, then fire a regular arrow from your inventory or the offhand ammunition slot. The first accepted direct hit from that arrow can use Plague Bringer once.",
                    "Short draws, offhand weapon releases, unpaid Infinity arrows, tipped or spectral arrows and fake players do not qualify. An arrow that is unloaded loses its eligibility, and reconnecting does not transfer it. Tick the checkmark when you have fired one.",
                ],
                "tasks": [("Fire a fully drawn arrow", CHECK)],
            },
            {
                "key": "wyvern_apply", "x": 3, "y": 3, "icon": "draconicevolution:wyvern_bow",
                "deps": ["link:wyvern_anchor"],
                "title": "Plague on a Wyvern Bow", "subtitle": "Draconic Evolution Wyvern Bow",
                "desc": [
                    "Apply a legitimately obtained Plague Bringer book to a Wyvern Bow at a suitable anvil. Supply arrows and charge the bow normally.",
                    "Other bow tiers keep their current rules. Tick the checkmark when the book is on the bow.",
                ],
                "tasks": [("Have a Wyvern Bow", item("draconicevolution:wyvern_bow")), ("Plague Bringer applied", CHECK)],
            },
            {
                "key": "wyvern_fire", "x": 6, "y": 3, "icon": "minecraft:spectral_arrow",
                "deps": ["wyvern_apply"],
                "title": "Release It Yourself", "subtitle": "Pays the normal energy cost",
                "desc": [
                    "Hold the bow in the main hand, draw it to its current native charge time and release it yourself. The firing stack pays the ordinary energy cost, and the first accepted Wyvern Arrow hit that lowers a target's health can run Plague Bringer.",
                    "An arrow that pierces several targets cannot repeat the effect. Early releases, auto-fire and arrows reloaded after a restart only do ordinary damage. Tick the checkmark after a charged shot.",
                ],
                "tasks": [("Fire a fully charged shot", CHECK)],
            },
            {
                "key": "gatling_hold", "x": 3, "y": 6, "icon": "cataclysm:laser_gatling",
                "deps": ["link:gatling_anchor"],
                "title": "Lasers Do Not Borrow Plague", "subtitle": "Cataclysm Laser Gatling",
                "desc": [
                    "The Laser Gatling beam is owned by you and lands later. Switching to a Plague Bringer weapon after firing no longer lets that beam apply Plague Bringer.",
                    "The beam's own hit, damage, fire and other enchantments are unchanged, and ordinary melee hits and the mace route keep their rules. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Have a Laser Gatling", item("cataclysm:laser_gatling")), ("Understood", CHECK)],
            },
        ],
    },
    {
        "file": "atmx_lead211_goety_arcane_brews",
        "title": "Goety Arcane Brews",
        "subtitle": "Optional soul-powered Mana Regeneration and Spell Damage bottles from Ars Nouveau plants.",
        "icon": "ars_nouveau:magebloom",
        "order_index": 201,
        "links": [
            ("ars_anchor", "64D0E66CB4FBEC82", 0, 0),      # original: Ars Nouveau Spell Books
            ("pylons_anchor", "09D18512037386C1", 12, 3),  # original: Pylons Potion Filter
        ],
        "quests": [
            {
                "key": "gather", "x": 3, "y": 0, "icon": "ars_nouveau:sourceberry_bush",
                "deps": ["link:ars_anchor"],
                "title": "Gather Ars Plants", "subtitle": "Sourceberry and Magebloom",
                "desc": [
                    "Goety's Witch's Cauldron can brew with two Ars Nouveau plants. Sourceberry Bush gives Mana Regeneration and Magebloom gives Spell Damage.",
                    "Collect at least one of each to try both recipes.",
                ],
                "tasks": [("Have a Sourceberry Bush", item("ars_nouveau:sourceberry_bush")), ("Have a Magebloom", item("ars_nouveau:magebloom"))],
            },
            {
                "key": "cauldron", "x": 6, "y": 0, "icon": "goety:witch_cauldron",
                "deps": ["gather"],
                "title": "Heat a Witch's Cauldron", "subtitle": "Goety brewing",
                "desc": [
                    "Use a heated Goety Witch's Cauldron (the Brew Cauldron). The recipes spend soul energy on top of the plant. The Ars Brewing Stand recipes are unchanged.",
                ],
                "tasks": [("Have a Witch's Cauldron", item("goety:witch_cauldron"))],
            },
            {
                "key": "mana_regen", "x": 3, "y": 3, "icon": "ars_nouveau:sourceberry_bush",
                "deps": ["cauldron"],
                "title": "Brew Mana Regeneration", "subtitle": "Sourceberry Bush",
                "desc": [
                    "A Sourceberry Bush adds three minutes of Mana Regeneration for 25 extra souls and no extra capacity. Longer brews can reach eight minutes at level I.",
                    "Tick the checkmark after you have bottled one.",
                ],
                "tasks": [("Bottle Mana Regeneration", CHECK)],
            },
            {
                "key": "spell_damage", "x": 6, "y": 3, "icon": "ars_nouveau:magebloom",
                "deps": ["cauldron"],
                "title": "Brew Spell Damage", "subtitle": "Magebloom",
                "desc": [
                    "Magebloom adds 90 seconds of Spell Damage for 50 extra souls and two capacity.",
                    "Tick the checkmark after you have bottled one.",
                ],
                "tasks": [("Bottle Spell Damage", CHECK)],
            },
            {
                "key": "limits", "x": 9, "y": 3, "icon": "minecraft:clock",
                "deps": ["mana_regen", "spell_damage"],
                "title": "Know the Strength Limits", "subtitle": "Level II and duration ceilings",
                "desc": [
                    "These two effects stay within the Ars limits when bottled by Goety. Level I lasts up to 9,600 ticks and level II up to 3,600 ticks. One strength augment gives level II.",
                    "Further augments can still strengthen other effects in a mixed bottle, and the Pylons potion filter keeps its usual limits.",
                ],
                "tasks": [("Understood", CHECK)],
            },
        ],
    },
    {
        "file": "atmx_lead211_free_chunk_loaders_closed",
        "title": "Free Chunk Loaders Are Closed",
        "subtitle": "Optional guide to loaders that no longer force-load, and the paid Stabilizer that replaces them.",
        "icon": "mekanism:dimensional_stabilizer",
        "order_index": 202,
        "links": [
            ("stabilizer_anchor", "4A361B5203F6604C", 12, 0),  # project quest: One Stabilizer, One Furnace (paid-chunk-furnace-commissioning)
        ],
        "quests": [
            {
                "key": "ae2", "x": 0, "y": 0, "icon": "ae2:spatial_anchor",
                "deps": [],
                "title": "AE2 Spatial Anchors", "subtitle": "No longer force-loads",
                "desc": [
                    "An AE2 Spatial Anchor no longer force-loads the chunks of its grid, and it no longer holds them ticking for its power cost.",
                    "Use a paid Dimensional Stabilizer when you need a chunk to keep working. Your machines still run while you are nearby. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Spatial Anchor understood", CHECK)],
            },
            {
                "key": "compact", "x": 3, "y": 0, "icon": "minecraft:ender_chest",
                "deps": [],
                "title": "Compact Machines Chunkloader Upgrade", "subtitle": "No longer force-loads",
                "desc": [
                    "The Compact Machines room chunkloader upgrade no longer force-loads the room's chunks, either when inserted or when the server starts.",
                    "Use a paid Dimensional Stabilizer when you need a chunk to keep working. Your machines still run while you are nearby. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Chunkloader Upgrade understood", CHECK)],
            },
            {
                "key": "carts", "x": 6, "y": 0, "icon": "stevescarts:module_chunk_loader",
                "deps": [],
                "title": "Steve's Carts Chunk Loader", "subtitle": "No longer force-loads",
                "desc": [
                    "A cart carrying the Chunk Loader module no longer force-loads the area around it, and stale saved cart tickets no longer reattach at start.",
                    "Use a paid Dimensional Stabilizer when you need a chunk to keep working. Your machines still run while you are nearby. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Chunk Loader module understood", CHECK)],
            },
            {
                "key": "ars", "x": 0, "y": 3, "icon": "minecraft:lodestone",
                "deps": [],
                "title": "Ars Additions Arcane Permanence", "subtitle": "No longer force-loads",
                "desc": [
                    "The Ritual of Arcane Permanence no longer force-loads chunks around its brazier while you are online.",
                    "Use a paid Dimensional Stabilizer when you need a chunk to keep working. Your machines still run while you are nearby. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Arcane Permanence understood", CHECK)],
            },
            {
                "key": "goety", "x": 3, "y": 3, "icon": "goety:arca",
                "deps": [],
                "title": "Goety Block Loaders", "subtitle": "No longer force-loads",
                "desc": [
                    "Goety block chunk loaders, such as the Arca, no longer force-load chunks. Servants follow their own settings, and the Pithos trap keeps its trigger-only behaviour.",
                    "Use a paid Dimensional Stabilizer when you need a chunk to keep working. Your machines still run while you are nearby. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Goety block loaders understood", CHECK)],
            },
            {
                "key": "drones", "x": 6, "y": 3, "icon": "pneumaticcraft:chunkloader_upgrade",
                "deps": [],
                "title": "PneumaticCraft Drone Chunkloading", "subtitle": "No longer force-loads",
                "desc": [
                    "PneumaticCraft Drones and Programmable Controllers with the Chunkloader upgrade no longer force-load chunks.",
                    "Use a paid Dimensional Stabilizer when you need a chunk to keep working. Your machines still run while you are nearby. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Drone chunkloading understood", CHECK)],
            },
            {
                "key": "stabilizer", "x": 9, "y": 0, "icon": "mekanism:dimensional_stabilizer",
                "deps": ["ae2", "compact", "carts", "ars", "goety", "drones"],
                "title": "Use the Paid Stabilizer", "subtitle": "One Stabilizer, One Furnace",
                "desc": [
                    "Free native chunk loaders are closed. Keep a site working with a Dimensional Stabilizer and the paid chunk system instead.",
                    "The linked quest, One Stabilizer, One Furnace, walks you through a measured setup, its power and permissions, and the shutdown. Tick the checkmark when you have read it.",
                ],
                "tasks": [("Paid Stabilizer path understood", CHECK)],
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
