"""Classify every native chunk-ticket call site in an exact packaged server candidate.

CHUNK-01, CHUNK-03 and CHUNK-05. The shared tool `audit_candidate_chunk_tickets.py` lists
constant-pool references to the NeoForge and vanilla ticket APIs in every hash-locked server
JAR. This script adds the review decision for each (artifact, class) pair from
`providers.json`. It fails when a call site has no decision, when a decision no longer has a
call site, or when locked JARs could not be scanned. A changed provider version therefore
cannot add an unreviewed residency path silently.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-wave-chunks/provider_inventory.py 0.1.0-dev.integrated.205

The report goes to testing/claude-wave-chunks/ and is never written into reference/.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from audit_candidate_chunk_tickets import audit_candidate  # noqa: E402

OUT = ROOT / "testing/claude-wave-chunks"
CLASSIFICATIONS = {
    "MANAGED": "An existing project component admits, holds or migrates this provider.",
    "NATIVE_DISABLED": "The shipped native configuration already turns this loader off.",
    "HELD_BY_CLAUDE_WAVE_CHUNKS": "The native-config-holds overlay in this lane turns this loader off.",
    "TRANSIENT_ESSENTIAL": "Travel, boss fight, generation or explosion ticket that the specification keeps.",
    "VIEWER_BOUND": "Loads while an actual player views a remote camera or feed.",
    "OWNER_ONLINE_BOUNDED_OPEN": "Native owner-online limit only. Not in the global budget. Open.",
    "UNMANAGED_OPEN": "Persistent or unaudited loader without a native switch. Open.",
    "NON_GAMEPLAY": "Game test, debug or operator command code.",
    "PROJECT_OWNED": "Project component that creates or retires tickets itself.",
}
OPEN = {"OWNER_ONLINE_BOUNDED_OPEN", "UNMANAGED_OPEN"}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("version")
    args = parser.parse_args()
    if not re.fullmatch(r"\d+\.\d+\.\d+-dev\.[a-z0-9.-]+", args.version):
        parser.error("Use an exact development release version")

    table = json.loads((SOURCE / "providers.json").read_text(encoding="utf-8"))
    decisions = {(row["artifact"], row["class"]): row for row in table["providers"]}
    unknown = sorted({row["classification"] for row in decisions.values()} - CLASSIFICATIONS.keys())
    if unknown:
        raise SystemExit(f"Unknown classifications in providers.json: {unknown}")

    inventory = audit_candidate(args.version)
    sites = {}
    for reference in inventory["references"]:
        sites.setdefault((reference["artifact"], reference["class"]), []).append(
            f'{reference["owner"].rsplit("/", 1)[-1]}.{reference["method"]}')

    unreviewed = sorted(set(sites) - set(decisions))
    stale = sorted(set(decisions) - set(sites))
    rows = []
    for key in sorted(sites):
        decision = decisions.get(key, {"classification": "UNREVIEWED", "owner": "", "note": ""})
        rows.append({"artifact": key[0], "class": key[1], "calls": sorted(set(sites[key])),
                     "classification": decision["classification"], "owner": decision["owner"],
                     "note": decision["note"]})

    report = {
        "status": "COMPLETE STATIC CLASSIFICATION" if not (unreviewed or stale or inventory["unavailable_jars"])
        else "INCOMPLETE STATIC CLASSIFICATION",
        "version": args.version,
        "candidate_sha256": inventory["candidate_sha256"],
        "scope": "Ticket API call sites in hash-locked server JARs, each with a reviewed decision.",
        "open_scope": "Static references do not prove runtime footprint, lifecycle or restart behavior.",
        "locked_server_jars": inventory["locked_server_jars"],
        "scanned_root_jars": inventory["counts"].get("root_jars_scanned", 0),
        "unavailable_jars": inventory["unavailable_jars"],
        "counts": dict(sorted(Counter(row["classification"] for row in rows).items())),
        "open_providers": sorted({row["artifact"] for row in rows if row["classification"] in OPEN}),
        "unreviewed_sites": [list(key) for key in unreviewed],
        "stale_decisions": [list(key) for key in stale],
        "classifications": CLASSIFICATIONS,
        "sites": rows,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"provider-inventory-{args.version}.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f'{report["status"]}: {len(rows)} call-site classes, {report["counts"]}')
    print(f"Report: {path}")
    if unreviewed or stale:
        raise SystemExit(f"Unreviewed {unreviewed} or stale {stale} call sites")
    if inventory["unavailable_jars"]:
        raise SystemExit("Some locked JARs were unavailable: " +
                         ", ".join(row["filename"] for row in inventory["unavailable_jars"]))


if __name__ == "__main__":
    main()
