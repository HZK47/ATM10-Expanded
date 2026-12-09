"""Detached Stellar coolant step check and 0.2.72 console candidate against the exact Integrated.205-stellar.1 pair.

Steps:
1. Read the Integrated.205-stellar.1 lock and extract the selected providers into testing/claude-wave-stellar.
2. Confirm that the packaged owner console is the 0.2.71 build receipt and that the lane patch starts from its exact sources.
3. Run CoolantStepRefusalFixture in "original" mode against the packaged classes. This records the existing behavior.
4. Compile the two patched sources ahead of the same JAR. Run the fixture in "patched" mode, then the packaged
   CoolantRecoveryFixture against the patched classes as a regression check.
5. Assemble atmx-stellar-owner-console-0.2.72.jar by replacing only the two patched classes and their nested classes.
   Bump the version metadata and write a receipt. Existing outputs are never overwritten with different bytes.

Nothing launches Minecraft or applies Mixins.
"""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


LANE = Path(__file__).resolve().parent
ROOT = LANE.parents[2]
OUTPUT = ROOT / "testing" / "claude-wave-stellar"
UPSTREAM_SOURCE = ROOT / "development/experiments/stellar-coolant-checkpoint-integration"
AUDIT = ROOT / "reference/audits/integrated-development-candidate-205-stellar-1.json"
RECEIPT_071 = ROOT / "testing/stellar-coolant-checkpoint-build/verification.json"

PARENT = "atmx-stellar-owner-console-0.2.71.jar"
PARENT_SHA256 = "e47bbd2f724158e042bcfbdd586bc633119b89dad4563c707cc6df7353bb4450"
CANDIDATE = "atmx-stellar-owner-console-0.2.72.jar"
PATCHED = ("StellarCoolantHold.java", "StellarCoolantAdjacencyRecovery.java")
PATCHED_PREFIXES = (
    "dev/atmx/stellar/commissioning/StellarCoolantHold",
    "dev/atmx/stellar/commissioning/StellarCoolantAdjacencyRecovery",
)
OWNED_PREFIXES = ("atmx-stellar-", "atmx-colony-paid-delivery", "modular_machinery_reborn-")
UPSTREAM_PREFIXES = ("Mekanism-", "ftb-chunks-", "ftb-library-", "ftb-teams-", "architectury-")
ORIGINAL_PASS = "PASS original coolant step balances and refusal images"
PATCHED_PASS = "PASS patched coolant step balances and refusal images"
RECOVERY_PASS = "PASS native coolant journal, split saves, durable handoff, and worker observation"


def digest(data):
    return sha256(data).hexdigest()


def extract_providers(directory):
    """Write the exact selected providers from the Integrated.205-stellar.1 lock, as the 0.2.71 build did for .194."""
    sys.path.insert(0, str(ROOT / "development/experiments/provider-reference-remaining"))
    from record_candidate import payload

    receipt = json.loads(AUDIT.read_bytes())
    candidate = ROOT / receipt["archive_directory"]
    directory.mkdir(parents=True)
    paths = {}
    with (
        ZipFile(candidate / "ATM10-Expanded-Server.zip") as server,
        ZipFile(candidate / "ATM10-Expanded-Client.zip") as client,
        ZipFile(ROOT / "downloads/ServerFiles-8.6.zip") as original,
    ):
        locked = server.read("release-lock.json")
        if (digest(locked) != receipt["shared_lock_sha256"]
                or locked != client.read("overrides/atm10-expanded/release-lock.json")):
            raise ValueError("Integrated.205-stellar.1 lock differs from its receipt")
        lock = json.loads(locked)
        for row in (*lock["additions"], *lock["baseline_server_jars"]):
            if row.get("filename", "").startswith(OWNED_PREFIXES) and row.get("server"):
                name = row["filename"]
                data = payload(row, client, server)[0]
            elif Path(row.get("path", "")).name.startswith(UPSTREAM_PREFIXES):
                name = Path(row["path"]).name
                data = original.read(row["path"])
            else:
                continue
            if digest(data) != row["sha256"]:
                raise ValueError(f"Locked provider differs: {name}")
            path = directory / name
            path.write_bytes(data)
            paths[name] = path
    return paths


def check_baseline(providers):
    if digest(providers[PARENT].read_bytes()) != PARENT_SHA256:
        raise ValueError("The Integrated.205-stellar.1 owner console is not the 0.2.71 receipt")
    receipt = json.loads(RECEIPT_071.read_bytes())
    if receipt["artifact_sha256"] != PARENT_SHA256:
        raise ValueError("Unexpected 0.2.71 build receipt")
    for name in PATCHED:
        if digest((UPSTREAM_SOURCE / name).read_bytes()) != receipt["source_sha256"][name]:
            raise ValueError(f"Packaged source changed since the 0.2.71 receipt: {name}")
    shared = sorted(set(receipt["providers_sha256"]) & set(providers))
    changed = [name for name in shared if digest(providers[name].read_bytes()) != receipt["providers_sha256"][name]]
    if changed:
        raise ValueError(f"Providers differ from the 0.2.71 evidence: {changed}")
    return shared


def javac(compiler, work, classpath, sources, classes):
    classes.mkdir(parents=True)
    argfile = work / f"{classes.name}.javac.args"
    args = ("--release", "21", "-proc:none", "-encoding", "UTF-8", "-Xmaxerrs", "30",
            "-classpath", f'"{classpath}"', "-d", f'"{classes.as_posix()}"',
            *(f'"{Path(path).as_posix()}"' for path in sources))
    argfile.write_text("\n".join(args) + "\n", encoding="utf-8")
    subprocess.run([str(compiler["JAVAC"]), f"@{argfile}"], cwd=work, check=True, timeout=90)


