"""Run the existing reachability checker over the composed graph and assert the overlap's entry points."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tools"))
from check_progression_routes import resolve  # noqa: E402
from compose_routes import EARLY, compose  # noqa: E402

early_graph = json.loads(EARLY.read_text(encoding="utf-8"))
overlap_graph = json.loads((HERE / "overlap_routes.json").read_text(encoding="utf-8"))
(scenario,) = compose(early_graph, overlap_graph)["scenarios"]
early = next(s for s in early_graph["scenarios"] if s["scenario"] == overlap_graph["early_handoff"]["scenario"])


def reachable(omitted=(), graph=scenario):
    report = resolve(graph, set(omitted))["targets"]
    return {name for name, row in report.items() if row["reachable"]}


EARLY_TARGETS = set(early["targets"])
OVERLAP_TARGETS = set(overlap_graph["scenarios"][0]["targets"])
assert reachable() == EARLY_TARGETS | OVERLAP_TARGETS, "baseline must reach every target"
# The extension must not change what the early graph alone reaches.
for omit in ["coal_ore", "osmium_ore", "wood_stone", "nether_access", "water_flow", "iron_ore"]:
    assert reachable([omit]) & EARLY_TARGETS == reachable([omit], early) & EARLY_TARGETS, omit

# FE keeps three independent ways in: Heat Generator, Starter Furnator, Alternator.
assert "first_industrial_fe" in reachable(["osmium_ore", "lava_source"])
assert "first_industrial_fe" in reachable(["polished_rose_quartz_source", "lava_source"])
assert "first_industrial_fe" in reachable(["polished_rose_quartz_source", "osmium_ore"])
# Brass for the Mechanical Crafter has a hand-crafted way in and a Create mixer way in.
assert "createaddition:alternator" in reachable(["heated_mixing_basin"])
# Mechanical rotation has two native ways in (crank, water wheel); the overlap survives losing either.
assert "rotation_powered_digital_storage" in reachable(["water_flow"])
# Digital storage keeps two ways in: Integrated Terminal needs no FE, Refined Storage needs FE.
assert "first_digital_storage_access" in reachable(["string_and_slime"])  # Integrated Terminal route remains
assert "first_digital_storage_access" in reachable(["menril_tree"])  # Refined Storage route remains
# The overlap needs the electron tube, so it is closed without its quartz source.
assert "rotation_powered_digital_storage" not in reachable(["polished_rose_quartz_source"])
print("PASS")
