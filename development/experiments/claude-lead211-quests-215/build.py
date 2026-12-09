"""Render the Lead 211 Integrated.215 quest chapter (SNBT + English lang) from the content below.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-lead211-quests-215/build.py [--check]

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
    value = int.from_bytes(sha256(("atm10-expanded/lead211-quests-215/" + key).encode()).digest()[:8], "big") & 0x7FFFFFFFFFFFFFFF
    return f"{value:016X}"


def item(item_id, count=1):
    return {"type": "item", "item": item_id, "count": count}


CHECK = {"type": "checkmark"}

CHAPTERS = [
    {
        "file": "atmx_lead211_integrated_215_guides",
        "title": "Integrated.215 Guides",
        "subtitle": "Optional guides to the Diamond Spear refit, the titanium Arc Furnace route, the Moon village Black Eye, the fission meltdown hold, the Amethyst fuel hold, the mace socket tiers and Corrosion Ward.",
        "icon": "minecraft:diamond_spear",
        "order_index": 204,
        "links": [
            ("titanium_anchor", "22B8D57337944D9C", 0, 3),   # original: Titanium Ingot (Modern Industrialization)
            ("fission_anchor", "7E3C84D7FCEC9D52", 0, 9),    # original: Fission Reactor (Mekanism reactors)
            ("furnace_anchor", "2748ACEAB96A5F60", 0, 12),   # original: Iron Furnace (Generators)
            ("atm_mace_anchor", "44D5EDB8711EC7A0", 0, 15),  # original: Allthemodium Mace
            ("vib_mace_anchor", "68E6AE1B9EBCEFFF", 0, 18),  # original: Vibranium Mace
            ("unob_mace_anchor", "0A9D5C5D2F4CDCC3", 0, 21), # original: Unobtainium Mace
        ],
        "quests": [
            {
                "key": "spear_refit", "x": 3, "y": 0, "icon": "minecraft:iron_spear",
                "deps": [],
                "title": "Refit an Iron Spear", "subtitle": "Smithing Table upgrade",
                "desc": [
                    "At a vanilla Smithing Table, put an Immersive Engineering Steel Mechanical Component in the template slot, your Iron Spear in the base slot and one Diamond in the addition slot. All three are consumed and you receive a Diamond Spear.",
                    "The refit costs more than crafting a fresh Diamond Spear. You pay that premium to keep the donor spear's enchantments, wear, name and repair cost. The fresh recipe and the Netherite and Electrum upgrades are unchanged.",
                ],
                "tasks": [("Have an Iron Spear", item("minecraft:iron_spear")), ("Have a Steel Mechanical Component", item("immersiveengineering:component_steel")),
                          ("Have a Diamond", item("minecraft:diamond"))],
            },
            {
                "key": "spear_done", "x": 6, "y": 0, "icon": "minecraft:diamond_spear",
                "deps": ["spear_refit"],
                "title": "Hold the Diamond Spear", "subtitle": "Keep your enchantments",
                "desc": ["Take the finished spear from the Smithing Table. Wear carries over, so a badly worn Iron Spear becomes a Diamond Spear with the same damage out of 1561. A fresh craft is cheaper if the donor is nearly spent."],
                "tasks": [("Have a Diamond Spear", item("minecraft:diamond_spear"))],
            },
            {
                "key": "titanium_melt", "x": 3, "y": 3, "icon": "immersiveengineering:arc_furnace",
                "deps": ["link:titanium_anchor"],
                "title": "Melt Titanium in an Arc Furnace", "subtitle": "Second route to the hot ingot",
                "desc": [
                    "An Immersive Engineering Arc Furnace now melts one Raw Titanium with one Coal Coke Dust additive into a Titanium Hot Ingot and slag. It takes 400 ticks at 1,024 RF/t and wears the electrodes.",
                    "The Modern Industrialization Electric Blast Furnace route is unchanged and still yields more ingots per Raw Titanium. Tick the checkmark once an arc melt has produced a hot ingot.",
                ],
                "tasks": [("Have an Arc Furnace", item("immersiveengineering:arc_furnace")), ("Have a Titanium Hot Ingot", item("modern_industrialization:titanium_hot_ingot")),
                          ("Arc melt completed", CHECK)],
            },
            {
                "key": "titanium_quench", "x": 6, "y": 3, "icon": "modern_industrialization:titanium_ingot",
                "deps": ["titanium_melt"],
                "title": "Quench Under a Heat Frame", "subtitle": "Cool the hot ingot",
                "desc": [
                    "Put the hot ingot in an inventory with a PneumaticCraft Heat Frame below 273 K to cool it into a Titanium Ingot, one for one with no bonus. Each ingot adds heat, so keep the frame refrigerated with ice, a Heat Sink or a Vortex Tube.",
                    "A Vacuum Freezer or Heat Exchanger still works, and the two stages mix freely.",
                ],
                "tasks": [("Have a Heat Frame", item("pneumaticcraft:heat_frame")), ("Have a Titanium Ingot", item("modern_industrialization:titanium_ingot"))],
            },
            {
                "key": "moon_visit", "x": 3, "y": 6, "icon": "ad_astra:tier_1_rocket",
                "deps": [],
                "title": "Visit a Lunarian Village", "subtitle": "Moon surface structures",
                "desc": [
                    "A Tier 1 rocket reaches the Moon. Lunarian villages and the Lunar Tower have blacksmith chests that can now roll an End Remastered Black Eye, a 5% roll like the Overworld shipwreck. Only chests in the Moon dimension use this roll.",
                    "The twelve distinct eyes needed for the End are unchanged, and no player has to visit the Moon. Tick the checkmark once you have opened a village blacksmith chest.",
                ],
                "tasks": [("Have a Tier 1 Rocket", item("ad_astra:tier_1_rocket")), ("Opened a Moon village blacksmith chest", CHECK)],
            },
            {
                "key": "moon_eye", "x": 6, "y": 6, "icon": "endrem:black_eye",
                "deps": ["moon_visit"],
                "title": "Hold a Black Eye", "subtitle": "Optional eye route",
                "desc": ["If a chest gave you a Black Eye, hold it here. Buried treasure, shipwreck treasure and the heated press workshop still give the same eye. An eye you already have counts the same."],
                "tasks": [("Have a Black Eye", item("endrem:black_eye"))],
            },
            {
                "key": "fission_hold", "x": 3, "y": 9, "icon": "mekanismgenerators:fission_reactor_casing",
                "deps": ["link:fission_anchor"],
                "title": "Fission Reactors Do Not Explode", "subtitle": "Meltdowns are off",
                "desc": [
                    "Mekanism Fission Reactor meltdowns are disabled. An over-limit reactor now force-shuts itself off and cannot restart until its damage is back to safe levels, instead of blowing up the land around it.",
                    "Reactor construction, burn, heat, coolant and waste rules are unchanged. Existing reactors keep running. This does not change Mekanism's separate radiation from waste items. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Understood", CHECK)],
            },
            {
                "key": "amethyst_hold", "x": 3, "y": 12, "icon": "minecraft:amethyst_shard",
                "deps": ["link:furnace_anchor"],
                "title": "Amethyst Is Not Generator Fuel", "subtitle": "Iron Furnaces hold",
                "desc": [
                    "An Amethyst Shard no longer burns in an Iron Furnaces Blasting Generator. At 40,000 FE per shard, a Budding Amethyst or an Amethyst Golem could otherwise grow free fuel from a one-time stock.",
                    "Amethyst crafting, Tinted Glass and the other eleven generator fuels are unchanged. Fuel already inside a generator keeps its saved burn. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Understood", CHECK)],
            },
            {
                "key": "mace_atm", "x": 3, "y": 15, "icon": "allthemodium:allthemodium_mace",
                "deps": ["link:atm_mace_anchor"],
                "title": "Allthemodium Mace: Four Sockets", "subtitle": "Mace socket tiers",
                "desc": ["The Allthemodium Mace now takes the Allthemodium weapon socket tier, so the ordinary Sigil of Socketing raises it from two sockets to four. The vanilla mace keeps two. Upgrades keep stored sockets and gems."],
                "tasks": [("Have an Allthemodium Mace", item("allthemodium:allthemodium_mace")), ("Four sockets reached", CHECK)],
            },
            {
                "key": "mace_vib", "x": 3, "y": 18, "icon": "allthemodium:vibranium_mace",
                "deps": ["link:vib_mace_anchor"],
                "title": "Vibranium Mace: Six Sockets", "subtitle": "Mace socket tiers",
                "desc": ["The Vibranium Mace takes the Vibranium weapon tier, so the Sigil of Socketing raises it to six sockets. Gems stay recoverable with the Sigil of Withdrawal."],
                "tasks": [("Have a Vibranium Mace", item("allthemodium:vibranium_mace")), ("Six sockets reached", CHECK)],
            },
            {
                "key": "mace_unob", "x": 3, "y": 21, "icon": "allthemodium:unobtainium_mace",
                "deps": ["link:unob_mace_anchor"],
                "title": "Unobtainium Mace: Eight Sockets", "subtitle": "Mace socket tiers",
                "desc": ["The Unobtainium Mace takes the Unobtainium weapon tier, so the Sigil of Socketing raises it to eight sockets, the same as the sword."],
                "tasks": [("Have an Unobtainium Mace", item("allthemodium:unobtainium_mace")), ("Eight sockets reached", CHECK)],
            },
            {
                "key": "ward_book", "x": 3, "y": 24, "icon": "minecraft:turtle_scute",
                "deps": [],
                "title": "Craft a Corrosion Ward Book", "subtitle": "Acid protection for Netherite Helmets",
                "desc": [
                    "Craft the book from one Book, two Honeycomb, one Turtle Scute and one Netherite Scrap. Put the Honeycomb above and below the book, the Scute on the left and the Scrap on the right. All five items are consumed.",
                    "Turtle Scutes drop when baby turtles grow up.",
                ],
                "tasks": [("Have a Book", item("minecraft:book")), ("Have two Honeycomb", item("minecraft:honeycomb", 2)),
                          ("Have a Turtle Scute", item("minecraft:turtle_scute")), ("Have a Netherite Scrap", item("minecraft:netherite_scrap"))],
            },
            {
                "key": "ward_apply", "x": 6, "y": 24, "icon": "minecraft:netherite_helmet",
                "deps": ["ward_book"],
                "title": "Ward Your Helmet", "subtitle": "Corrosion Ward I",
                "desc": [
                    "Apply the book to a Netherite Helmet in an Iron Anvil or better and pay the XP quote. Rank I is the only rank. It adds protection against acid damage from Goety, Immersive Engineering, NuclearCraft, PneumaticCraft and TFMG.",
                    "It stacks normally with Radiation Attenuation and Shock Ward. Tick the checkmark once the helmet carries it.",
                ],
                "tasks": [("Have a Netherite Helmet", item("minecraft:netherite_helmet")), ("Corrosion Ward I applied", CHECK)],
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
