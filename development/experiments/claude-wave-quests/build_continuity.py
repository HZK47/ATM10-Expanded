"""Render and validate the Expanded Continuations quest chapters.

Reads continuity_map.json and the exact effective quest tree of a packaged
integrated candidate. Writes one link-only chapter per original chapter group
into component/ and checks the result against the tree:

  py -3.13 -B development/experiments/claude-wave-quests/build_continuity.py \
      reference/audits/integrated-development-candidate-205.json [--check] [--parser]

--check   compare the rendered files with component/ instead of writing them.
--parser  also parse the composed tree with the locked FTB Library parser.

The chapters add no quests, tasks, rewards or dependencies, and they do not
edit any original or component-owned file.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile, ZIP_DEFLATED

import quest_tree
import snbt

LANE = quest_tree.LANE
MAP = LANE / "continuity_map.json"
COMPONENT = LANE / "component"
QUESTS = quest_tree.QUESTS
LANG_FILE = QUESTS + "lang/en_us/chapters/atmx_continuity.snbt"
EXPANDED_GROUP = "7151F58F79E0DD2D"
SHAPES = {"circle", "square", "rsquare", "diamond", "pentagon", "hexagon", "octagon", "heart", "gear"}
MAX_ANCHORS, MAX_CONTINUATIONS = 2, 3
# Row layout in quest-grid units: anchors on the left, continuations on the right.
ANCHOR_X, CONTINUATION_X, STEP_X, STEP_Y = 0.0, 4.0, 1.5, 1.5


def stable_id(key):
    """Deterministic 63-bit FTB object ID, the same scheme as stage_quest_navigation."""
    raw = hashlib.sha256(f"atm10-expanded/continuity/{key}".encode()).digest()[:8]
    return f"{int.from_bytes(raw) & ((1 << 63) - 1):016X}"


def chapter_file(key):
    return f"atmx_continuity_{key}"


def entry_quests(tree, chapter):
    """Quests of a chapter that have no prerequisite inside the same chapter."""
    inside = set(chapter.quests)
    return [quest for quest in chapter.quests
            if not inside.intersection(tree.quests[quest].dependencies)]


class Problems(list):
    def check(self, condition, message):
        if not condition:
            self.append(message)


def plan_rows(tree, spec, problems):
    """Resolve the map into concrete link rows and record every violation."""
    expanded = {c.file.removesuffix(".snbt"): c for c in tree.chapters.values()
                if c.group == EXPANDED_GROUP and c.quests}
    original_ids = {q.id for q in tree.quests.values() if tree.chapters[q.chapter].group != EXPANDED_GROUP}
    seen_chapters, hosts = {}, []
    for host in spec["hosts"]:
        key, group = host["key"], host["group"]
        problems.check(re.fullmatch(r"[a-z]+", key) is not None, f"Invalid host key {key}")
        problems.check(group in tree.groups and group != EXPANDED_GROUP, f"{key}: {group} is not an original group")
        rows = []
        for row in host["rows"]:
            name = row["chapter"]
            chapter = expanded.get(name)
            problems.check(chapter is not None, f"{key}: {name} is not an Expanded chapter with quests")
            problems.check(name not in seen_chapters, f"{name} is mapped twice")
            seen_chapters[name] = key
            anchors = row["anchors"]
            problems.check(0 < len(anchors) <= MAX_ANCHORS, f"{name}: use 1 to {MAX_ANCHORS} anchors")
            problems.check(
                any(a in tree.quests and tree.chapters[tree.quests[a].chapter].group == group for a in anchors),
                f"{name}: no anchor belongs to host group {group}")
            for anchor in anchors:
                problems.check(anchor in original_ids, f"{name}: anchor {anchor} is not an original quest")
            if chapter is None:
                continue
            continuations = entry_quests(tree, chapter)
            problems.check(0 < len(continuations) <= MAX_CONTINUATIONS,
                           f"{name}: {len(continuations)} entry quests, expected 1 to {MAX_CONTINUATIONS}")
            for quest in continuations:
                problems.check(tree.quests[quest].optional, f"{name}: continuation {quest} is not optional")
            # The Field Manual entry states that Expanded workshop quests give no rewards.
            for quest in chapter.quests:
                problems.check(not tree.quests[quest].rewards, f"{name}: quest {quest} has rewards; update the manual")
            rows.append({"chapter": name, "anchors": anchors, "continuations": continuations[:MAX_CONTINUATIONS]})
        problems.check(bool(rows), f"{key}: host has no rows")
        hosts.append({"key": key, "group": group, "rows": rows})
    for item in spec["expanded_only"]:
        name = item["chapter"]
        problems.check(name in expanded, f"Expanded-only {name} is not an Expanded chapter with quests")
        problems.check(name not in seen_chapters, f"{name} is both hosted and Expanded-only")
        problems.check(bool(item.get("reason")), f"{name}: Expanded-only entry needs a reason")
        seen_chapters[name] = None
    missing = sorted(set(expanded) - set(seen_chapters))
    problems.check(not missing, f"Expanded chapters missing from the map: {missing}")
    host_keys = {host["key"]: host["group"] for host in spec["hosts"]}
    for entry in spec["pending_integrations"]:
        label = f"pending {entry['lane']}"
        problems.check(entry["status"].startswith("pending"), f"{label}: status must start with 'pending'")
        problems.check(not {"continuations", "quests", "chapter"} & entry.keys(),
                       f"{label}: pending entries carry no quest IDs")
        if entry["host"] is not None:
            problems.check(entry["host"] in host_keys, f"{label}: unknown host {entry['host']}")
            anchor = tree.quests.get(entry["anchor"])
            problems.check(anchor is not None and anchor.id in original_ids,
                           f"{label}: anchor {entry['anchor']} is not an original quest")
            problems.check(anchor is not None and tree.chapters[anchor.chapter].group == host_keys.get(entry["host"]),
                           f"{label}: anchor {entry['anchor']} is outside host group")
    return hosts


def render(tree, spec, hosts, problems):
    style = spec["chapter"]
    for shape in (style["anchor_shape"], style["continuation_shape"]):
        problems.check(shape in SHAPES, f"Unsupported link shape {shape}")
    problems.check(style["anchor_shape"] != style["continuation_shape"], "Anchors and continuations need different shapes")
    problems.check(re.fullmatch(r"[a-z0-9_]+:[a-z0-9_/]+", style["icon"]) is not None, "Invalid icon")
    taken = set(tree.chapters) | set(tree.quests) | set(tree.links) | set(tree.groups)
    for path, raw in tree.files.items():
        if path.startswith(QUESTS + "chapters/"):
            taken.update(re.findall(r'\bid: "([0-9A-F]{16})"', raw.decode("utf-8")))
    created, files, translations = set(), {}, {}

    def new_id(key):
        identifier = stable_id(key)
        problems.check(identifier not in taken and identifier not in created, f"ID collision for {key}: {identifier}")
        created.add(identifier)
        return identifier

    for host in hosts:
        key, group = host["key"], host["group"]
        identifier = new_id(f"chapter/{key}")
        problems.check(all(style["order_index"] > c.order_index for c in tree.chapters.values() if c.group == group),
                       f"{key}: order_index does not place the chapter last in its group")
        lines = []
        for row_index, row in enumerate(host["rows"]):
            y = row_index * STEP_Y
            columns = [(quest, ANCHOR_X + i * STEP_X, style["anchor_shape"]) for i, quest in enumerate(row["anchors"])]
            columns += [(quest, CONTINUATION_X + i * STEP_X, style["continuation_shape"])
                        for i, quest in enumerate(row["continuations"])]
            for quest, x, shape in columns:
                link = new_id(f"link/{key}/{row['chapter']}/{quest}")
                lines.append(f'\t\t{{ id: "{link}", linked_quest: "{quest}", shape: "{shape}", x: {x:.1f}d, y: {y:.1f}d }}')
        name = chapter_file(key)
        files[f"{QUESTS}chapters/{name}.snbt"] = (
            "{\n\tdefault_hide_dependency_lines: true\n"
            f'\tfilename: "{name}"\n\tgroup: "{group}"\n\ticon: {{ id: "{style["icon"]}" }}\n'
            f'\tid: "{identifier}"\n\torder_index: {style["order_index"]}\n'
            '\tprogression_mode: "flexible"\n\tquest_links: [\n' + "\n".join(lines) + "\n\t]\n\tquests: []\n}\n"
        )
        translations[f"chapter.{identifier}.title"] = style["title"]
        translations[f"chapter.{identifier}.chapter_subtitle"] = style["subtitle"]
    files[LANG_FILE] = "{\n" + "\n".join(
        f"\t{key}: {json.dumps(value, ensure_ascii=False)}" for key, value in sorted(translations.items())
    ) + "\n}\n"
    return {path: text.encode("utf-8") for path, text in files.items()}


def graph_checks(tree, files, problems):
    """Whole-tree invariants that the continuation chapters must keep true."""
    composed = quest_tree.index(tree.version, {**tree.files, **files})
    expanded = {c.id for c in composed.chapters.values() if c.group == EXPANDED_GROUP or c.file.startswith("atmx_")}
    gated = [(q.id, d) for q in composed.quests.values() if q.chapter not in expanded
             for d in q.dependencies if d in composed.quests and composed.quests[d].chapter in expanded]
    problems.check(not gated, f"Original quests depend on Expanded quests: {gated}")
    problems.check(len(composed.quests) == len(tree.quests), "Quest count changed")
    problems.check(all(composed.quests[q].dependencies == tree.quests[q].dependencies for q in tree.quests),
                   "A quest dependency changed")
    for link in composed.links.values():
        problems.check(link["target"] in composed.quests, f"Link target {link['target']} does not exist")
    # Iterative depth-first search for dependency cycles over the whole tree.
    state, cycles = {}, []
    for start in composed.quests:
        if start in state:
            continue
        stack = [(start, iter(composed.quests[start].dependencies))]
        state[start] = 1
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                state[node] = 2
                stack.pop()
            elif child in composed.quests:
                if state.get(child) == 1:
                    cycles.append((node, child))
                elif child not in state:
                    state[child] = 1
                    stack.append((child, iter(composed.quests[child].dependencies)))
    problems.check(not cycles, f"Dependency cycles: {cycles[:5]}")
    return composed, len(cycles)


def locked_parser(tree, files, problems):
    """Parse the composed tree with the project's locked FTB Library fixture."""
    sys.path.insert(0, str(quest_tree.TOOLS))
    from audit_original_quests import read_records, run_parser

    work = quest_tree.OUTPUT / "parser" / tree.version
    if work.exists():
        raise ValueError(f"Remove the previous parser run first: {work}")
    work.mkdir(parents=True)
    sample = work / "composed-quests.zip"
    with ZipFile(sample, "x", ZIP_DEFLATED) as archive:
        for name, raw in sorted({**tree.files, **files}.items()):
            if name.startswith(QUESTS):
                archive.writestr(name, raw)
    source = run_parser(work / "run", archive=sample)
    rows = read_records(work / "run")
    counts = {kind: sum(row[0] == kind for row in rows) for kind in ("group", "chapter", "quest", "link")}
    problems.check(counts["quest"] == len(tree.quests), "Locked parser quest count differs")
    return {"source": source, "counts": counts}


