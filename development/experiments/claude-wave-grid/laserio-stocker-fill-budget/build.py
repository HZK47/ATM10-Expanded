"""Add exact Stocker Fill budgeting to the selected shared LaserIO companion (0.1.3 -> 0.1.4)."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from runpy import run_path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
EXPERIMENTS = SOURCE.parents[1]
PREDECESSOR = EXPERIMENTS / "laserio-stocker-card-budget"
sys.path.insert(0, str(PREDECESSOR))
PRIOR = run_path(str(PREDECESSOR / "build.py"))
sys.path.remove(str(PREDECESSOR))
# Both components name their edit module source_edits, so load this one by path.
EDITS = run_path(str(SOURCE / "source_edits.py"))
FILL, with_stocker_fill = EDITS["FILL"], EDITS["with_stocker_fill"]

BASE, ROOT, invoke, require, check = (PRIOR[key] for key in ("BASE", "ROOT", "invoke", "require", "check"))
LASER, LASER_PIN, HELPER, HELPER_PIN = (PRIOR[key] for key in ("LASER", "LASER_PIN", "HELPER", "HELPER_PIN"))
MOD, PACKAGE, NODE, HOOK, META, MIXINS = (PRIOR[key] for key in ("MOD", "PACKAGE", "NODE", "HOOK", "META", "MIXINS"))
INGRESS, SCHEDULED, OLD_EDIT = PRIOR["INGRESS"], PRIOR["SCHEDULED"], PRIOR["OLD_EDIT"]
with_stocker_regulation, compile_at, inspect_regulate = (PRIOR[key] for key in
                                                         ("with_stocker_regulation", "compile_at", "inspect_native"))
OUT = ROOT / "testing/claude-wave-grid/laserio-stocker-fill-budget"
PARENT = "atmx-laserio-energy-ingress-0.1.3.jar"
PARENT_SHA = "7abc5d2c935623623f5d1a61f0f9695f2b21344a08af7423b86183fc43827f13"
ARTIFACT = "atmx-laserio-energy-ingress-0.1.4.jar"
HELPER_CLASS = "dev/atmx/laserfe/LaserStockerFill.class"
HELPER_ADDED = (HELPER_CLASS, "dev/atmx/laserfe/LaserStockerFill$SourceDebit.class")
RESULT = "PASS Stocker Fill uses shared hard ceiling, measured multi-source debits, Exact refusal and slot isolation"
TEXT = ("build.py", "source_edits.py", "LaserStockerFill.java", "StockerFillFixture.java", "README.md")
PAIRS = {
    "0.1.0-dev.integrated.205": (
        "e4a7e19b1822c54b9524439bb92ec5a14a530c43e313f8428c9f2058e3e2cce5",
        "ba953289d315d19d580bf2c5c9397b482a3c28959f65cdd8b42208312dadd4f4",
        "3b70c3e6aa445e9bf36bae5021a4a062ae75b8eab17bdefa379e1869f5cccd90",
    ),
    "0.1.0-dev.integrated.205-mobility.1": (
        "4ba51ba74be03ee051cc5863d810ba5e2e5d2670f1a6a1efc4232543484cac4b",
        "5ef2e779dcdfed67712676ca0725c0692bc4a11415829a6a60e7202dd07dade6",
        "35897888f3ea84a9bfb1543a44928445647593a4227e2c787c8433d82590bdf3",
    ),
    "0.1.0-dev.integrated.205-skyfall.1": (
        "910a44bf5c1b146e29579289ce18ce8b225387daebe208d3d6c822c6a1754b0e",
        "b6bbabe22d37f41f6d5ab9aa2702671172b9e24dd4bd7cec4fd45139c517a22f",
        "6187ecb54204e43627c1850a75dc3e6e0db4ff587871c6c43210008f014d85f6",
    ),
    "0.1.0-dev.integrated.205-stellar.1": (
        "d0e5defa27825f4178841d84ef2b20dfe2d5c001a7b0bd3900795650a5f7ce06",
        "ca1061d54185eea69b7b65ccf9fdf61759f1926703d393cd7557cd0166a20781",
        "20f3cdb7813c33fb717283a115e4cf4832903ef7bbf6e929c795796be7198588",
    ),
}


def digest(contents):
    return sha256(contents).hexdigest()


def verify_selection():
    check(LASER, LASER_PIN)
    check(HELPER, HELPER_PIN)
    pins = {LASER.name: LASER_PIN, HELPER.name: HELPER_PIN, PARENT: PARENT_SHA}
    prefix = "overrides/atm10-expanded/"
    prior = None
    for version, (client_sha, server_sha, lock_sha) in PAIRS.items():
        folder = ROOT / "testing/packaged-candidates" / version
        client, server = (folder / f"ATM10-Expanded-{side}.zip" for side in ("Client", "Server"))
        check(client, client_sha)
        check(server, server_sha)
        with ZipFile(client) as c, ZipFile(server) as s:
            raw = s.read("release-lock.json")
            require(raw == c.read(prefix + "release-lock.json") and digest(raw) == lock_sha, "Paired exact host lock differs")
            lock = json.loads(raw)
            installed = BASE["locked_jars"](lock)
            require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266")
                    and all(installed.get(name) == expected for name, expected in pins.items()),
                    f"Selected host or project provider differs: {version}")
            for name in (HELPER.name, PARENT):
                member = "overlay/mods/" + name
                effective = s.read(member)
                require(effective == c.read(prefix + member) and digest(effective) == pins[name],
                        f"Exact shared provider differs: {name}")
            require(prior is None or prior == effective, "Packaged predecessor differs by profile")
            prior = effective
    return prior, pins


def inspect_fill():
    """Pin the exact native Fill shape that the three hooks rely on."""
    disassembly = invoke("javap", "-c", "-p", "-s", "-classpath", LASER, NODE)
    fill = BASE["method"](disassembly, "public boolean findEnergyForStocker(")
    debit = "InterfaceMethod net/neoforged/neoforge/energy/IEnergyStorage.extractEnergy:(IZ)I"
    require("descriptor: " + FILL.removeprefix("findEnergyForStocker") in fill
            and fill.count("Method java/lang/Math.min:(II)I") == 1 and fill.count(debit) == 2
            and fill.index("StockerCardCache.extractAmt:") < fill.index("Math.min:") < fill.index("getChannelMatchInserters:"),
            "Fill no longer plans one card-rate batch before native routing")
    simulated, committed = (match.start() for match in re.finditer(re.escape(debit), fill))
    require(re.search(r"iconst_1\s+\d+: invokeinterface[^\n]+IEnergyStorage.extractEnergy:\(IZ\)I", fill[:simulated + 200])
            and re.search(r"iconst_0\s+\d+: invokeinterface[^\n]+IEnergyStorage.extractEnergy:\(IZ\)I",
                          fill[simulated + 10:committed + 200])
            and fill.index("StockerCardCache.exact:") < committed and fill.index("Map.entrySet:") < committed,
            "Native preview, Exact preflight and committed debit order changed")
    require(re.search(r"istore\s+12\s+\d+: aload_2\s+\d+: iload\s+12\s+\d+: iconst_0\s+\d+: invokeinterface[^\n]+"
                      r"IEnergyStorage.receiveEnergy:\(IZ\)I\s+\d+: pop", fill),
            "The Stocker credit no longer uses the committed source debit")


def build(work, original):
    prior = work / PARENT
    prior.write_bytes(original)
    cp = os.pathsep.join((LASER.as_posix(), HELPER.as_posix(), prior.as_posix(), BASE["classpath"](work)))
    raw_source = (INGRESS / "LaserPassiveIngressMixin.java").read_text(encoding="utf-8")
    reconstructed = with_stocker_regulation(OLD_EDIT(raw_source))
    before = compile_at(work, "before", reconstructed, cp)
    with ZipFile(BytesIO(original)) as jar:
        files = {name: jar.read(name) for name in jar.namelist()}
    require((before / HOOK).read_bytes() == files[HOOK], "Reconstructed binding differs from exact 0.1.3 bytecode")
    require(not any(name in files for name in HELPER_ADDED), "Predecessor already carries a Fill helper")
    fixtures = (INGRESS / "LaserIngressFixture.java", SCHEDULED / "ScheduledBudgetFixture.java",
                PREDECESSOR / "StockerRegulationFixture.java", SOURCE / "StockerFillFixture.java")
    after = compile_at(work, "after", with_stocker_fill(reconstructed), cp, (SOURCE / "LaserStockerFill.java", *fixtures))
    require(files[META].count(b'version="0.1.3"') == 1
            and json.loads(files[MIXINS])["mixins"] == ["LaserPassiveIngressMixin", "LaserPercentageLimitMixin"],
            "Picked the wrong Regulate predecessor")
    files[META] = files[META].replace(b'version="0.1.3"', b'version="0.1.4"')
    files[HOOK] = (after / HOOK).read_bytes()
    for name in HELPER_ADDED:
        files[name] = (after / name).read_bytes()
    target = work / ARTIFACT
    BASE["write_zip"](target, files)
    binding = invoke("javap", "-p", "-v", "-classpath", target, PACKAGE + ".mixin.LaserPassiveIngressMixin")
    require(binding.count("require=1") == 9 and FILL in binding and "atmx$meterStockerFill" in binding
            and "atmx$boundStockerFillBatch" in binding and "atmx$meterStockerFillDebit" in binding
            and "LaserStockerFill.transfer:" in binding and "atmx$meterStockerRegulation" in binding
            and "LaserScheduledPull.transfer:" in binding and "MAX_FE_TICK:" in binding,
            "Three exact Fill hooks must compose with the shared upstream, scheduled and Regulate hooks")
    with ZipFile(BytesIO(original)) as old, ZipFile(target) as new:
        changed = sorted(name for name in old.namelist() if old.read(name) != new.read(name))
        added = sorted(set(new.namelist()) - set(old.namelist()))
        require(new.testzip() is None and set(old.namelist()) <= set(new.namelist())
                and changed == sorted((META, HOOK)) and added == sorted(HELPER_ADDED),
                "Only metadata, the shared Mixin and the Fill helper can change")

    passes = []
    for fixture in fixtures:
        run_args = work / f"{fixture.stem}.args"
        run_args.write_text(f'-Xmx192m\n-cp "{after.as_posix()}{os.pathsep}{target.as_posix()}{os.pathsep}{cp}"\n'
                            f'{PACKAGE}.{fixture.stem}\n', encoding="utf-8")
        output = invoke("java", "@" + str(run_args), cwd=work)
        line, = [line[line.index("PASS "):] for line in output.splitlines() if "PASS " in line]
        passes.append(line)
    require(passes[-1] == RESULT, "Detached Stocker Fill result differs")
    return target.read_bytes(), passes


def main():
    prior, pins = verify_selection()
    inspect_regulate()
    inspect_fill()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT, prefix="build-") as work:
        artifact, passes = build(Path(work), prior)
    evidence = {
        "requirements": ["GRID-02", "GRID-04"], "side": "both", "version": "0.1.4", "mod_id": MOD,
        "artifact": ARTIFACT, "artifact_sha256": digest(artifact), "replaced_sha256": PARENT_SHA,
        "exact_profiles": {version: dict(zip(("client_sha256", "server_sha256", "lock_sha256"), values, strict=True))
                           for version, values in PAIRS.items()},
        "provider_sha256": pins,
        "native_hook": f"{NODE}.{FILL} whole method, single Math.min batch, committed extractEnergy ordinal 1",
        "changed_members": [HOOK, META], "added_members": list(HELPER_ADDED),
        "detached": passes, "minecraft_launched": False,
        "held_native_boundary": "Rollback of foreign post-debit receiver shortfalls stays native.",
        "source_sha256_lf": {name: digest((SOURCE / name).read_text(encoding="utf-8").encode()) for name in TEXT},
    }
    BASE["publish"](OUT / ARTIFACT, artifact)
    verification = OUT / "verification.json"
    BASE["publish"](verification, (json.dumps(evidence, indent=2, sort_keys=True) + "\n").encode())
    print("\n".join(passes))
    print(evidence["artifact_sha256"], OUT / ARTIFACT)
    print(digest(verification.read_bytes()), verification)


if __name__ == "__main__":
    main()
