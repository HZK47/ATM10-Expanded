"""Verify the MI blast furnace steel feed program against the pinned SFM 4.34.0 interpreter and the Integrated.214 package.

    py -3.13 -B development/experiments/claude-lead216-energy02-sfm/verify.py

Detached only: no Minecraft launch. Report: testing/claude-lead216-energy02-sfm/verify-report.json.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "testing/claude-lead216-energy02-sfm"
JAVA = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/java.exe")
PROFILE = ROOT / "testing/release-server-0.1.0-dev.integrated.21"
LIBRARIES = PROFILE / "libraries"
NEOFORGE = LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar"
PATCHED = NEOFORGE.with_name("neoforge-21.1.266-server.jar")
ANTLR = LIBRARIES / "org/antlr/antlr4-runtime/4.13.1/antlr4-runtime-4.13.1.jar"
SRG = LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar"
EXTRA = SRG.with_name("server-1.21.1-20240808.144430-extra.jar")
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
SFM = "Super Factory Manager (SFM)-MC1.21.1-4.34.0.jar"
MI = "Modern-Industrialization-2.5.12.jar"
PINS = {
    SFM: "4b589e0b310133998f26f0c12c3ee8d367360be1771e0e96c951322cea6c7ad0",
}
FILE_PINS = {
    SRG: "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
    EXTRA: "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd",
    PATCHED: "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    NEOFORGE: "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
}
ARCHIVES = {  # reference/audits/integrated-development-candidate-214.json
    "ATM10-Expanded-Client.zip": "e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b",
    "ATM10-Expanded-Server.zip": "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd",
}
VARIANTS = ["0.1.0-dev.integrated.214" + s for s in ("", "-mobility.1", "-skyfall.1", "-stellar.1")]
PROGRAM = HERE / "mi_blast_furnace_steel_feed.sfml"
DEST = "blueprints/sfm/mi_blast_furnace_steel_feed.sfml"
FIXTURE = HERE / "fixture/SteelFeedFixture.java"
EXPECTED = "PASS parsed SFM steel batch feed: exact 1 carbon plus 4 iron dust, no overfeed on leftovers or short supply, steel drain"
problems = []


def digest(raw):
    return sha256(raw).hexdigest()


def check(ok, text):
    if not ok:
        problems.append(text)


def run_fixture(work, program):
    prefix = "-DlegacyClassPath="
    raw = next(l.removeprefix(prefix) for l in NEOFORGE.with_name("win_args.txt").read_text(encoding="utf-8").splitlines() if l.startswith(prefix))
    paths = [(PROFILE / p).resolve(strict=True) for p in raw.split(os.pathsep)]
    assert all(p.is_relative_to(LIBRARIES) and p.suffix == ".jar" for p in paths), "unexpected library scope"
    cp = os.pathsep.join(p.as_posix() for p in dict.fromkeys((work, PATCHED, SRG, EXTRA, NEOFORGE, MODS / SFM, ANTLR, *paths)))
    args = work / "compile.args"
    args.write_text(f'--release 21\n-proc:none\n-classpath "{cp}"\n-d "{work.as_posix()}"\n"{FIXTURE.as_posix()}"\n', encoding="utf-8")
    subprocess.run([JAVA.with_name("javac.exe"), f"@{args}"], cwd=work, check=True, timeout=90)
    args = work / "run.args"
    args.write_text(f'-Xmx256m\n-classpath "{cp}"\n{FIXTURE.stem}\n"{Path(program).as_posix()}"\n', encoding="utf-8")
    result = subprocess.run([JAVA, f"@{args}"], cwd=work, capture_output=True, encoding="utf-8", errors="replace", timeout=90)
    return result.returncode == 0 and any(l.endswith(EXPECTED) for l in result.stdout.splitlines()), result.stdout + result.stderr


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    report = {"variants": {}}
    for name, pin in PINS.items():
        check(digest((MODS / name).read_bytes()) == pin, f"pin mismatch {name}")
    for path, pin in FILE_PINS.items():
        check(digest(path.read_bytes()) == pin, f"pin mismatch {path.name}")

    # The cycle is the unmodified MI recipe: 1 carbon dust + 4 iron dust -> 5 steel ingots (EU is paid by the machine).
    with ZipFile(MODS / MI) as z:
        raw = z.read("data/modern_industrialization/recipe/materials/blast_furnace/steel_with_carbon.json")
    check(digest((MODS / MI).read_bytes()) != "", "MI read")
    recipe = json.loads(raw)
    check(recipe["type"] == "modern_industrialization:blast_furnace" and recipe["eu"] == 16 and recipe["duration"] == 400, "MI recipe cost changed")
    inputs = {i.get("item") or "#" + i["tag"]: i["amount"] for i in recipe["item_inputs"]}
    check(inputs == {"modern_industrialization:carbon_dust": 1, "#c:dusts/iron": 4}, f"MI recipe inputs changed {inputs}")
    check(recipe["item_outputs"] == {"item": "modern_industrialization:steel_ingot", "amount": 5}, "MI recipe output changed")
    report["mi_jar_sha256"] = digest((MODS / MI).read_bytes())
    report["mi_recipe_sha256"] = digest(raw)

    for version in VARIANTS:
        base = ROOT / "testing/packaged-candidates" / version
        sums = {l.split()[1].lstrip("*"): l.split()[0] for l in (base / "SHA256SUMS.txt").read_text().splitlines() if l.strip()}
        found = {}
        for archive in ("Server", "Client"):
            path = base / f"ATM10-Expanded-{archive}.zip"
            raw = path.read_bytes()
            check(digest(raw) == sums.get(path.name), f"{version}: {archive} checksum")
            if version == VARIANTS[0]:
                check(digest(raw) == ARCHIVES[path.name], f"{version}: {archive} differs from the 214 receipt")
            with ZipFile(path) as zf:
                members = set(zf.namelist())
                prefix = "overlay/" if archive == "Server" else "overrides/atm10-expanded/overlay/"
                check(prefix + DEST not in members, f"{version} {archive}: overlay collision")
                check(not any(m.endswith("mi_blast_furnace_steel_feed.sfml") for m in members), f"{version} {archive}: name clash")
                found[archive] = sorted(m[len(prefix):] for m in members if m.startswith(prefix + "blueprints/"))
                check(not any("blast_furnace/steel" in m and m.startswith(prefix) for m in members), f"{version} {archive}: pack overrides the MI steel blast recipe")
        report["variants"][version] = {"server_sha256": digest((base / "ATM10-Expanded-Server.zip").read_bytes()), "blueprints": found["Server"]}

    source = PROGRAM.read_text(encoding="utf-8")
    for word in ("OUTPUT RETAIN", "INPUT", "FORGET", "IF "):
        check(word in source, f"program missing {word}")
    check(not re.search(r"\b(SET|REDSTONE\s+SET|FORGET\s+ALL)\b", source), "unexpected statement")
    work_root = OUT / "work"
    work_root.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="steel-", dir=work_root) as directory:
        work = Path(directory)
        ok, text = run_fixture(work, PROGRAM)
        check(ok, f"fixture failed:\n{text}")
        mutations = {
            "no empty-hatch guard": source.replace("IF blast_input TOP SIDE HAS EQ 0 modern_industrialization:carbon_dust\n       AND blast_input TOP SIDE HAS EQ 0 *:* WITH TAG c:dusts/iron THEN",
                                                    "IF supply_chest TOP SIDE HAS GE 1 modern_industrialization:carbon_dust THEN"),
            "no supply gate": source.replace("GE 4 *:* WITH TAG c:dusts/iron THEN", "GE 0 *:* WITH TAG c:dusts/iron THEN").replace("GE 1 modern_industrialization:carbon_dust\n           AND", "GE 0 modern_industrialization:carbon_dust\n           AND"),
            "oversized batch": source.replace("INPUT 4 *:* WITH TAG c:dusts/iron", "INPUT 8 *:* WITH TAG c:dusts/iron").replace("RETAIN 4 *:* WITH TAG c:dusts/iron", "RETAIN 8 *:* WITH TAG c:dusts/iron"),
            "no steel drain": source.replace("    OUTPUT modern_industrialization:steel_ingot TO steel_vault TOP SIDE", "    OUTPUT modern_industrialization:steel_ingot TO blast_input TOP SIDE"),
            "drains everything": source.replace("INPUT modern_industrialization:steel_ingot FROM blast_output", "INPUT FROM blast_output"),
        }
        rejected = {}
        for label, mutant in mutations.items():
            check(mutant != source, f"mutation did not change the program: {label}")
            path = work / "mutant.sfml"
            path.write_text(mutant, encoding="utf-8")
            good, _ = run_fixture(work, path)
            rejected[label] = not good
        check(all(rejected.values()), f"fixture accepted a mutant: {rejected}")
    plan = json.loads((HERE / "proposed-plan.json").read_text())
    component = plan["components"]["claude-lead216-energy02-sfm"]
    check([o["destination"] for o in component["overlays"]] == [DEST], "plan overlay differs")
    check(component["overlays"][0]["sha256"] == digest(PROGRAM.read_bytes()), "plan hash differs")
    report.update({"fixture": EXPECTED if not problems else "see problems", "mutations_rejected": rejected,
                   "program_sha256": digest(PROGRAM.read_bytes()), "fixture_sha256": digest(FIXTURE.read_bytes()),
                   "sfm_jar_sha256": PINS[SFM], "problems": problems})
    (OUT / "verify-report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    print("PASSED" if not problems else "FAILED")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