MANUAL = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
MANUAL_ENTRY = MANUAL + "entries/quest_book_continuations.json"


def manual_checks(tree, hosts, problems):
    """Check the Field Manual entry against the packaged manual and the rendered hosts."""
    server = quest_tree.ROOT / tree.receipt["archive_directory"] / "ATM10-Expanded-Server.zip"
    with ZipFile(server) as archive:
        packaged = {name.removeprefix("overlay/") for name in archive.namelist() if name.startswith("overlay/" + MANUAL)}
    entry = json.loads((COMPONENT / MANUAL_ENTRY).read_text(encoding="utf-8"))
    problems.check(MANUAL_ENTRY not in packaged, "The manual entry name already exists in the package")
    category = entry["category"].removeprefix("atm10expanded:")
    problems.check(f"{MANUAL}categories/{category}.json" in packaged, f"Unknown manual category {category}")
    text = " ".join(page.get("text", "") for page in entry["pages"])
    for target in re.findall(r"\$\(l:atm10expanded:([a-z0-9_]+)\)", text):
        problems.check(f"{MANUAL}entries/{target}.json" in packaged, f"Manual link target missing: {target}")
    first = entry["pages"][0]["text"]
    for host in hosts:
        problems.check(tree.group_titles[host["group"]] in first, f"Manual page 1 omits {tree.group_titles[host['group']]}")
    problems.check(all(len(page.get("text", "")) <= 400 for page in entry["pages"]), "A manual page exceeds 400 characters")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--parser", action="store_true")
    args = parser.parse_args()
    spec = json.loads(MAP.read_text(encoding="utf-8"))
    tree = quest_tree.load(args.receipt)
    if tree.version != spec["baseline"]:
        parser.error(f"Map baseline {spec['baseline']} differs from receipt {tree.version}")
    problems = Problems()
    hosts = plan_rows(tree, spec, problems)
    files = render(tree, spec, hosts, problems)
    composed, _ = graph_checks(tree, files, problems)
    manual_checks(tree, hosts, problems)
    for path, raw in files.items():
        snbt.loads(raw.decode("utf-8"))
    report = {
        "version": tree.version,
        "archive_sha256": tree.receipt["archive_sha256"],
        "map_sha256": hashlib.sha256(MAP.read_bytes()).hexdigest(),
        "files_sha256": {path: hashlib.sha256(raw).hexdigest() for path, raw in sorted(files.items())},
        "hosts": [{"key": h["key"], "group": h["group"], "group_title": tree.group_titles[h["group"]],
                   "rows": len(h["rows"]), "links": sum(len(r["anchors"]) + len(r["continuations"]) for r in h["rows"])}
                  for h in hosts],
        "expanded_only": [item["chapter"] for item in spec["expanded_only"]],
        "pending_integrations": [item["lane"] for item in spec["pending_integrations"]],
        "composed": {"chapters": len(composed.chapters), "quests": len(composed.quests), "links": len(composed.links)},
    }
    if args.parser and not problems:
        report["locked_parser"] = locked_parser(tree, files, problems)
    if args.check:
        for path, raw in files.items():
            target = COMPONENT / path
            problems.check(target.is_file() and target.read_bytes() == raw, f"Committed file differs: {path}")
        stale = {p.relative_to(COMPONENT).as_posix() for p in (COMPONENT / QUESTS).rglob("*.snbt")} - files.keys()
        problems.check(not stale, f"Stale committed files: {sorted(stale)}")
    elif not problems:
        for path, raw in files.items():
            target = COMPONENT / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
    report["status"] = "FAILED" if problems else "PASSED"
    report["problems"] = list(problems)
    print(json.dumps(report, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
