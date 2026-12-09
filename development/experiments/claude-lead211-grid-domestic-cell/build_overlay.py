"""Generate the full powah.json5 overlay from the pinned upstream ServerFiles-8.6 archive.

Changes exactly two values in energy_cells.transfer_rates (hardened, blazing); all other bytes are upstream.
Run: py -3.13 -B development/experiments/claude-lead211-grid-domestic-cell/build_overlay.py
"""
import hashlib, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ARCHIVE = ROOT / "downloads/ServerFiles-8.6.zip"
UPSTREAM_SHA256 = "86ce790be32ba88cbf25425886585a00c4b6be0278ee9cc37c936bcab0195dd3"
OUT = ROOT / "testing/claude-lead211-grid/overlay/config/powah.json5"
NEW = {"hardened": 50000, "blazing": 75000}
OLD = {"hardened": 10000, "blazing": 40000}


def main():
    with zipfile.ZipFile(ARCHIVE) as z:
        data = z.read("config/powah.json5")
    if hashlib.sha256(data).hexdigest() != UPSTREAM_SHA256:
        sys.exit("upstream powah.json5 differs from the pinned bytes")
    text = data.decode("utf-8")
    m = re.search(r'"energy_cells": \{.*?"transfer_rates": \{(.*?)\}', text, re.S)
    block = m.group(1)
    new_block = block
    for tier, value in NEW.items():
        new_block, n = re.subn(rf'("{tier}": ){OLD[tier]}\b', rf"\g<1>{value}", new_block)
        if n != 1:
            sys.exit(f"{tier} transfer rate not found exactly once")
    out = text[:m.start(1)] + new_block + text[m.end(1):]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_bytes(out.encode("utf-8"))
    print(OUT, hashlib.sha256(OUT.read_bytes()).hexdigest())


main()
