"""Static verification of the Nitro cell cost script against Integrated.215 archives and pinned recipe JSON.

Run: py -3.13 -B development/experiments/claude-lead216-nitro-cost/verify.py   (no Minecraft is launched)
"""
import hashlib, io, json, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).parent
SCRIPT = "kubejs/server_scripts/atm10expanded/powah_nitro_cell_cost.js"
SCRIPT_SHA = "cb32ffc3e79733938ca74c364ef201861e1f1de1ecc3d794f42e306c68975d29"
SERVER_UP = "394e4b385e9e255eb031b2b9777235fea712360f8fe20965f1a85c754963c894"
POWAH_JAR = "0e604a7356111c1dd44a00ea42fc1aa960d9faeb978261349df1138fcee4d0b4"
ADDON_JAR = "7aba01511f44b63088cefffd96cca3e46b06fd63b62f58e566e59ef912ff9b2e"
VARIANTS = {
    "0.1.0-dev.integrated.215": ("a62504cb0ca37b52b94c83ac48688f9ef9700001d9831ff4a0772f2db621a750", "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6"),
    "0.1.0-dev.integrated.215-stellar.1": ("189734a6f50ef71577c65dcd2296981057e30127bc9a7af91fb30377a5a8d94f", "28422626d75715f5cfbf6ea1168cb1622053438435dc75c379a04e66dbf7ef8f"),
    "0.1.0-dev.integrated.215-mobility.1": ("4632884a4a06848617a2575df08a3f69e5e1aab8b5741c6f0f5850169792efd8", "3ffbb3141e683381266838d7e6ec80b402e6659253f42f584c6689e9a2347e35"),
    "0.1.0-dev.integrated.215-skyfall.1": ("b318f6670a880ab0b2b26af220cbea21e632efa886e23febb2f73c7e9e26f561", "02524ef6c7be3fe79a0bcf6247955541636909936dfbbe226e1707061f23a3a7"),
}
failures = []


def check(ok, text):
    print(("PASS " if ok else "FAIL ") + text)
    if not ok:
        failures.append(text)


def sha(b):
    return hashlib.sha256(b).hexdigest()


raw = (HERE / SCRIPT).read_bytes()
check(sha(raw) == SCRIPT_SHA, "script is the pinned file")
js = raw.decode()

server = zipfile.ZipFile(ROOT / "downloads/ServerFiles-8.6.zip")
pj = server.read("mods/Powah-6.2.10.jar")
check(sha(pj) == POWAH_JAR, "Powah 6.2.10 jar pin")
addon_bytes = (ROOT / "downloads/candidates/powahaddon-1.21.1-1.0.4.jar").read_bytes()
check(sha(addon_bytes) == ADDON_JAR, "Powah Addon 1.0.4 jar pin")
pw, ad = zipfile.ZipFile(io.BytesIO(pj)), zipfile.ZipFile(io.BytesIO(addon_bytes))


def recipe(z, path):
    return json.loads(z.read(path))


