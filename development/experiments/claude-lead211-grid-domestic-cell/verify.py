"""Static verification of the GRID-03 domestic cell rate overlay against Integrated.211 archives.

Run: py -3.13 -B development/experiments/claude-lead211-grid-domestic-cell/verify.py
Exit 0 only if every check passes. No Minecraft is launched.
"""
import hashlib, json, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
UP = "86ce790be32ba88cbf25425886585a00c4b6be0278ee9cc37c936bcab0195dd3"
NEW = "7d34ba7c479d824b286333839f85c0a9e59f4344ee4bfc33dec1f64fd17c77a9"
VARIANTS = {  # version dir -> (client sha256, server sha256), pinned from each SHA256SUMS.txt
    "0.1.0-dev.integrated.211": ("34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba", "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb"),
    "0.1.0-dev.integrated.211-mobility.1": ("1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d", "563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138"),
    "0.1.0-dev.integrated.211-skyfall.1": ("75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b", "0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5"),
    "0.1.0-dev.integrated.211-stellar.1": ("d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab", "c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43"),
}
failures = []


def check(ok, text):
    print(("PASS " if ok else "FAIL ") + text)
    if not ok:
        failures.append(text)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rates(text, section):
    m = re.search(rf'"{section}": \{{.*?"transfer_rates": \{{(.*?)\}}', text, re.S)
    return {k: int(v) for k, v in re.findall(r'"(\w+)": (\d+)', m.group(1))}


def caps(text):
    m = re.search(r'"energy_cells": \{\s*"capacities": \{(.*?)\}', text, re.S)
    return {k: int(v) for k, v in re.findall(r'"(\w+)": (\d+)', m.group(1))}


server_up = zipfile.ZipFile(ROOT / "downloads/ServerFiles-8.6.zip").read("config/powah.json5")
client_up = zipfile.ZipFile(ROOT / "downloads/All-the-Mods-10-8.6.zip").read("overrides/config/powah.json5")
check(sha(server_up) == UP and sha(client_up) == UP, "upstream server and client powah.json5 match the upstream_sha256 pin")
over = (ROOT / "testing/claude-lead211-grid/overlay/config/powah.json5").read_bytes()
check(sha(over) == NEW, "overlay is the pinned full file")
a, b = server_up.decode().splitlines(), over.decode().splitlines()
diff = [(x.strip(), y.strip()) for x, y in zip(a, b) if x != y]
check(len(a) == len(b) and diff == [('"hardened": 10000,', '"hardened": 50000,'), ('"blazing": 40000,', '"blazing": 75000,')],
      "overlay differs from upstream in exactly two lines: energy_cells hardened and blazing transfer")
t = over.decode()
c, r = caps(t), rates(t, "energy_cells")
order = ["starter", "basic", "hardened", "blazing", "niotic", "spirited", "nitro"]
check(c["hardened"] == 10_000_000 and r["hardened"] == 50_000, "Hardened cell is the Domestic class: 10 MFE, 50 kFE/t (7.3 seed)")
check(all(r[order[i]] < r[order[i + 1]] for i in range(6)), "cell transfer ladder stays strictly increasing")
check(all(c[order[i]] < c[order[i + 1]] for i in range(6)), "cell capacity ladder unchanged and increasing")
check(rates(t, "cables")["hardened"] == 5000, "cable rates untouched (aggregate wiring or adjacent receivers carry the rate)")
print(f"INFO hardened endurance at full draw: {c['hardened'] // r['hardened']} ticks = {c['hardened'] // r['hardened'] / 20:.0f} s; blazing {c['blazing'] // r['blazing']} ticks")

plan = json.loads((Path(__file__).parent / "proposed-plan.json").read_text())
p = plan["parent"]
check((p["version"], p["client_sha256"], p["server_sha256"]) == ("0.1.0-preview.20", "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d", "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"), "plan has the preview.20 parent pins")
ov = plan["components"]["powah-domestic-cell-rate"]["overlays"]
check(len(ov) == 1 and ov[0]["sha256"] == NEW and ov[0]["upstream_sha256"] == UP and "side" not in ov[0], "plan overlay carries sha256 and upstream_sha256 on both sides")

for ver, (csum, ssum) in VARIANTS.items():
    d = ROOT / "testing/packaged-candidates" / ver
    sums = dict(reversed(l.split()) for l in (d / "SHA256SUMS.txt").read_text().splitlines())
    sz, cz = d / "ATM10-Expanded-Server.zip", d / "ATM10-Expanded-Client.zip"
    check(sums["ATM10-Expanded-Client.zip"] == csum and sums["ATM10-Expanded-Server.zip"] == ssum, f"{ver}: SHA256SUMS.txt matches pins")
    check(sha(sz.read_bytes()) == ssum and sha(cz.read_bytes()) == csum, f"{ver}: archive bytes match pins")
    s, cl = zipfile.ZipFile(sz), zipfile.ZipFile(cz)
    lock = json.loads(s.read("release-lock.json"))
    names = [n for n in s.namelist() + cl.namelist()]
    hit = [n for n in names if n.endswith("config/powah.json5")]
    check(not hit, f"{ver}: no config/powah.json5 overlay in either archive (no destination collision)")
    check("config/powah.json5" not in lock.get("upstream_config_replacements", {}) and "config/powah.json5" not in lock["overlay_sha256"]
          and "config/powah.json5" not in lock.get("server_overlay_sha256", {}), f"{ver}: lock has no replacement or overlay entry for powah.json5")
    check(lock["upstream"]["server_sha256"] == "394e4b385e9e255eb031b2b9777235fea712360f8fe20965f1a85c754963c894", f"{ver}: upstream server archive pin unchanged")
    powah = [n for n in s.namelist() if re.search(r"(^|/)Powah-.*6\.2\.10.*\.jar$", n, re.I)] or \
            [j for j in lock["baseline_server_jars"] if "powah-" in str(j).lower() and "6.2.10" in str(j)]
    check(bool(powah), f"{ver}: Powah 6.2.10 present in the package")
    # the component adds no recipe, tag, quest or script path, so recipe-ID collision is impossible by construction
    check(all(o["destination"] == "config/powah.json5" for o in ov), f"{ver}: component adds only config/powah.json5 (no recipe IDs)")

print("RESULT", "FAIL" if failures else "PASS", len(failures), "failures")
sys.exit(1 if failures else 0)
