"""Render the Lead 216 Integrated.216 quest chapter (SNBT + English lang) from the content below.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-lead216-quests/build.py [--check]

The content in CHAPTERS is the only authored source. IDs are deterministic
(sha256 of a stable key, first 8 bytes, top bit cleared). `verify.py` proves
they are unique against the packaged Integrated.214 tree plus the 215 component.
"""
import argparse
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMPONENT = HERE / "component"
QUESTS = "config/ftbquests/quests/"
GROUP = "7151F58F79E0DD2D"  # "ATM10 Expanded Guides"


def stable_id(key):
    value = int.from_bytes(sha256(("atm10-expanded/lead216-quests/" + key).encode()).digest()[:8], "big") & 0x7FFFFFFFFFFFFFFF
    return f"{value:016X}"


def item(item_id, count=1):
    return {"type": "item", "item": item_id, "count": count}


CHECK = {"type": "checkmark"}

CHAPTERS = [
    {
        "file": "atmx_lead216_integrated_216_guides",
        "title": "Integrated.216 Guides",
        "subtitle": "Optional guides to Oritech frame machines and Laser Arm claims, the fission bomb section hold, the armor ward Field Manual entry and the CraftOS Create stress monitor.",
        "icon": "oritech:laser_arm_block",
        "order_index": 205,
        "links": [
            ("hunter_anchor", "01C0DC225CB25A0C", 0, 0),   # original: Hurting Mobs (Oritech hunter addon)
            ("laser_anchor", "35BC118040E7428F", 0, 3),    # original: Enderic Laser (Oritech)
            ("stress_anchor", "48BE7DAC5082044D", 0, 12),  # original: Stress (Create)
        ],
        "quests": [
            {
                "key": "frame_machines", "x": 3, "y": 0, "icon": "oritech:destroyer_block",
                "deps": ["link:hunter_anchor"],
                "title": "Frame Machines Respect Claims", "subtitle": "Destroyer, Placer and Fertilizer",
                "desc": [
                    "The Oritech Destroyer, Placer and Fertilizer work every cell inside a machine frame. A frame built in the wilderness can enclose someone else's claim, so these machines now skip a cell when its chunk is claimed, it is not the machine's own claimed chunk, the owning teams differ and the target team's block-edit mode is not public.",
                    "A machine in the wilderness counts as no team, and allies are not exempt. A team that wants other teams' machines to work in its land sets block edits to public. A skipped cell reports no work, so the head moves on as over an empty cell. The check is active only while FTB Chunks piston protection is on.",
                ],
                "tasks": [("Have a Destroyer Block", item("oritech:destroyer_block")), ("Have a Placer Block", item("oritech:placer_block")),
                          ("Have a Fertilizer Block", item("oritech:fertilizer_block"))],
            },
            {
                "key": "frame_hunter", "x": 6, "y": 0, "icon": "oritech:machine_hunter_addon",
                "deps": ["frame_machines"],
                "title": "Hunter Mode Stops at Claims", "subtitle": "Laser Arm with hunter addons",
                "desc": [
                    "With hunter addons, an Enderic Laser damages living entities far outside its own chunk. It now refuses a target standing in another team's claim under the same rule as the frame machines. The laser drops that target and loads the next one without spending energy.",
                    "The creeper behavior follows the same rule, so creepers in foreign claims are not powered. The rule reads loaded claim data only. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Have a Hunter Addon", item("oritech:machine_hunter_addon")), ("Understood", CHECK)],
            },
            {
                "key": "laser_rule", "x": 3, "y": 3, "icon": "oritech:laser_arm_block",
                "deps": ["link:laser_anchor"],
                "title": "The Laser Arm Claim Rule", "subtitle": "Block targets",
                "desc": [
                    "An Enderic Laser no longer takes a block target inside another team's claim. The ray cast, the area queue and the Target Designator all pass one check, so a protected block is skipped like an out-of-range one and the Designator reports an invalid target.",
                    "A target saved before the land was claimed is dropped without spending energy. The rule is the same as for vanilla pistons under FTB Chunks. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Have an Enderic Laser", item("oritech:laser_arm_block")), ("Understood", CHECK)],
            },
            {
                "key": "fission_bomb", "x": 3, "y": 6, "icon": "nuclearcraft:pu_239_bomb",
                "deps": [],
                "title": "Fission Bombs Keep Sector Records Honest", "subtitle": "Section hold",
                "desc": [
                    "A primed NuclearCraft fission bomb used to replace a whole loaded chunk section at once outside protected chunks, with no block-change hook firing. A surveyed Stellar sector inside the crater could then stay marked valid while its structure was gone.",
                    "The server now clears the cells of the discarded section through the normal block setter just before the swap, so the sector records are invalidated. The crater itself is unchanged. Tick the checkmark once you have read this.",
                ],
                "tasks": [("Understood", CHECK)],
            },
            {
                "key": "wards_manual", "x": 3, "y": 9, "icon": "minecraft:netherite_helmet",
                "deps": [],
                "title": "Read About Armor Wards and Maces", "subtitle": "Field Manual, Operations",
                "desc": [
                    "The Field Manual entry Armor Wards and Mace Sockets, in Operations, lays out one ward per armor piece: Radiation Attenuation and Corrosion Ward on the helmet, Arcane Ward on the chestplate, Impact Ward on Elytra, Shock Ward on leggings and Frost Ward on boots. Elytra and chestplate share the chest slot.",
                    "It also covers the shared 85% protection cap and says that the Allthemodium, Vibranium and Unobtainium maces reach 4, 6 and 8 sockets while the vanilla mace stays at 2. Tick the checkmark once you have read the entry.",
                ],
                "tasks": [("Read the Field Manual entry", CHECK)],
            },
            {
                "key": "stress_monitor", "x": 3, "y": 12, "icon": "create:stressometer",
                "deps": ["link:stress_anchor"],
                "title": "Watch Stress from CraftOS", "subtitle": "atmx_create_stress",
                "desc": [
                    "Attach exactly one Stressometer, and at most one Speedometer, to a computer. Run atmx_create_stress with a side or none and an optional warn level from 50 to 100 (default 90). Once per second it reads stress, capacity and speed, prints changes and drives an optional redstone alarm.",
                    "The alarm turns on at the warn level and off 5 points below. An unreadable or detached gauge turns it on, and Ctrl+T drops it. The program only reads. Tick the checkmark once the monitor is running.",
                ],
                "tasks": [("Have a Stressometer", item("create:stressometer")), ("Have a Computer", item("computercraft:computer_normal")),
                          ("Monitor running", CHECK)],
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
