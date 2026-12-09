"""Statically verify the CraftOS induction matrix monitor against the packaged Integrated.214 pairs (read-only).

    py -3.13 -B development/experiments/claude-lead216-controls-induction/verify.py

Checks: archive and provider pins, no overlay path or manual-name collision in any 214 variant, the native
Mekanism induction matrix computer methods by javap, the exact-Cobalt program fixture, and mutations the fixture
must reject. No Minecraft launch. Report: testing/claude-lead216-controls-induction/.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "testing/claude-lead216-controls-induction"
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
PINS = {
    "Mekanism-1.21.1-10.7.19.85.jar": "004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43",
    "cc-tweaked-1.21.1-forge-1.120.2.jar": "e8651fe24b384e925e563c9ad077644744474e2e7c0adb8e6d5b4757598dce9f",
    "OpenLoader-neoforge-1.21.1-21.1.5.jar": "c0becabbb2d45c254e959d3a26a0237dacdfccb7cde85de98c4b863057e842ff",
}
ARCHIVES = {  # reference/audits/integrated-development-candidate-214.json
    "ATM10-Expanded-Client.zip": "e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b",
    "ATM10-Expanded-Server.zip": "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd",
}
COBALT = "META-INF/jarjar/cobalt-0.9.9.jar"
VARIANTS = ["0.1.0-dev.integrated.214" + s for s in ("", "-mobility.1", "-skyfall.1", "-stellar.1")]
PACK = "config/openloader/packs/atmx_induction_status_monitor/"
ENTRY = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/induction_status_monitor.json"
OVERLAYS = {
    HERE / "pack.mcmeta": PACK + "pack.mcmeta",
    HERE / "atmx_induction_status.lua": PACK + "data/computercraft/lua/rom/programs/atmx_induction_status.lua",
    HERE / "kubejs/induction_status_monitor.json": ENTRY,
}
PLAN = HERE / "proposed-plan.json"
READ_METHODS = {"getEnergy", "getStorageCap", "getLastInput", "getLastOutput"}
problems = []


def check(ok, text):
    if not ok:
        problems.append(text)


def digest(raw):
    return sha256(raw).hexdigest()


def java(*args):
    return subprocess.run([str(JDK / "java.exe"), *map(str, args)], cwd=ROOT, capture_output=True, text=True, check=True).stdout


def javap(jar, name, *flags):
    return subprocess.run([str(JDK / "javap.exe"), *flags, "-classpath", str(jar), name], capture_output=True, text=True, check=True).stdout


def computer_methods(text):
    """Map Java method name -> exposed Lua name for every @ComputerMethod, plus synthetic and wrapping names."""
    exposed, mutating_java = {}, set()
    method = None
    lines = text.splitlines()
    for i, line in enumerate(lines):
        sig = re.match(r"^  (?:[\w.<>?,\[\] $]+ )?(\w+)\((.*)\)(?: throws [\w.]+)?;$", line)
        if sig:
            method = sig.group(1)
        if "annotation.ComputerMethod" in line and "Utf8" not in line and method:
            window = " ".join(lines[i:i + 6])
            override = re.search(r'nameOverride="(\w+)"', window.split("RuntimeInvisibleAnnotations")[0].split("descriptor:")[0])
            exposed[override.group(1) if override else method] = method
    wrapped = re.findall(r"methodNames=\[([^\]]*)\]", text)
    names = set(exposed) | {n for group in wrapped for n in re.findall(r'"(\w+)"', group)}
    names |= set(re.findall(r'getter="(\w+)"', text))
    return names


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"variants": {}}
    for name, expected in PINS.items():
        check(digest((MODS / name).read_bytes()) == expected, f"pin mismatch {name}")

    entry = json.loads((HERE / "kubejs/induction_status_monitor.json").read_text(encoding="utf-8"))
    for version in VARIANTS:
        base = ROOT / "testing/packaged-candidates" / version
        sums = {l.split()[1].lstrip("*"): l.split()[0] for l in (base / "SHA256SUMS.txt").read_text().splitlines() if l.strip()}
        receipt_path = ROOT / "reference/audits" / ("integrated-development-candidate-" + version.rsplit("integrated.", 1)[1].replace(".", "-") + ".json")
        names = [c if isinstance(c, str) else c.get("name") for c in json.loads(receipt_path.read_text())["components"]]
        check("computercraft-provider-selection" in names and "field-manual" in names, f"{version}: missing provider or manual component")
        found = {}
        for archive in ("Server", "Client"):
            path = base / f"ATM10-Expanded-{archive}.zip"
            raw = path.read_bytes()
            check(digest(raw) == sums.get(path.name), f"{version}: {archive} checksum")
            if version == VARIANTS[0]:
                check(digest(raw) == ARCHIVES[path.name], f"{version}: {archive} differs from the pinned 214 receipt")
            with ZipFile(path) as zf:
                members = set(zf.namelist())
                prefix = "overlay/" if archive == "Server" else "overrides/atm10-expanded/overlay/"
                clash = [d for d in OVERLAYS.values() if prefix + d in members]
                check(not clash, f"{version} {archive}: overlay collisions {clash}")
                check(not any("atmx_induction_status" in m for m in members), f"{version} {archive}: name clash")
                folder = prefix + "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
                check(folder + "categories/operations.json" in members, f"{version} {archive}: operations category missing")
                titles = [json.loads(zf.read(m)).get("name") for m in members if m.startswith(folder + "entries/") and m.endswith(".json")]
                check(entry["name"] not in titles, f"{version} {archive}: manual title clash")
                check(any("atmx_create_stress_monitor" in m for m in members), f"{version} {archive}: create stress monitor still present")
                found[archive] = len(titles)
        report["variants"][version] = {"server_sha256": digest((base / "ATM10-Expanded-Server.zip").read_bytes()), "manual_entries": found}

    # Native Mekanism computer contract.
    mek = MODS / "Mekanism-1.21.1-10.7.19.85.jar"
    data = javap(mek, "mekanism.common.content.matrix.MatrixMultiblockData", "-p", "-v")
    getters = set(re.findall(r'getter="(\w+)"', data))
    check(READ_METHODS <= getters, f"missing native read getters: {sorted(READ_METHODS - getters)}")
    for field, getter in (("clientEnergy", "getEnergy"), ("clientMaxEnergy", "getStorageCap"),
                          ("clientLastInput", "getLastInput"), ("clientLastOutput", "getLastOutput")):
        at = data.index("private long " + field + ";")
        check('getter="' + getter + '"' in data[at:at + 300], f"{field} no longer exposed as {getter}")
    block_types = javap(mek, "mekanism.common.registries.MekanismBlockTypes", "-p", "-c", "-constants")
    check("String inductionPort" in block_types, "peripheral name inductionPort changed")
    check("exposesMultiblockToComputer" in javap(mek, "mekanism.common.tile.prefab.TileEntityMultiblock", "-p"), "multiblock exposure hook missing")
    report["native_methods"] = sorted(READ_METHODS)
    report["native_getters_all"] = sorted(getters)

    # Program fixture on the exact Cobalt of the pinned CC: Tweaked.
    work = OUT / "cobalt"
    work.mkdir(exist_ok=True)
    with ZipFile(MODS / "cc-tweaked-1.21.1-forge-1.120.2.jar") as cc:
        (work / "cobalt.jar").write_bytes(cc.read(COBALT))
    fixture = lambda program: java("--class-path", work / "cobalt.jar", HERE / "fixtures/RunProgram.java", HERE / "fixtures/induction_fixture.lua", program)
    out = fixture(HERE / "atmx_induction_status.lua")
    check("PASS exact Cobalt CraftOS induction monitor cases: 10" in out, "fixture did not pass 10 cases")
    source = (HERE / "atmx_induction_status.lua").read_text()
    mutations = {
        "unreadable matrix reported safe": source.replace("alarm = true -- an unreadable", "alarm = false -- an unreadable"),
        "terminate leaves alarm on": source.replace("setAlarm(false)\nif not ok", "if not ok"),
        "low boundary inclusive": source.replace("percent < low", "percent <= low"),
        "read error tolerated": source.replace("if not (ok and number(value) and value >= 0) then return nil end", "if not ok then value = 0.5 end"),
        "zero capacity accepted": source.replace("if v[2] <= 0 or v[1] > v[2] then return nil end", ""),
        "mutating call added": source.replace("local function setAlarm(on)", "local function setAlarm(on)\n    if on and matrix.setEnergy then matrix.setEnergy(0) end"),
        "several ports accepted": source.replace("#found ~= 1", "#found < 1"),
    }
    rejected = {}
    for label, mutant in mutations.items():
        check(mutant != source, f"mutation did not change the source: {label}")
        path = work / "mutant.lua"
        path.write_text(mutant)
        try:
            fixture(path)
            rejected[label] = False
        except subprocess.CalledProcessError:
            rejected[label] = True
    check(all(rejected.values()), f"fixture accepted a mutant: {rejected}")

    plan = json.loads(PLAN.read_text())
    component = plan["components"]["computercraft-induction-status-monitor"]
    check(plan["parent"] == {"version": "0.1.0-preview.20", "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
                             "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}, "plan parent")
    check({o["destination"] for o in component["overlays"]} == set(OVERLAYS.values()), "plan overlays differ")
    for o in component["overlays"]:
        check(digest((ROOT / o["source"]).read_bytes()) == o["sha256"], f"plan hash differs: {o['source']}")

    other = json.loads((ROOT / "development/experiments/claude-lead216-controls-fission/proposed-plan.json").read_text())
    taken = {o["destination"] for c in other["components"].values() for o in c["overlays"]}
    check(not (taken & set(OVERLAYS.values())), "destination collides with the fission monitor")

    report.update({"fixture": out.strip().splitlines()[-1], "mutations_rejected": rejected,
                   "sources": {p.name: digest(p.read_bytes()) for p in OVERLAYS}, "problems": problems})
    (OUT / "verify-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print("PASSED" if not problems else "FAILED")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
