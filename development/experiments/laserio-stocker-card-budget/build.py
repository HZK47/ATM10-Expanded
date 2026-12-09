"""Add exact Stocker Regulate budgeting to the selected shared LaserIO companion."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from source_edits import with_stocker_regulation

SOURCE = Path(__file__).resolve().parent
INGRESS = SOURCE.parent / "laserio-energy-ingress"
SCHEDULED = SOURCE.parent / "laserio-scheduled-card-budget"
OLD = run_path(str(INGRESS / "build.py"))
OLD_EDIT = run_path(str(SCHEDULED / "source_edits.py"))["update"]
BASE, ROOT, invoke, require, check = (OLD[key] for key in ("BASE", "ROOT", "invoke", "require", "check"))
LASER, LASER_PIN, HELPER, HELPER_PIN = (OLD[key] for key in ("LASER", "LASER_PIN", "HELPER", "HELPER_PIN"))
MOD, PACKAGE, NODE = (OLD[key] for key in ("MOD", "PACKAGE", "NODE"))
OUT = ROOT / "testing/laserio-stocker-card-budget-build"
PARENT = "atmx-laserio-energy-ingress-0.1.2.jar"
PARENT_SHA = "86756de54243dfd41ca3839bd068e21e8c19d09c31a5b5d4c52f76324ce5fa03"
ARTIFACT = "atmx-laserio-energy-ingress-0.1.3.jar"
META = "META-INF/neoforge.mods.toml"
MIXINS = "atmxlaserfe.mixins.json"
HOOK = "dev/atmx/laserfe/mixin/LaserPassiveIngressMixin.class"
METHOD = "regulateEnergyStocker(Lcom/direwolf20/laserio/util/StockerCardCache;" \
         "Lnet/neoforged/neoforge/energy/IEnergyStorage;)Z"
RESULT = "PASS Stocker Regulate uses shared hard ceiling, exact source debit, refusal and slot isolation"
TEXT = ("build.py", "source_edits.py", "StockerRegulationFixture.java", "README.md")
PAIRS = {
    "0.1.0-dev.integrated.204": (
        "990232a067020556213175733b00d59a447243c274f1991a91afaee741e4dc89",
        "136608e9f1f4e0b24aa89d0d6dfc0c1a14e7a9b88888d09f042e91edd421f9a5",
        "078923611332c784319a396614dbcf8f7e79c467c518e7b0bf4218340cfd232f",
    ),
    "0.1.0-dev.integrated.204-mobility.1": (
        "b83f0379aba4bea6ebb48ba7463c64feb0add13a0dc6fae92538628181b3e1a5",
        "01348205fb62751dd962b2c2a1eed6781b79e3e27f287152f64e36e64e0fb967",
        "1807f0406919ceb57a341674b6f22ccab19d5ac6fd020c2cfd2591a53cdac4eb",
    ),
    "0.1.0-dev.integrated.204-skyfall.1": (
        "fe25d8c1057adb9b2f3a614f24b8024ecd0fad796d6158694f618fd593c90905",
        "9f862ee06de5c3b2b2ca36919488e5c7ec9555afcec10f28c23af1acd160e054",
        "acac0e97f6686964b19b4d0a25b28ca08d23dfca168c4d06ae1e9bd5c00ef913",
    ),
    "0.1.0-dev.integrated.204-stellar.1": (
        "319cd530d56df7dc4bf49c5bd79d5ba0c6a2ede6d5042f939bff3728eb994dc0",
        "763210ed44399270217b4d05fdd0c7bb71d37f8dba1c3c174c986479df3b3d3b",
        "f72a850c3f3c78d0b969e0aef9d119687b7446fd68863f5fc99c3482d0993303",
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


def inspect_native():
    disassembly = invoke("javap", "-c", "-p", "-s", "-classpath", LASER, NODE)
    method = BASE["method"]
    regulate = method(disassembly, "public boolean regulateEnergyStocker(")
    pulls = "Method extractEnergy:(Lcom/direwolf20/laserio/util/ExtractorCardCache;" \
            "Lnet/neoforged/neoforge/energy/IEnergyStorage;I)Z"
    require("descriptor: " + METHOD.removeprefix("regulateEnergyStocker") in regulate
            and regulate.count(pulls) == 1 and regulate.index("StockerCardCache.extractAmt:") < regulate.index("Math.min:")
            < regulate.index(pulls) and "StockerCardCache.exact:" not in regulate
            and "extractEnergyExact:" not in regulate, "Regulate's single ordinary native dispatch changed")
    stock = method(disassembly, "public boolean stockEnergy(")
    require(stock.index("Level.isLoaded:") < stock.index("getAttachedEnergyTank:")
            < stock.index("regulateEnergyStocker:") < stock.index("findEnergyForStocker:"),
            "Native loaded source and independent fill dispatch changed")
    receive = method(disassembly, "public int receiveEnergy(")
    require(re.search(r"instanceof\s+#\d+\s+// class .*StockerCardCache\s+\d+: ifeq\s+89\s+\d+: goto\s+144", receive)
            and "Method sendReceivedEnergy:" in receive, "External FE now treats a Stocker itself as an extracting card")
    pull = method(disassembly, "public boolean extractEnergy(")
    require(re.search(r"iconst_0\s+\d+: invokeinterface[^\n]+IEnergyStorage.extractEnergy:\(IZ\)I", pull)
            and re.search(r"iconst_0\s+\d+: invokeinterface[^\n]+IEnergyStorage.receiveEnergy:\(IZ\)I\s+\d+: pop", pull)
            and "getChannelMatchInserters:" in pull and "getNextRR:" in pull,
            "Native route, measured source and unconfirmed receiver boundaries changed")
    fill = method(disassembly, "public boolean findEnergyForStocker(")
    require("Map.entrySet:" in fill and re.search(r"iconst_0\s+\d+: invokeinterface[^\n]+IEnergyStorage.receiveEnergy:\(IZ\)I\s+\d+: pop",
                                               fill), "Stocker Fill's separate settlement changed and needs review")
    amount = method(invoke("javap", "-c", "-p", "-classpath", LASER,
                           "com.direwolf20.laserio.common.items.cards.CardEnergy"), "public static int getEnergyExtractAmt(")
    require(amount.index("ENERGY_CARD_EXTRACT_AMT:") < amount.index("MAX_FE_TICK:") < amount.index("ItemStack.getOrDefault:")
            and "Math.min:" not in amount, "Native persisted custom rates are now clamped by the provider")


def compile_at(work, group, source, cp, fixture_paths=()):
    folder = work / group
    folder.mkdir()
    classes = folder / "classes"
    classes.mkdir()
    generated = folder / "LaserPassiveIngressMixin.java"
    generated.write_text(source, encoding="utf-8", newline="\n")
    args = folder / "compile.args"
    paths = (generated, *fixture_paths)
    args.write_text("\n".join(["--release 21", "-proc:none", "-encoding UTF-8", "-classpath", f'"{cp}"',
        "-d", f'"{classes.as_posix()}"', *(f'"{path.as_posix()}"' for path in paths)]) + "\n", encoding="utf-8")
    invoke("javac", "@" + str(args), cwd=folder)
    return classes


def build(work, original):
    prior = work / PARENT
    prior.write_bytes(original)
    cp = os.pathsep.join((LASER.as_posix(), HELPER.as_posix(), prior.as_posix(), BASE["classpath"](work)))
    raw_source = (INGRESS / "LaserPassiveIngressMixin.java").read_text(encoding="utf-8")
    reconstructed = OLD_EDIT(raw_source)
    before = compile_at(work, "before", reconstructed, cp)
    with ZipFile(BytesIO(original)) as jar:
        files = {name: jar.read(name) for name in jar.namelist()}
    require((before / HOOK).read_bytes() == files[HOOK], "Reconstructed original binding differs from exact .204 bytecode")
    fixtures = (INGRESS / "LaserIngressFixture.java", SCHEDULED / "ScheduledBudgetFixture.java",
                SOURCE / "StockerRegulationFixture.java")
    after = compile_at(work, "after", with_stocker_regulation(reconstructed), cp, fixtures)
    require(files[META].count(b'version="0.1.2"') == 1
            and json.loads(files[MIXINS])["mixins"] == ["LaserPassiveIngressMixin", "LaserPercentageLimitMixin"],
            "Picked the wrong arithmetic and scheduled-budget predecessor")
    files[META] = files[META].replace(b'version="0.1.2"', b'version="0.1.3"')
    files[HOOK] = (after / HOOK).read_bytes()
    target = work / ARTIFACT
    BASE["write_zip"](target, files)
    binding = invoke("javap", "-p", "-v", "-classpath", target, PACKAGE + ".mixin.LaserPassiveIngressMixin")
    require(binding.count("require=1") == 6 and binding.count(METHOD) == 2 and "atmx$meterStockerRegulation" in binding
            and "LaserScheduledPull.transfer:" in binding and "getStackInSlot:" in binding and "MAX_FE_TICK:" in binding,
            "One exact Stocker hook must compose with the shared upstream and scheduled hooks")
    with ZipFile(BytesIO(original)) as old, ZipFile(target) as new:
        changed = sorted(name for name in old.namelist() if old.read(name) != new.read(name))
        require(new.testzip() is None and set(new.namelist()) == set(old.namelist())
                and changed == sorted((META, HOOK)), "Only metadata and the exact shared Mixin can change")

    passes = []
    for fixture in fixtures:
        run_args = work / f"{fixture.stem}.args"
        run_args.write_text(f'-Xmx192m\n-cp "{after.as_posix()}{os.pathsep}{target.as_posix()}{os.pathsep}{cp}"\n'
                            f'{PACKAGE}.{fixture.stem}\n', encoding="utf-8")
        output = invoke("java", "@" + str(run_args), cwd=work)
        line, = [line[line.index("PASS "):] for line in output.splitlines() if "PASS " in line]
        passes.append(line)
    require(passes[-1] == RESULT, "Detached Stocker budget result differs")
    return target.read_bytes(), passes


def main():
    prior, pins = verify_selection()
    inspect_native()
    require(OUT.resolve() == OUT, "Expected an ordinary isolated output path")
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUT, prefix="laserio-stocker-") as work:
        artifact, passes = build(Path(work), prior)
    evidence = {
        "requirements": ["GRID-02"], "side": "both", "version": "0.1.3", "mod_id": MOD,
        "artifact": ARTIFACT, "artifact_sha256": digest(artifact), "replaced_sha256": PARENT_SHA,
        "exact_profiles": {version: dict(zip(("client_sha256", "server_sha256", "lock_sha256"), values, strict=True))
                           for version, values in PAIRS.items()},
        "provider_sha256": pins, "native_hook": f"{NODE}.{METHOD} exact ordinary extractEnergy call",
        "changed_members": [HOOK, META], "added_members": [],
        "detached": passes, "minecraft_launched": False,
        "held_native_boundary": "Stocker Fill and rollback of foreign post-debit receiver shortfalls stay native.",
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
