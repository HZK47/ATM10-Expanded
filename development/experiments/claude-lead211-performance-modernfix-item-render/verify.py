#!/usr/bin/env python3
"""Static verification: upstream pins, intended-keys-only diff, plan consistency, no destination collisions."""
import hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
UP_SHA = "7ba37bcbc8fc3158038f83cdf34be14c71246602f45f4b80b8900b85ea11a859"
UPSTREAMS = [
    ROOT / "downloads/All-the-Mods-10-8.6/overrides/config/modernfix-mixins.properties",
    ROOT / "downloads/ServerFiles-8.6/config/modernfix-mixins.properties",
]
DEST = "config/modernfix-mixins.properties"
INTENDED = {"mixin.perf.faster_item_rendering": "true"}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}


def sha(b): return hashlib.sha256(b).hexdigest()


def keys(text):
    out = {}
    for line in text.splitlines():
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1); out[k] = v
    return out


def main():
    fails = []
    ours = (HERE / "config/modernfix-mixins.properties").read_bytes()
    for up in UPSTREAMS:
        b = up.read_bytes()
        if sha(b) != UP_SHA: fails.append(f"upstream pin mismatch {up}")
    up = UPSTREAMS[0].read_bytes()
    if not ours.startswith(up): fails.append("overlay is not upstream plus appended lines")
    if b"\r" in ours: fails.append("CR found")
    ku, ko = keys(up.decode()), keys(ours.decode())
    changed = {k: v for k, v in ko.items() if ku.get(k) != v}
    removed = [k for k in ku if k not in ko]
    if changed != INTENDED or removed: fails.append(f"key diff {changed} removed {removed}")
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    if plan["parent"] != PARENT: fails.append("parent mismatch")
    comp = next(iter(plan["components"].values()))
    ov = comp["overlays"]
    if len(ov) != 1 or ov[0]["destination"] != DEST or ov[0]["sha256"] != sha(ours) or ov[0]["upstream_sha256"] != UP_SHA or "side" in ov[0]:
        fails.append("plan overlay mismatch")
    # collisions
    cdir = ROOT / "development/packaging/candidates"
    for p in sorted(cdir.glob("*.json")):
        if p.name == "proposed-plan.json": continue
        t = p.read_text(encoding="utf-8")
        if "modernfix-mixins" in t: fails.append(f"destination referenced in {p.name}")
    lock = ROOT / "reference/manifests"
    for p in lock.glob("*211*"):
        if "modernfix-mixins" in p.read_text(encoding="utf-8", errors="ignore"):
            fails.append(f"upstream_config_replacements collision in {p.name}")
    print(json.dumps({"overlay_sha256": sha(ours), "changed_keys": changed, "failures": fails}, indent=1))
    return 1 if fails else 0


sys.exit(main())
