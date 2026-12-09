"""Re-run the native chunk-provider closure inventory (read-only) against exact later candidates.

Imports claude-native-chunk-provider-closure/inventory/provider_inventory.py unchanged, redirects its report
directory to testing/claude-lead216-chunk04/inventory/, and runs it with an optional replacement providers table.
Run from development/tools:
    py -3.13 -B ../experiments/claude-lead216-chunk04/inventory/rescan.py 0.1.0-dev.integrated.215 [--table PATH]
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
BASE = ROOT / "development/experiments/claude-native-chunk-provider-closure/inventory/provider_inventory.py"
spec = importlib.util.spec_from_file_location("closure_inventory", BASE)
inv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inv)
inv.OUT = ROOT / "testing/claude-lead216-chunk04/inventory"

parser = argparse.ArgumentParser()
parser.add_argument("versions", nargs="+")
parser.add_argument("--table", default=str(BASE.parent / "providers.json"))
args = parser.parse_args()
table = json.loads(Path(args.table).read_text(encoding="utf-8"))
prior = json.loads(inv.PRIOR.read_text(encoding="utf-8"))
for version in args.versions:
    report, path = inv.inventory(version, table, prior)
    print(version, report["status"], "sites", len(report["sites"]), "failed", report["checks_failed"],
          "sha256", inv.file_sha256(path))
    print("  unavailable", report["unavailable_jars"])
    print("  unreviewed", report["unreviewed_sites"])
    print("  stale", report["stale_decisions"])
    print("  open", [(s["artifact"], s["class"], s.get("subsite")) for s in report["open_sites"]])
    for row in report["checks"]:
        if row["result"] == "FAIL":
            print("  FAIL", row["check"], row["row"], json.dumps(row["detail"])[:400])
