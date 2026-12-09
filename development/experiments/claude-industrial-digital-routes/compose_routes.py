"""Compose the early graph with the industrial and digital overlap for the existing checker."""

import argparse
import json
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
EARLY = SOURCE.parent / "progression-early-routes" / "early_routes.json"


def compose(early_graph, overlap_graph):
    handoff = overlap_graph["early_handoff"]
    early = next(s for s in early_graph["scenarios"] if s["scenario"] == handoff["scenario"])
    (overlap,) = overlap_graph["scenarios"]
    imported = set(handoff["capabilities"])
    early_nodes = {a["id"] for a in early["assumptions"]} | {r["grants"] for r in early["routes"]}
    if missing := imported - early_nodes:
        raise ValueError(f"Handoff names unknown early nodes: {sorted(missing)}")
    # Early-graph nodes re-declared as standalone assumptions are replaced by the real routes.
    early_ids = {r["grants"] for r in early["routes"]} | {a["id"] for a in early["assumptions"]}
    starts = [a for a in overlap["assumptions"] if a["id"] not in early_ids]
    own_grants = {r["grants"] for r in overlap["routes"]}
    if clash := own_grants & {r["id"] for r in early["routes"]}:
        raise ValueError(f"Route grant collides with early route ID: {sorted(clash)}")
    # first_industrial_fe is an intentional extra source for an existing early node.
    added_sources = {r["grants"] for r in overlap["routes"] if r["grants"] in early_ids}
    if added_sources - imported:
        raise ValueError(f"Overlap grants early nodes outside the declared handoff: {sorted(added_sources - imported)}")
    ids = [r["id"] for r in early["routes"] + overlap["routes"]]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate route ID after composition")
    return {**overlap_graph, "scenarios": [{
        "scenario": "early_and_industrial_digital_overlap",
        "assumptions": [*early["assumptions"], *starts],
        "targets": [*early["targets"], *overlap["targets"]],
        "routes": [*early["routes"], *overlap["routes"]],
    }]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New JSON output file for the existing checker")
    args = parser.parse_args()
    early = json.loads(EARLY.read_text(encoding="utf-8"))
    overlap = json.loads((SOURCE / "overlap_routes.json").read_text(encoding="utf-8"))
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(compose(early, overlap), out, indent=2)
        out.write("\n")


if __name__ == "__main__":
    main()
