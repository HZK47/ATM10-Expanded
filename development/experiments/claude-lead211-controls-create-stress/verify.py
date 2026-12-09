"""Statically verify the Create stress monitor against the packaged Integrated.211 pairs (read-only).

    py -3.13 -B development/experiments/claude-lead211-controls-create-stress/verify.py

Checks: archive and provider pins, no overlay path or manual-name collision in any 211 variant,
the native Create peripheral contract by javap, the exact-Cobalt program fixture, and two
mutations that the fixture must reject. No Minecraft launch. Report: testing/claude-lead211-controls/.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1].parent
OUT = ROOT / "testing/claude-lead211-controls"
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
PINS = {
    "create-1.21.1-6.0.10.jar": "ef87fe5709f1ba1f5b8bb20a2925b5afb4669e178fd6d8bf10c167759eefe37a",
    "cc-tweaked-1.21.1-forge-1.120.2.jar": "e8651fe24b384e925e563c9ad077644744474e2e7c0adb8e6d5b4757598dce9f",
    "OpenLoader-neoforge-1.21.1-21.1.5.jar": "c0becabbb2d45c254e959d3a26a0237dacdfccb7cde85de98c4b863057e842ff",
}
COBALT = "META-INF/jarjar/cobalt-0.9.9.jar"
VARIANTS = ["0.1.0-dev.integrated.211" + s for s in ("", "-mobility.1", "-skyfall.1", "-stellar.1")]
PACK = "config/openloader/packs/atmx_create_stress_monitor/"
OVERLAYS = {
    HERE / "pack.mcmeta": PACK + "pack.mcmeta",
    HERE / "atmx_create_stress.lua": PACK + "data/computercraft/lua/rom/programs/atmx_create_stress.lua",
    HERE / "kubejs/create_stress_monitor.json":
        "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/create_stress_monitor.json",
}
PLAN = HERE / "proposed-plan.json"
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


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"variants": {}}
    for name, expected in PINS.items():
        check(digest((MODS / name).read_bytes()) == expected, f"pin mismatch {name}")

    # Packages: checksum list, overlay path and manual-name collisions in every 211 variant.
    entry = json.loads(OVERLAYS[HERE / "kubejs/create_stress_monitor.json"] and (HERE / "kubejs/create_stress_monitor.json").read_text(encoding="utf-8"))
    for version in VARIANTS:
        base = ROOT / "testing/packaged-candidates" / version
        sums = dict(line.split()[::-1] for line in (base / "SHA256SUMS.txt").read_text().splitlines())
        receipt = json.loads((ROOT / "reference/audits" / ("integrated-development-candidate-" + version.rsplit("integrated.", 1)[1].replace(".", "-") + ".json")).read_text())
        names = [c if isinstance(c, str) else c.get("name") for c in receipt["components"]]
        check("computercraft-provider-selection" in names and "field-manual" in names, f"{version}: missing provider or manual component")
        found = {}
        for archive in ("Server", "Client"):
            path = base / f"ATM10-Expanded-{archive}.zip"
            check(digest(path.read_bytes()) == sums.get(path.name.lstrip("*")) or digest(path.read_bytes()) == sums.get("*" + path.name), f"{version}: {archive} checksum")
            with ZipFile(path) as zf:
                members = set(zf.namelist())
                prefix = "overlay/" if archive == "Server" else "overrides/atm10-expanded/overlay/"
                clash = [d for d in OVERLAYS.values() if prefix + d in members]
                check(not clash, f"{version} {archive}: overlay collisions {clash}")
                check(not any(m.lower().endswith("/atmx_create_stress.lua") or "atmx_create_stress_monitor" in m for m in members), f"{version} {archive}: name clash")
                folder = prefix + "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
                check(folder + "categories/operations.json" in members, f"{version} {archive}: operations category missing")
                titles = [json.loads(zf.read(m)).get("name") for m in members if m.startswith(folder + "entries/") and m.endswith(".json")]
                check(entry["name"] not in titles, f"{version} {archive}: manual title clash")
                found[archive] = len(titles)
        report["variants"][version] = {"server_sha256": digest((base / "ATM10-Expanded-Server.zip").read_bytes()), "manual_entries": found}
    # Recipe IDs: this component adds no recipes, advancements or loot tables.
    check(not any(d.endswith(("recipe", "advancement")) or "/recipe/" in d for d in OVERLAYS.values()), "unexpected recipe overlay")

    # Native Create peripheral contract.
    create = MODS / "create-1.21.1-6.0.10.jar"
    base_pkg = "com.simibubi.create.compat.computercraft.implementation.peripherals."
    stress = javap(create, base_pkg + "StressGaugePeripheral", "-p", "-v")
    speed = javap(create, base_pkg + "SpeedGaugePeripheral", "-p", "-v")
    check("String Create_Stressometer" in stress and "String Create_Speedometer" in speed, "peripheral type names changed")
    for text, methods in ((stress, ("getStress", "getStressCapacity")), (speed, ("getSpeed",))):
        pub = re.findall(r"public (?:final )?(?:float|java\.lang\.String|void) (\w+)\(", text)
        check(sorted(set(pub) - {"getType", "prepareComputerEvent"}) == sorted(methods), f"unexpected public methods {pub}")
        check(text.count("dan200.computercraft.api.lua.LuaFunction") == len(methods), "LuaFunction count differs")
    check("public final float getStress();" in stress and "public final float getStressCapacity();" in stress and "public final float getSpeed();" in speed, "float getters changed")

    # Program fixture on the exact Cobalt of the pinned CC: Tweaked.
    work = OUT / "cobalt"
    work.mkdir(exist_ok=True)
    with ZipFile(MODS / "cc-tweaked-1.21.1-forge-1.120.2.jar") as cc:
        (work / "cobalt.jar").write_bytes(cc.read(COBALT))
    fixture = lambda program: java("--class-path", work / "cobalt.jar", HERE / "fixtures/RunProgram.java", HERE / "fixtures/stress_fixture.lua", program)
    out = fixture(HERE / "atmx_create_stress.lua")
    check("PASS exact Cobalt CraftOS stress monitor cases: 12" in out, "fixture did not pass 12 cases")
    source = (HERE / "atmx_create_stress.lua").read_text()
    mutations = {
        "unreadable gauge reported safe": source.replace("alarm = true -- an unreadable", "alarm = false -- an unreadable"),
        "terminate leaves alarm on": source.replace("setAlarm(false)\nif not ok", "if not ok"),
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

    # Plan consistency.
    plan = json.loads(PLAN.read_text())
    component = next(iter(plan["components"].values()))
    check(plan["parent"] == {"version": "0.1.0-preview.20", "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
                             "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}, "plan parent")
    check({o["destination"] for o in component["overlays"]} == set(OVERLAYS.values()), "plan overlays differ")
    for o in component["overlays"]:
        check(digest((ROOT / o["source"]).read_bytes()) == o["sha256"], f"plan hash differs: {o['source']}")

    report.update({"fixture": out.strip().splitlines()[-1], "mutations_rejected": rejected,
                   "sources": {p.name: digest(p.read_bytes()) for p in OVERLAYS}, "problems": problems})
    (OUT / "verify-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print("PASSED" if not problems else "FAILED")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
