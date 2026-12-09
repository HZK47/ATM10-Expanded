"""Compile the unbundled recovery sources against the exact Integrated.194 Stellar pair."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
TESTING = ROOT / "testing"
OWNED_PREFIXES = ("atmx-stellar-", "atmx-colony-paid-delivery", "modular_machinery_reborn-")
UPSTREAM_PREFIXES = ("Mekanism-", "ftb-chunks-", "ftb-library-", "ftb-teams-", "architectury-")


def exact_libraries(work, payload):
    audit = ROOT / "reference/audits/integrated-development-candidate-194-stellar-1.json"
    receipt = json.loads(audit.read_bytes())
    candidate = ROOT / receipt["archive_directory"]
    paths = []
    with (
        ZipFile(candidate / "ATM10-Expanded-Server.zip") as server,
        ZipFile(candidate / "ATM10-Expanded-Client.zip") as client,
        ZipFile(ROOT / "downloads/ServerFiles-8.6.zip") as original,
    ):
        locked = server.read("release-lock.json")
        if (hashlib.sha256(locked).hexdigest() != receipt["shared_lock_sha256"]
                or locked != client.read("overrides/atm10-expanded/release-lock.json")):
            raise ValueError("Integrated.194 Stellar lock differs")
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
            if hashlib.sha256(data).hexdigest() != row["sha256"]:
                raise ValueError(f"Locked provider differs: {name}")
            path = work / name
            path.write_bytes(data)
            paths.append(path.as_posix())
    return paths


def compile_sources(work, compiler, detached):
    sys.path.insert(0, str(ROOT / "development/experiments/provider-reference-remaining"))
    from record_candidate import payload

    providers = exact_libraries(work, payload)
    sources = sorted(SOURCE.glob("*.java"))
    if detached:
        sources.append(SOURCE / "fixture/CoolantRecoveryFixture.java")
    classes = work / "classes"
    classes.mkdir()
    classpath = os.pathsep.join((compiler["classpath"](work), *providers))
    argfile = work / "javac.args"
    args = (
        "--release", "21", "-proc:none", "-encoding", "UTF-8",
        "-Xmaxerrs", "30", "-classpath", f'"{classpath}"', "-d",
        f'"{classes.as_posix()}"', *(f'"{path.as_posix()}"' for path in sources),
    )
    argfile.write_text("\n".join(args) + "\n", encoding="utf-8")
    print(f"Compiling {len(sources)} Stellar sources against {len(providers)} selected providers.", flush=True)
    subprocess.run([str(compiler["JAVAC"]), f"@{argfile}"], cwd=work, check=True, timeout=45)
    print("Compiler exit 0", flush=True)
    if detached:
        runtime = work / "java.args"
        runtime.write_text(
            f'-Xmx256m\n-classpath "{classes.as_posix()}{os.pathsep}{classpath}"\n'
            'dev.atmx.stellar.commissioning.CoolantRecoveryFixture\n.\n',
            encoding="utf-8",
        )
        output = subprocess.check_output([str(compiler["JAVAC"].with_name("java.exe")), f"@{runtime}"],
                                         cwd=work, encoding="utf-8", timeout=45)
        if "PASS native coolant journal, split saves, durable handoff, and worker observation" not in output:
            raise ValueError(f"Detached Stellar fixture did not report success:\n{output}")
        print(output.strip())
    return classes, [Path(path) for path in providers]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detached", action="store_true", help="Check native NBT and journal recovery without launching Minecraft.")
    option = parser.parse_args()
    compiler = run_path(str(ROOT / "development/experiments/paid-water-separator/build.py"))
    with TemporaryDirectory(prefix="stellar-coolant-compile-", dir=TESTING) as directory:
        work = Path(directory)
        if work.resolve(strict=True).parent != TESTING:
            raise ValueError("Expected the temporary compiler directory inside testing")
        compile_sources(work, compiler, option.detached)


if __name__ == "__main__":
    main()
