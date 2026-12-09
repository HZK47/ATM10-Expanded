"""Build and verify the replacement Field Manual entry `Find Expanded Quests` and its proposed-plan.json.

    py -3.13 -B development/experiments/claude-lead216-quest-guide-entry/build.py [--check]

The entry is owned by component `quest-continuity` (source claude-wave-quests). This replaces only that component's
entry overlay source; destination, name, category and sortnum are unchanged, so the Field Manual owner needs no
sortnum or category change. previous_sha256 is computed from the integrated-development-candidate-216 plan.
"""
import argparse
import copy
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
import build_candidate as bc  # noqa: E402

BASE_PLAN = "integrated-development-candidate-216"
OLD = ROOT / "development/experiments/claude-wave-quests/component/kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/quest_book_continuations.json"
REL = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/quest_book_continuations.json"
NEW = HERE / "component" / REL
SERVER = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214/ATM10-Expanded-Server.zip"
HOST_TITLES = ["Main Questline", "Tools and Gear", "Storage", "Resources", "Tech", "Modern Industrialization", "Power", "Magic", "Exploration"]


def entry():
    data = json.loads(OLD.read_text(encoding="utf-8"))
    pages = data["pages"]
    pages[0]["text"] = ("Open FTB Quests. Main Questline, Tools and Gear, Storage, Resources, Tech, Modern Industrialization, Power, Magic and "
                        "Exploration each end with chapters named Expanded Continuations. Each row starts with an original quest from that "
                        "group and continues into the optional Expanded workshop that builds on it.")
    pages.insert(1, {"type": "patchouli:text", "title": "Two continuation chapters", "text": (
        "Expanded Continuations holds the workshops from earlier builds. Expanded Continuations II, last in most groups, holds the guides "
        "added later: chunk loaders, Goety brews, plague bows, weapon refits, armor wards, mace sockets, Oritech claims, fission holds, "
        "titanium and the CraftOS stress monitor. Both read the same way. Not every group has both.")})
    return data


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    data = entry()
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    old = json.loads(OLD.read_text(encoding="utf-8"))
    problems = []
    ck = lambda ok, m: ok or problems.append(m)
    ck(all(data[k] == old[k] for k in ("name", "icon", "category", "sortnum")), "name, icon, category or sortnum changed")
    ck(all(p["type"] == "patchouli:text" and len(p["text"]) <= 400 and p.get("title") for p in data["pages"]), "page shape or length (max 400)")
    ck(all(t in data["pages"][0]["text"] for t in HOST_TITLES), "page 1 omits a host group")
    with ZipFile(SERVER) as z:
        names = {n.removeprefix("overlay/") for n in z.namelist() if n.startswith("overlay/kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/")}
    full = " ".join(p["text"] for p in data["pages"])
    for target in re.findall(r"\$\(l:atm10expanded:([a-z0-9_]+)\)", full):
        ck(f"kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/{target}.json" in names, f"missing link target {target}")
    plan = bc.load_plan(BASE_PLAN)
    prev = plan["components"]["quest-continuity"]
    ck(sum(o["destination"] == REL for o in prev["overlays"]) == 1, "entry overlay not found exactly once")
    definition = copy.deepcopy(prev)
    for o in definition["overlays"]:
        if o["destination"] == REL:
            o["source"] = "development/experiments/claude-lead216-quest-guide-entry/component/" + REL
    proposal = {"name": "ATM10 Expanded Find Expanded Quests entry replacement (proposed, 216)", "parent": plan["parent"],
                "plans": [BASE_PLAN],
                "component_replacements": {"quest-continuity": {"previous_sha256": bc.hash_bytes(bc.encode_json(prev)), "definition": definition}}}
    ptext = json.dumps(proposal, indent=2) + "\n"
    if args.check:
        ck(NEW.read_text(encoding="utf-8") == text, "entry differs")
        ck((HERE / "proposed-plan.json").read_text(encoding="utf-8") == ptext, "plan differs")
    elif not problems:
        NEW.parent.mkdir(parents=True, exist_ok=True)
        NEW.write_text(text, encoding="utf-8", newline="\n")
        (HERE / "proposed-plan.json").write_text(ptext, encoding="utf-8", newline="\n")
    print(json.dumps({"previous_sha256": proposal["component_replacements"]["quest-continuity"]["previous_sha256"],
                      "pages": [len(p["text"]) for p in data["pages"]], "problems": problems}, indent=1))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