def java(compiler, work, classpath, main, *args):
    argfile = work / f"{main.rsplit('.', 1)[-1]}-{'-'.join(args) or 'run'}.java.args"
    argfile.write_text(f'-Xmx256m\n-classpath "{classpath}"\n{main}\n' + "".join(f"{a}\n" for a in args),
                       encoding="utf-8")
    result = subprocess.run([str(compiler["JAVAC"].with_name("java.exe")), f"@{argfile}"], cwd=work,
                            capture_output=True, encoding="utf-8", timeout=90)
    if result.returncode != 0:
        raise ValueError(f"{main} {args} failed:\n{result.stdout}\n{result.stderr}")
    return result.stdout.strip()


def assemble(parent, patched_classes, destination):
    with ZipFile(parent) as jar:
        names = jar.namelist()
        if len(names) != len(set(names)) or jar.testzip() is not None:
            raise ValueError("Duplicate or damaged parent member")
        members = {name: jar.read(name) for name in names if not name.endswith("/")}
    replaced = {name for name in members if name.startswith(PATCHED_PREFIXES)}
    compiled = {path.relative_to(patched_classes).as_posix(): path.read_bytes()
                for path in patched_classes.rglob("*.class")}
    compiled = {name: data for name, data in compiled.items() if name.startswith(PATCHED_PREFIXES)}
    if not replaced <= compiled.keys():
        raise ValueError(f"A parent nested class would be left stale: {sorted(replaced - compiled.keys())}")
    meta = members["META-INF/neoforge.mods.toml"]
    if meta.count(b'version="0.2.71"') != 1:
        raise ValueError("Unexpected Stellar version metadata")
    members["META-INF/neoforge.mods.toml"] = meta.replace(b'version="0.2.71"', b'version="0.2.72"')
    members.update(compiled)
    with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=9) as jar:
        for name, content in sorted(members.items()):
            jar.writestr(ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0)), content,
                         compress_type=ZIP_DEFLATED, compresslevel=9)
    return sorted(replaced), sorted(compiled.keys() - replaced)


def publish(path, data):
    if path.exists() and path.read_bytes() != data:
        raise ValueError(f"Would replace a different existing output at {path}")
    if not path.exists():
        with path.open("xb") as handle:
            handle.write(data)


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    work = OUTPUT / "work"
    if work.exists():
        shutil.rmtree(work)
    work.mkdir()
    compiler = run_path(str(ROOT / "development/experiments/paid-water-separator/build.py"))
    providers = extract_providers(work / "providers")
    shared = check_baseline(providers)
    print(f"Baseline: packaged {PARENT} {PARENT_SHA256}; {len(shared)} providers match the 0.2.71 evidence.")

    base = os.pathsep.join((compiler["classpath"](work), *(p.as_posix() for p in providers.values())))
    fixture = LANE / "fixture/CoolantStepRefusalFixture.java"
    recovery_fixture = UPSTREAM_SOURCE / "fixture/CoolantRecoveryFixture.java"

    original = work / "original-classes"
    javac(compiler, work, base, [fixture], original)
    original_out = java(compiler, work, f"{original.as_posix()}{os.pathsep}{base}",
                        "dev.atmx.stellar.commissioning.CoolantStepRefusalFixture", "original")
    if ORIGINAL_PASS not in original_out:
        raise ValueError(original_out)
    print(original_out)

    patched = work / "patched-classes"
    javac(compiler, work, base, [*(LANE / "src" / name for name in PATCHED), fixture, recovery_fixture], patched)
    patched_cp = f"{patched.as_posix()}{os.pathsep}{base}"
    patched_out = java(compiler, work, patched_cp, "dev.atmx.stellar.commissioning.CoolantStepRefusalFixture",
                       "patched")
    if PATCHED_PASS not in patched_out:
        raise ValueError(patched_out)
    print(patched_out)
    recovery_out = java(compiler, work, patched_cp, "dev.atmx.stellar.commissioning.CoolantRecoveryFixture", ".")
    if RECOVERY_PASS not in recovery_out:
        raise ValueError(recovery_out)
    print("Regression:", recovery_out)

    runtime = work / "runtime-classes"
    shutil.copytree(patched, runtime, ignore=shutil.ignore_patterns("*Fixture*.class"))
    jar = work / CANDIDATE
    replaced, added = assemble(providers[PARENT], runtime, jar)
    data = jar.read_bytes()
    receipt = {
        "requirements": ["ENERGY-02", "ENERGY-03"],
        "profile": "0.1.0-dev.integrated.205-stellar.1",
        "parent": {"artifact": PARENT, "sha256": PARENT_SHA256},
        "artifact": CANDIDATE,
        "artifact_sha256": digest(data),
        "source_sha256": {path.relative_to(LANE).as_posix(): digest(path.read_bytes()) for path in sorted(
            (*(LANE / "src").glob("*.java"), fixture, LANE / "verify.py"))},
        "providers_sha256": {name: digest(path.read_bytes()) for name, path in sorted(providers.items())},
        "replaced_members": replaced,
        "added_members": added,
        "mixin_configs_changed": False,
        "detached_results": {
            "original": original_out.splitlines(),
            "patched": patched_out.splitlines(),
            "packaged_recovery_fixture_on_patched_classes": recovery_out,
        },
        "runtime_mixin_application": "UNVERIFIED",
        "minecraft_launched": False,
    }
    publish(OUTPUT / CANDIDATE, data)
    publish(OUTPUT / "verification.json", (json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    print(f"{OUTPUT / CANDIDATE} {receipt['artifact_sha256']}")


if __name__ == "__main__":
    main()
