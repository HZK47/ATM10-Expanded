"""Static verification of the GRID-03 Advanced supercapacitor (Powah Nitro cell) overlay against Integrated.214 archives.

Run: py -3.13 -B development/experiments/claude-lead216-grid-capacitor/verify.py
Exit 0 only if every check passes. No Minecraft is launched.
"""
import hashlib, json, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
UP = "86ce790be32ba88cbf25425886585a00c4b6be0278ee9cc37c936bcab0195dd3"      # upstream powah.json5 (server and client)
BASE = "7d34ba7c479d824b286333839f85c0a9e59f4344ee4bfc33dec1f64fd17c77a9"    # Integrated.214 overlay (Domestic rate)
NEW = "40e61648f1f98445c9729daa182b3e05f32e46cb9b64091e210ae3cb898b8107"
POWAH_JAR = "0e604a7356111c1dd44a00ea42fc1aa960d9faeb978261349df1138fcee4d0b4"
VARIANTS = {  # dir -> (client sha256, server sha256), pinned from each SHA256SUMS.txt and the 214 audits
    "0.1.0-dev.integrated.214": ("e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b", "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd"),
    "0.1.0-dev.integrated.214-stellar.1": ("df4bd8dea9b81eaf537efcf19d4e8dfcb715df53c3d8e52e459e8ca6dbcdba41", "2c41b2946d1d5998ba23817869246a3caa534f86b5bb069036b2cf308a57dbdc"),
    "0.1.0-dev.integrated.214-mobility.1": ("cb815c7bb2c61ea7815d59abd27d72d6505198b109270c371204d558b970ad17", "6a0e7fa3f4f4b880b1f813ea9645446bb981f071eba6839390bca12f5f5e8d29"),
    "0.1.0-dev.integrated.214-skyfall.1": ("8a6e569e46e525e77ad8e85ff84f96255cb33e384c9f445e78d7067f55f504ee", "6838960e519c1e06c95d342bc8f9918abd1a01fc428d1088e052f1cee37e1963"),
}
failures = []


def check(ok, text):
    print(("PASS " if ok else "FAIL ") + text)
    if not ok:
        failures.append(text)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def section(text, name, kind):
    m = re.search(rf'"{name}": \{{\s*"capacities": \{{(.*?)\}},\s*"transfer_rates": \{{(.*?)\}}', text, re.S)
    return {k: int(v) for k, v in re.findall(r'"(\w+)": (\d+)', m.group(1 if kind == "cap" else 2))}


up_s = zipfile.ZipFile(ROOT / "downloads/ServerFiles-8.6.zip").read("config/powah.json5")
up_c = zipfile.ZipFile(ROOT / "downloads/All-the-Mods-10-8.6.zip").read("overrides/config/powah.json5")
check(sha(up_s) == UP and sha(up_c) == UP, "upstream server and client powah.json5 match the upstream_sha256 pin")
over = (ROOT / "testing/claude-lead216-grid-capacitor/overlay/config/powah.json5").read_bytes()
check(sha(over) == NEW, "overlay is the pinned full file")
t = over.decode()

