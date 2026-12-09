"""Render the Integrated.216 quest continuation links (link-only chapters) and validate them.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-lead216-quest01/build.py [--check] [--parser]

Same mechanism as `quest-continuity` (development/experiments/claude-wave-quests): one link-only chapter per original
host group, anchors (original quests, rsquare) on the left, optional guide quests (diamond) on the right. No quests,
tasks, rewards or dependencies are added. The installed set is the Integrated.214 package plus the 215, 216 and 216b
guide components. Rows below are the only authored source.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/experiments/claude-wave-quests"))
import build_continuity as bc  # noqa: E402
import quest_tree  # noqa: E402
import snbt  # noqa: E402

quest_tree.OUTPUT = ROOT / "testing/claude-lead216-quest01"
RECEIPT = ROOT / "reference/audits/integrated-development-candidate-214.json"
SERVER_ZIP = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214/ATM10-Expanded-Server.zip"
SERVER_SHA256 = "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd"
GUIDE_COMPONENTS = ("claude-lead211-quests-215", "claude-lead216-quests", "claude-lead216-quests-b")
COMPONENT = HERE / "component"
QUESTS = bc.QUESTS
LANG_FILE = QUESTS + "lang/en_us/chapters/atmx_continuity_216.snbt"
ORDER_INDEX = 101  # above the existing atmx_continuity_* chapters (100) in every host group
ICON = "minecraft:spyglass"
SUBTITLE = ["Optional Expanded guides added in Integrated.213 to 216 that continue this group's original quests.",
            "Each row reads left to right. Rounded squares are original quests. Diamonds are optional Expanded quests.",
            "Links open the real quest and share its progress. Nothing here locks original progression."]

HOSTS = [
    ("main", "2084F3F6FB861C5B", [
        ("moon_eye", ["61C49BC2B384FB80"], ["237DAEFCE8FFED62", "278021FDA4BF42AC"]),
        ("mace_sockets", ["44D5EDB8711EC7A0", "68E6AE1B9EBCEFFF"], ["4B0802081C6D85D7", "6D290E6AF23B7473", "2C18964BF78EE8C4"]),
    ]),
    ("tech", "2B51AC12041E3F89", [
        ("chunk_loaders", ["31B73D16C0199785"], ["0436D710277CEF3C", "18A35A8D05315E65", "2BC1D48010711902"]),
        ("stress_monitor", ["48BE7DAC5082044D"], ["4C558E707BA1D318", "483FD3F29748EF19"]),
        ("oritech_claims", ["01C0DC225CB25A0C", "35BC118040E7428F"], ["33E0DBAFBA8C4910", "1C4F7B194741DC26", "1DA7FBB0804044EC"]),
        ("fission_holds", ["7E3C84D7FCEC9D52"], ["1036C720FFC7CC8A", "5376748F206D112C"]),
        ("wyvern_plague", ["0AE930BA037DC565"], ["3F48B088370D0D1E", "7FB3EF3E5AFCFD74"]),
        ("duplicator_guard", ["15551AC6C68E12E0"], ["2007C4777705DB88"]),
    ]),
    ("power", "49AECADBA9E79A3B", [
        ("furnace_fuel", ["2748ACEAB96A5F60"], ["7AE533D64325AD54", "06DB3CF38178FC9E"]),
    ]),
    ("resources", "6614EE2378B8AFB9", [
        ("swab_guard", ["39E822440E7D2E04"], ["7622ADFDCB5BED0C"]),
    ]),
    ("exploration", "5A4775CCD6D26C80", [
        ("knightmetal", ["607D592CE102C82E"], ["5928276FB5CC5031", "0876DECB99C00117"]),
        ("seeker_plague", ["7509E4093010EA4C", "5EDB5A2D744CE415"], ["56495CBE04246158", "6E339BFFDDC111F1", "0B3B57C4D1919D10"]),
    ]),
    ("magic", "02FE661031A105D8", [
        ("arcane_brews", ["64D0E66CB4FBEC82", "09D18512037386C1"], ["17787F49BCE0C6A3", "28579EE638BE412B", "2DA8D5DE11A4DE3B"]),
    ]),
    ("mi", "6700DB960E16A321", [
        ("titanium_arc", ["22B8D57337944D9C"], ["6F42624C1EC93223", "33B995ADF19ECB2F"]),
    ]),
    ("gear", "15E5B587D291A4AA", [
        ("weapon_refits", ["2B9AF0D6ED8BA628", "55A9EB63F4964FCF"], ["69DC401508AB51D9", "69DE488D5D17BA04", "02A53188CA4B84D9"]),
        ("shock_ward", ["074EC1E636CD6605"], ["0C5EA269351A5A1B", "0E2324B54793BBE0", "645E507F78853862"]),
        ("corrosion_ward", ["074EC1E636CD6605"], ["09C2D7D59221E5A9", "43F8C75E804FB75C"]),
    ]),
]


def stable_id(key):
    raw = hashlib.sha256(f"atm10-expanded/continuity-216/{key}".encode()).digest()[:8]
    return f"{int.from_bytes(raw) & ((1 << 63) - 1):016X}"


def load_tree(problems):
    problems.check(hashlib.sha256(SERVER_ZIP.read_bytes()).hexdigest() == SERVER_SHA256, "Integrated.214 server ZIP hash differs from the pin")
    tree = quest_tree.load(RECEIPT)
    problems.check(tree.receipt["archive_sha256"]["ATM10-Expanded-Server.zip"] == SERVER_SHA256, "receipt hash differs from the pin")
    for sub in GUIDE_COMPONENTS:
        root_dir = ROOT / "development/experiments" / sub / "component"
        part = {p.relative_to(root_dir).as_posix(): p.read_bytes() for p in root_dir.rglob("*") if p.is_file()}
        problems.check(bool(part) and not set(part) & set(tree.files), f"{sub} missing or already installed")
        tree.files = {**tree.files, **part}
    return quest_tree.index(tree.version, tree.files), tree


def render(composed, problems):
    original = {q.id for q in composed.quests.values() if composed.chapters[q.chapter].group != bc.EXPANDED_GROUP
                and not composed.chapters[q.chapter].file.startswith("atmx_")}
    guide = {q.id for q in composed.quests.values() if composed.chapters[q.chapter].group == bc.EXPANDED_GROUP}
    taken = set(composed.chapters) | set(composed.quests) | set(composed.links) | set(composed.groups)
    for path, raw in composed.files.items():
        if path.startswith(QUESTS + "chapters/"):
            import re
            taken.update(re.findall(r'\bid: "([0-9A-F]{16})"', raw.decode("utf-8")))
    created, files, lang, summary = set(), {}, {}, []
    used_guide = set()

    def new_id(key):
        value = stable_id(key)
        problems.check(value not in taken and value not in created, f"ID collision for {key}")
        created.add(value)
        return value

    for key, group, rows in HOSTS:
        problems.check(group in composed.groups and group != bc.EXPANDED_GROUP, f"{key}: bad group")
        problems.check(all(ORDER_INDEX > c.order_index for c in composed.chapters.values() if c.group == group),
                       f"{key}: order_index {ORDER_INDEX} is not last in its group")
        ident, lines = new_id(f"chapter/{key}"), []
        for r, (row, anchors, conts) in enumerate(rows):
            problems.check(0 < len(anchors) <= 2 and 0 < len(conts) <= 3, f"{row}: anchor/continuation count")
            problems.check(any(composed.chapters[composed.quests[a].chapter].group == group for a in anchors if a in composed.quests),
                           f"{row}: no anchor in host group")
            for a in anchors:
                problems.check(a in original, f"{row}: anchor {a} is not an original quest")
            for c in conts:
                problems.check(c in guide, f"{row}: {c} is not a guide quest")
                q = composed.quests.get(c)
                problems.check(q is not None and q.optional and not q.rewards, f"{row}: {c} must be optional with no rewards")
                used_guide.add(c)
            columns = [(q, 0.0 + i * 1.5, "rsquare") for i, q in enumerate(anchors)] + [(q, 4.0 + i * 1.5, "diamond") for i, q in enumerate(conts)]
            for q, x, shape in columns:
                lines.append(f'\t\t{{ id: "{new_id(f"link/{key}/{row}/{q}")}", linked_quest: "{q}", shape: "{shape}", x: {x:.1f}d, y: {r * 1.5:.1f}d }}')
        name = f"atmx_continuity_216_{key}"
        files[f"{QUESTS}chapters/{name}.snbt"] = (
            "{\n\tdefault_hide_dependency_lines: true\n"
            f'\tfilename: "{name}"\n\tgroup: "{group}"\n\ticon: {{ id: "{ICON}" }}\n'
            f'\tid: "{ident}"\n\torder_index: {ORDER_INDEX}\n\tprogression_mode: "flexible"\n\tquest_links: [\n'
            + "\n".join(lines) + "\n\t]\n\tquests: []\n}\n")
        lang[f"chapter.{ident}.title"] = "Expanded Continuations II"
        lang[f"chapter.{ident}.chapter_subtitle"] = SUBTITLE
        summary.append({"key": key, "chapter_id": ident, "group": group, "rows": len(rows), "links": len(lines)})
    files[LANG_FILE] = "{\n" + "\n".join(f"\t{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(lang.items())) + "\n}\n"
    return {p: t.encode("utf-8") for p, t in files.items()}, summary, used_guide, guide


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--parser", action="store_true")
    args = ap.parse_args()
    problems = bc.Problems()
    composed, tree = load_tree(problems)
    files, summary, used, guide = render(composed, problems)
    for raw in files.values():
        snbt.loads(raw.decode("utf-8"))
    tree = composed
    after, cycles = bc.graph_checks(tree, files, problems)
    report = {"version": tree.version, "server_zip_sha256": SERVER_SHA256, "hosts": summary,
              "links": sum(h["links"] for h in summary), "guide_quests_linked": len(used), "guide_quests_total": len(guide),
              "composed": {"chapters": len(after.chapters), "quests": len(after.quests), "links": len(after.links)},
              "files_sha256": {p: hashlib.sha256(r).hexdigest() for p, r in sorted(files.items())}}
    if args.parser and not problems:
        report["locked_parser"] = bc.locked_parser(tree, files, problems)
        c = report["locked_parser"]["counts"]
        problems.check(c["quest"] == len(composed.quests) and c["link"] == len(after.links), "locked parser counts differ")
    if args.check:
        for p, raw in files.items():
            problems.check((COMPONENT / p).is_file() and (COMPONENT / p).read_bytes() == raw, f"differs: {p}")
        stale = {p.relative_to(COMPONENT).as_posix() for p in COMPONENT.rglob("*.snbt")} - files.keys() if COMPONENT.exists() else set()
        problems.check(not stale, f"stale files {sorted(stale)}")
    elif not problems:
        for p, raw in files.items():
            (COMPONENT / p).parent.mkdir(parents=True, exist_ok=True)
            (COMPONENT / p).write_bytes(raw)
    report["status"] = "FAILED" if problems else "PASSED"
    report["problems"] = list(problems)
    print(json.dumps(report, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
