"""Build the full powah.json5 replacement: Integrated.214 overlay (Domestic rate) plus the Nitro supercapacitor-unit class.

Changes exactly two values, both in energy_cells (nitro capacity and nitro transfer rate).
Run: py -3.13 -B development/experiments/claude-lead216-grid-capacitor/build_overlay.py
"""
import hashlib, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE_ZIP = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214/ATM10-Expanded-Server.zip"
BASE_SHA256 = "7d34ba7c479d824b286333839f85c0a9e59f4344ee4bfc33dec1f64fd17c77a9"
OUT = ROOT / "testing/claude-lead216-grid-capacitor/overlay/config/powah.json5"
CAP_OLD, CAP_NEW = 2_000_000_000, 100_000_000_000
RATE_OLD, RATE_NEW = 2_000_000, 1_000_000_000


def sub_once(block, old, new):
    out, n = re.subn(rf'("nitro": ){old}\b', rf"\g<1>{new}", block)
    if n != 1:
        sys.exit(f"nitro {old} not found exactly once in the selected block")
    return out


def main():
    data = zipfile.ZipFile(BASE_ZIP).read("overlay/config/powah.json5")
    if hashlib.sha256(data).hexdigest() != BASE_SHA256:
        sys.exit("Integrated.214 powah.json5 overlay differs from the pinned bytes")
    text = data.decode("utf-8")
    m = re.search(r'"energy_cells": \{\s*"capacities": \{(.*?)\},\s*"transfer_rates": \{(.*?)\}', text, re.S)
    caps, rates = m.group(1), m.group(2)
    new_caps, new_rates = sub_once(caps, CAP_OLD, CAP_NEW), sub_once(rates, RATE_OLD, RATE_NEW)
    out = text[:m.start(1)] + new_caps + text[m.end(1):m.start(2)] + new_rates + text[m.end(2):]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(out.encode("utf-8"))
    print(OUT, hashlib.sha256(OUT.read_bytes()).hexdigest())


main()