# diff against the Integrated.214 overlay (exactly two lines) and against upstream (exactly four)
sz = zipfile.ZipFile(ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214/ATM10-Expanded-Server.zip")
base = sz.read("overlay/config/powah.json5")
check(sha(base) == BASE, "Integrated.214 overlay powah.json5 matches the pinned base")
a, b = base.decode().splitlines(), t.splitlines()
diff = [(x.strip(), y.strip()) for x, y in zip(a, b) if x != y]
check(len(a) == len(b) and diff == [('"nitro": 2000000000', '"nitro": 100000000000'), ('"nitro": 2000000', '"nitro": 1000000000')],
      "overlay differs from the 214 overlay in exactly two lines: energy_cells nitro capacity and transfer")
u = up_s.decode().splitlines()
check(len(u) == len(b) and sum(1 for x, y in zip(u, b) if x != y) == 4, "overlay differs from upstream in exactly four lines (hardened, blazing, nitro x2)")

c, r = section(t, "energy_cells", "cap"), section(t, "energy_cells", "rate")
order = ["starter", "basic", "hardened", "blazing", "niotic", "spirited", "nitro"]
check(c["nitro"] == 100_000_000_000 and r["nitro"] == 1_000_000_000, "Nitro cell: 100 GFE at 1 GFE/t (0.01 of capacity per tick, 5 s endurance)")
check(10 * c["nitro"] == 10**12 and 10 * r["nitro"] == 10 * 10**9, "ten Nitro cells give 1 TFE at 10 GFE/t aggregate (7.3 Advanced supercapacitor seed)")
check(r["nitro"] <= 2_147_483_647, "Nitro per-call rate fits the signed-int Forge Energy envelope")
check(all(r[order[i]] < r[order[i + 1]] for i in range(6)), "cell transfer ladder strictly increasing")
check(all(c[order[i]] < c[order[i + 1]] for i in range(6)), "cell capacity ladder strictly increasing")
check(c["hardened"] == 10_000_000 and r["hardened"] == 50_000, "Domestic class (hardened 10 MFE, 50 kFE/t) preserved")
print(f"INFO nitro endurance at full draw: {c['nitro'] // r['nitro']} ticks = {c['nitro'] // r['nitro'] / 20:.0f} s")
# other Nitro sections untouched
for sec in ("hoppers", "energizing_rods", "player_transmitters"):
    check(section(t, sec, "cap") == section(base.decode(), sec, "cap") and section(t, sec, "rate") == section(base.decode(), sec, "rate"), f"{sec} section unchanged")

# addon ladder (config/powahaddon-common.toml) read from the 214 overlay for the cross-ladder statement
addon = sz.read("overlay/config/powahaddon-common.toml").decode()
tiers = {m[0]: (int(m[1]), int(m[2])) for m in re.findall(r"\[general\.(\w+)\][^\[]*?energy_cell_capacity = (\d+)\s*energy_cell_transfer = (\d+)", addon)}
check(tiers == {"radiant": (10**10, 10**7), "astral": (10**11, 5 * 10**7), "galaxy": (10**12, 10**8)}, "Powah Addon Industrial/Reserve cell classes unchanged (Radiant, Astral, Galaxy)")

plan = json.loads((Path(__file__).parent / "proposed-plan.json").read_text())
p = plan["parent"]
check((p["version"], p["client_sha256"], p["server_sha256"]) == ("0.1.0-preview.20", "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d", "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"), "plan has the preview.20 parent pins")
comp = plan["components"]["powah-domestic-cell-rate"]
ov = comp["overlays"]
check(len(ov) == 1 and ov[0]["sha256"] == NEW and ov[0]["upstream_sha256"] == UP and ov[0]["destination"] == "config/powah.json5" and "side" not in ov[0],
      "plan replaces the owner component overlay: new sha256, upstream_sha256, both sides")
check(comp["requires"] == {"powah": "6.2.10"} and comp["depends_on"] == [], "requires only powah 6.2.10, no depends_on")

for ver, (csum, ssum) in VARIANTS.items():
    d = ROOT / "testing/packaged-candidates" / ver
    sums = dict(reversed(l.split()) for l in (d / "SHA256SUMS.txt").read_text().splitlines())
    check(sums["ATM10-Expanded-Client.zip"] == csum and sums["ATM10-Expanded-Server.zip"] == ssum, f"{ver}: SHA256SUMS.txt matches pins")
    check(sha((d / "ATM10-Expanded-Server.zip").read_bytes()) == ssum and sha((d / "ATM10-Expanded-Client.zip").read_bytes()) == csum, f"{ver}: archive bytes match pins")
    s, cl = zipfile.ZipFile(d / "ATM10-Expanded-Server.zip"), zipfile.ZipFile(d / "ATM10-Expanded-Client.zip")
    lock = json.loads(s.read("release-lock.json"))
    check(sha(s.read("overlay/config/powah.json5")) == BASE and sha(cl.read("overrides/atm10-expanded/overlay/config/powah.json5")) == BASE,
          f"{ver}: both archives carry the pinned 214 powah.json5 overlay (the owner component is present; replace it, do not add a second overlay)")
    check(lock["upstream_config_replacements"].get("config/powah.json5") is not None, f"{ver}: lock lists config/powah.json5 as an upstream replacement (single owner)")
    check(any("Powah-6.2.10" in str(j) and POWAH_JAR in str(j) for j in lock["baseline_server_jars"]), f"{ver}: Powah 6.2.10 jar present with pinned hash")
    check(not [n for n in s.namelist() if n.endswith(("powah/config.json5", "defaultconfigs/powah.json5"))], f"{ver}: no other powah config path")

print("RESULT", "FAIL" if failures else "PASS", len(failures), "failures")
sys.exit(1 if failures else 0)
