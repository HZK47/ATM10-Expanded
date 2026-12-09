"""Rebuild the exact LaserIO Fill helper with the validated batch commit cap."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
CLAUDE = SOURCE.parent / "claude-wave-grid/laserio-stocker-fill-budget"
OLD = run_path(str(CLAUDE / "build.py"))
ROOT, IO, check, require, invoke = (OLD[key] for key in ("ROOT", "BASE", "check", "require", "invoke"))
OUT = ROOT / "testing/laserio-stocker-fill-validated-cap-build"
DRAFT = OLD["OUT"] / OLD["ARTIFACT"]
DRAFT_PIN = "17a48f8510793480f2fc6f126518c12b0a02be255f16f09591c1183fdd5143c1"
DRAFT_RECEIPT = "9044fd6a0ee6b1e1232638aaf117d4c95223f704ed6ddb0fd0207f262715390e"
ARTIFACT = "atmx-laserio-energy-ingress-0.1.5.jar"
META, HELPER, INNER = OLD["META"], *OLD["HELPER_ADDED"]
NATIVE = OLD["LASER"]
BUDGET = OLD["HELPER"]
EXTRA = {
    "0.1.0-dev.integrated.207": (
        "e914d64a4242d9077e35e38e22de028fc7002a7abe028093d7dd6012e36a7ac8",
        "e61b3a69b45cc13b061d20829253a4372fa326689bc5f5119d03e00f9dfd7106",
        "8bc2a6920d172fe765bff2b3f69772f0b6d507c1f344384cf2a6cc16f0b107cf",
    ),
    "0.1.0-dev.integrated.207-stellar.1": (
        "1f1d80ea347c7ca5fa738599d14790d1d61cfe2c52bd69aa4dabc18c983930b3",
        "df63c6fe776cddcec8882cf80cea23e20ccd7355a3b568eccced36afdda8450e",
        "001ae1087fed0b72b37cbcd4fcbf16aedca153851ed32422137539de644461f1",
    ),
}
PREVIOUS_PASS = "PASS frozen 0.1.4 reproduces false-preview debit at zero and small native deficits"
UPDATE_PASS = "PASS 0.1.5 closes false-preview debit at zero and caps the positive native deficit"


def digest(raw):
    return sha256(raw).hexdigest()


def verify_selection():
    _, inherited = OLD["verify_selection"]()
    check(DRAFT, DRAFT_PIN)
    check(OLD["OUT"] / "verification.json", DRAFT_RECEIPT)
    profiles = dict(EXTRA)
    for suffix in ("", "-mobility-1", "-skyfall-1", "-stellar-1"):
        path = ROOT / f"reference/audits/integrated-development-candidate-206{suffix}.json"
        receipt = json.loads(path.read_bytes())
        archives = receipt["archive_sha256"]
        profiles[receipt["version"]] = (archives["ATM10-Expanded-Client.zip"],
                                        archives["ATM10-Expanded-Server.zip"], receipt["shared_lock_sha256"])
    paired = {}
    for version, (cpin, spin, lpin) in sorted(profiles.items()):
        directory = ROOT / "testing/packaged-candidates" / version
        client = directory / "ATM10-Expanded-Client.zip"
        server = directory / "ATM10-Expanded-Server.zip"
        check(client, cpin)
        check(server, spin)
        with ZipFile(client) as client_zip, ZipFile(server) as server_zip:
            raw = server_zip.read("release-lock.json")
            prefix = "overrides/atm10-expanded/"
            require(raw == client_zip.read(prefix + "release-lock.json") and digest(raw) == lpin,
                    "Expected an exact paired release lock")
            lock = json.loads(raw)
            require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266")
                    and inherited.items() <= IO["locked_jars"](lock).items(),
                    "The selected provider set changed")
            for name in (OLD["PARENT"], BUDGET.name):
                member = "overlay/mods/" + name
                contents = server_zip.read(member)
                require(contents == client_zip.read(prefix + member) and digest(contents) == inherited[name],
                        "Shared predecessor bytes differ")
        paired[version] = {"client_sha256": cpin, "server_sha256": spin, "lock_sha256": lpin}
    return paired, inherited


def compile_sources(work, name, classpath, *sources):
    classes = work / name
    classes.mkdir()
    args = work / f"{name}.args"
    args.write_text("\n".join(("--release 21", "-proc:none", "-encoding UTF-8", "-classpath",
        f'"{classpath}"', "-d", f'"{classes.as_posix()}"', *(f'"{path.as_posix()}"' for path in sources))) + "\n",
        encoding="utf-8")
    invoke("javac", "@" + str(args), cwd=work)
    return classes


def run_fixture(work, name, classpath, mode=""):
    location = work / f"{name}-{mode}.args"
    location.write_text(f'-Xmx192m\n-cp "{classpath}"\n{OLD["PACKAGE"]}.{name}\n{mode}\n', encoding="utf-8")
    output = invoke("java", "@" + str(location), cwd=work)
    line, = [line[line.index("PASS "):] for line in output.splitlines() if "PASS " in line]
    return line


def build(work):
    environment = os.pathsep.join((BUDGET.as_posix(), NATIVE.as_posix(), IO["classpath"](work)))
    before_cp = os.pathsep.join((DRAFT.as_posix(), environment))
    existing = {name: data for name, data in unpack(DRAFT).items()}
    before = compile_sources(work, "old-helper", before_cp, CLAUDE / "LaserStockerFill.java")
    after = compile_sources(work, "new-helper", before_cp, SOURCE / "LaserStockerFill.java")
    for member in (HELPER, INNER):
        require((before / member).read_bytes() == existing[member], "Unable to reproduce frozen draft helper")
    require((after / INNER).read_bytes() == existing[INNER], "The native debit interface changed")
    require((after / HELPER).read_bytes() != existing[HELPER], "Expected the validated Fill implementation delta")
    files = dict(existing)
    files[HELPER] = (after / HELPER).read_bytes()
    before_version = b'version="0.1.4"'
    require(files[META].count(before_version) == 1, "The draft metadata version differs")
    files[META] = files[META].replace(before_version, b'version="0.1.5"')
    output = work / ARTIFACT
    IO["write_zip"](output, files)
    readback = unpack(output)
    require(readback.keys() == existing.keys() and {name for name in readback if readback[name] != existing[name]}
            == {HELPER, META}, "The successor changes more than the helper and the version")

    fixtures = (SOURCE / "ValidatedFillFixture.java", CLAUDE / "StockerFillFixture.java",
                OLD["PREDECESSOR"] / "StockerRegulationFixture.java", OLD["INGRESS"] / "LaserIngressFixture.java",
                OLD["SCHEDULED"] / "ScheduledBudgetFixture.java")
    fixture_classes = compile_sources(work, "fixtures", before_cp, *fixtures)
    previous_cp = os.pathsep.join((fixture_classes.as_posix(), before_cp))
    updated_cp = os.pathsep.join((fixture_classes.as_posix(), output.as_posix(), environment))
    previous = run_fixture(work, "ValidatedFillFixture", previous_cp, "predecessor")
    successor = run_fixture(work, "ValidatedFillFixture", updated_cp, "successor")
    require((previous, successor) == (PREVIOUS_PASS, UPDATE_PASS), "The detached before-after fixture differs")
    return output.read_bytes(), [previous, successor, *(run_fixture(work, path.stem, updated_cp) for path in fixtures[1:])]


def unpack(path):
    with ZipFile(path) as jar:
        require(jar.testzip() is None and len(jar.namelist()) == len(set(jar.namelist())), "Malformed artifact")
        return {name: jar.read(name) for name in jar.namelist()}


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Use the isolated output path")
    profiles, providers = verify_selection()
    OLD["inspect_fill"]()
    OLD["inspect_regulate"]()
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUT, prefix="fill-cap-") as work:
        artifact, passes = build(Path(work))
    evidence = {
        "requirements": ["GRID-02", "GRID-04"], "side": "both", "mod_id": OLD["MOD"], "version": "0.1.5",
        "artifact": ARTIFACT, "artifact_sha256": digest(artifact), "derived_from_sha256": DRAFT_PIN,
        "derived_from_receipt_sha256": DRAFT_RECEIPT, "selected_replaces_sha256": OLD["PARENT_SHA"],
        "exact_profiles": profiles, "provider_sha256": providers, "changed_members": [META, HELPER],
        "detached": passes, "minecraft_launched": False,
        "source_sha256": {name: digest((SOURCE / name).read_bytes())
                          for name in ("README.md", "build.py", "LaserStockerFill.java", "ValidatedFillFixture.java")},
    }
    IO["publish"](OUT / ARTIFACT, artifact)
    proof = OUT / "verification.json"
    IO["publish"](proof, (json.dumps(evidence, sort_keys=True, indent=2) + "\n").encode())
    print(*passes, sep="\n")
    print(evidence["artifact_sha256"], OUT / ARTIFACT)
    print(digest(proof.read_bytes()), proof)


if __name__ == "__main__":
    main()
