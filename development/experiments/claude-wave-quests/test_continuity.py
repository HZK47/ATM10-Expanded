"""Negative cases for build_continuity: each broken map or manual must be rejected.

  py -3.13 -B development/experiments/claude-wave-quests/test_continuity.py \
      reference/audits/integrated-development-candidate-205.json
"""
import copy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import build_continuity as build
import quest_tree


def problems_for(tree, spec, manual=None):
    problems = build.Problems()
    hosts = build.plan_rows(tree, spec, problems)
    build.render(tree, spec, hosts, problems)
    if manual is not None:
        with TemporaryDirectory(dir=quest_tree.OUTPUT) as folder:
            original = build.COMPONENT
            build.COMPONENT = Path(folder)
            target = build.COMPONENT / build.MANUAL_ENTRY
            target.parent.mkdir(parents=True)
            target.write_text(json.dumps(manual), encoding="utf-8")
            try:
                build.manual_checks(tree, hosts, problems)
            finally:
                build.COMPONENT = original
    return list(problems)


def main():
    tree = quest_tree.load(Path(sys.argv[1]))
    spec = json.loads(build.MAP.read_text(encoding="utf-8"))
    manual = json.loads((build.COMPONENT / build.MANUAL_ENTRY).read_text(encoding="utf-8"))
    assert problems_for(tree, spec, manual) == [], "The committed map and manual must pass"

    def mutate(change):
        broken = copy.deepcopy(spec)
        change(broken, next(h for h in broken["hosts"] if h["key"] == "tech"))
        return broken

    cases = {
        "missing chapter": mutate(lambda s, t: t["rows"].pop()),
        "double mapping": mutate(lambda s, t: t["rows"].append(copy.deepcopy(t["rows"][0]))),
        "anchor outside host": mutate(lambda s, t: t["rows"][0].update(anchors=["61C49BC2B384FB80"])),
        "Expanded quest as anchor": mutate(lambda s, t: t["rows"][0].update(anchors=["00874EDE3DF5F2A6"])),
        "unknown chapter": mutate(lambda s, t: t["rows"][0].update(chapter="atmx_does_not_exist")),
        "pending with IDs": mutate(lambda s, t: s["pending_integrations"][0].update(continuations=["0000000000000001"])),
        "same shapes": mutate(lambda s, t: s["chapter"].update(continuation_shape=s["chapter"]["anchor_shape"])),
        "order not last": mutate(lambda s, t: s["chapter"].update(order_index=1)),
    }
    failures = []
    for label, broken in cases.items():
        if not problems_for(tree, broken):
            failures.append(label)
    bad_link = copy.deepcopy(manual)
    bad_link["pages"][2]["text"] += " $(l:atm10expanded:no_such_entry)x$()"
    bad_group = copy.deepcopy(manual)
    bad_group["pages"][0]["text"] = bad_group["pages"][0]["text"].replace("Tech, ", "")
    for label, entry in {"broken manual link": bad_link, "manual omits host": bad_group}.items():
        if not problems_for(tree, spec, entry):
            failures.append(label)
    # A non-optional continuation must be rejected: flip one entry quest in memory.
    flipped = copy.deepcopy(tree)
    flipped.quests[tree.chapter_by_file("atmx_full_steam.snbt").quests[0]].optional = False
    if not problems_for(flipped, spec):
        failures.append("non-optional continuation")
    print(json.dumps({"cases": len(cases) + 3, "failures": failures,
                      "status": "FAILED" if failures else "PASSED"}, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