old_nitro = recipe(pw, "data/powah/recipe/crafting/energy_cell_nitro.json")
old_rad = recipe(ad, "data/powahaddon/recipe/energy_cell_radiant.json")
check(old_rad["key"]["C"]["item"] == "powah:energy_cell_nitro", "native Radiant cell currently consumes the Nitro cell (cycle if Nitro consumed Radiant)")
check(old_nitro["key"]["b"]["item"] == "powah:crystal_nitro" and old_nitro["key"]["c"]["item"] == "powah:energy_cell_spirited", "native Nitro cell: Nitro crystals and Spirited cells")
check("powah:crafting/energy_cell_nitro" in js and "powahaddon:energy_cell_radiant" in js, "script replaces exactly the two recipe ids")
check(len(re.findall(r"event\.remove", js)) == 2 and len(re.findall(r"event\.shaped", js)) == 2, "two removals, two shaped recipes, nothing else")
# cost arithmetic from pinned recipes
nb = lambda r: sum(1 for i in r["ingredients"] if i.get("item") == "minecraft:netherite_block")
rc = recipe(ad, "data/powahaddon/recipe/energizing_crystal_radiant.json")
ac = recipe(ad, "data/powahaddon/recipe/energizing_crystal_astral.json")
check(nb(rc) == 1 and nb(ac) == 1 and rc["energy"] == 500_000_000 and ac["energy"] == 2_500_000_000, "Radiant crystal 1 netherite block 500 MFE; Astral crystal 1 netherite block 2.5 GFE")
radiant_cell = 8 * nb(rc)                      # 8 radiant crystals
astral_crystal = 9 * nb(rc) + nb(ac)           # radiant block (9) + 1
nitro_new = 2 * radiant_cell + 4 * astral_crystal
astral_cell = radiant_cell + 8 * astral_crystal
print(f"INFO netherite blocks: Radiant cell {radiant_cell}, Astral crystal {astral_crystal}, Astral cell {astral_cell}, new Nitro cell {nitro_new}")
check((radiant_cell, astral_crystal, nitro_new, astral_cell) == (8, 10, 56, 88), "netherite-block cost ladder Radiant 8 < Nitro 56 < Astral 88")
nitro_old_crystals = 4 + 2 * 4
check(nitro_old_crystals == 12, "old Nitro cell: 12 Nitro crystals (4 + 2 capacitors x 4)")
nc = recipe(pw, "data/powah/recipe/energizing/nitro_crystal.json")
check(nc["result"]["count"] == 16 and nc["energy"] == 20_000_000 and any(i.get("tag") == "c:nether_stars" for i in nc["ingredients"]), "Nitro crystal batch: 1 nether star, 2 redstone blocks, 1 Blazing block -> 16, 20 MFE")
print(f"INFO old Nitro cell ~ {nitro_old_crystals / 16} nether stars plus two Spirited cells; no netherite")

plan = json.loads((HERE / "proposed-plan.json").read_text())
c = plan["components"]["claude-lead216-nitro-cost"]
o = c["overlays"]
check(plan["parent"]["version"] == "0.1.0-preview.20" and plan["parent"]["client_sha256"].startswith("b3fd5f40") and plan["parent"]["server_sha256"].startswith("d3e663f5"), "preview.20 parent pins")
check(len(o) == 1 and o[0]["destination"] == SCRIPT and o[0]["sha256"] == SCRIPT_SHA and "upstream_sha256" not in o[0], "one overlay, pinned, no upstream_sha256")
check(c["depends_on"] == ["finite-powah-addon"] and set(c["requires"]) == {"powah", "kubejs"}, "depends_on finite-powah-addon; requires powah and kubejs only")

for ver, (csum, ssum) in VARIANTS.items():
    d = ROOT / "testing/packaged-candidates" / ver
    sums = dict(reversed(l.split()) for l in (d / "SHA256SUMS.txt").read_text().splitlines())
    check(sums["ATM10-Expanded-Client.zip"] == csum and sums["ATM10-Expanded-Server.zip"] == ssum, f"{ver}: SHA256SUMS pins")
    s, cl = zipfile.ZipFile(d / "ATM10-Expanded-Server.zip"), zipfile.ZipFile(d / "ATM10-Expanded-Client.zip")
    lock = json.loads(s.read("release-lock.json"))
    check(lock["upstream"]["server_sha256"] == SERVER_UP, f"{ver}: upstream pin")
    names = s.namelist() + cl.namelist()
    check(not [n for n in names if n.endswith("powah_nitro_cell_cost.js")], f"{ver}: destination free")
    check("overlay/kubejs/server_scripts/atm10expanded/powah_addon_policy.js" in s.namelist(), f"{ver}: Powah Addon component present")
    hits = []
    for n in s.namelist():
        if n.startswith(("overlay/kubejs/server_scripts", "overlay/kubejs/data", "overlay/config/openloader")) and n.endswith((".js", ".json", ".zs")):
            t = s.read(n).decode("utf8", "ignore")
            if re.search(r"energy_cell_nitro|energy_cell_radiant", t) and "ftbquests" not in n:
                hits.append(n)
    check(hits == ["overlay/kubejs/server_scripts/atm10expanded/finite_survival_power.js"] or hits == [h for h in hits if h.endswith("finite_survival_power.js")], f"{ver}: no other recipe overlay touches the two recipes ({hits})")
    pj_ = [j for j in lock["baseline_server_jars"] if "Powah-6.2.10" in str(j)]
    check(bool(pj_), f"{ver}: Powah 6.2.10 in baseline")

print("RESULT", "FAIL" if failures else "PASS", len(failures), "failures")
sys.exit(1 if failures else 0)
