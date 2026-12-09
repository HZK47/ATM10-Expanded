"""Shared offline build and verification helpers for the native chunk-provider closure adapters.

Each adapter folder has its own build.py that imports this module (it is put on sys.path by the adapter).
Pattern follows development/experiments/infusion-pylon-native-ticket-hold/build.py:
verify the four exact Integrated.209 package pairs and the provider pin, inspect native bytecode with javap,
compile with javac against the pinned NeoForge 21.1.266 server profile, package a dedicated-server-only Mixin
JAR, run a detached Java fixture with the real provider classes, and write a verification receipt.
Minecraft is never launched.
"""
from hashlib import file_digest, sha256
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

LANE = Path(__file__).resolve().parents[1]
ROOT = LANE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import locked_jars, write_zip  # noqa: E402

OUT_ROOT = ROOT / "testing/claude-native-chunk-provider-closure"
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
CANDIDATES = ROOT / "downloads/candidates"
PROFILE = ROOT / "testing/release-server-0.1.0-dev.integrated.21"
LIBRARIES = PROFILE / "libraries"
NEO = LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar"
PATCHED = NEO.with_name("neoforge-21.1.266-server.jar")
SRG = LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar"
EXTRA = SRG.with_name("server-1.21.1-20240808.144430-extra.jar")
SPONGE = LIBRARIES / "net/fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/sponge-mixin-0.16.4+mixin.0.8.7.jar"
PLATFORM = {
    NEO: "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    PATCHED: "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    SRG: "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
    EXTRA: "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd",
}
COORDINATOR = "atm10-native-lease-experiment-0.11.2.jar"
COORDINATOR_SHA = "3a21e8f44b3725ef771d7d515910a80cdf39a1f51db466c1690eb4416bbad80b"
# version: (client zip, server zip, release-lock.json) SHA-256
PAIRS = {
    "0.1.0-dev.integrated.209": (
        "6856eb355909340e2235cacb6f2023bf05da46acf478018123c53e92f4dcea6f",
        "ede209c78f0ce974bed27c058dc1469f8c26e72b4b5d91ac4267ca2265b53f9b",
        "17cc585751e62998ad68ac5886ea1a647e28260fc36c270932918a105706d7ef"),
    "0.1.0-dev.integrated.209-mobility.1": (
        "432ebc39b461edb449a40542d32d2999f6dc93d3c2232a56de6d1d113ca90e87",
        "d921589772f7b5bf93b8d4d47a0aee82a20a1bea48173d9752f86ea8dd366aa1",
        "832ec2bb1dc94b04943831d65c93cc1b9d8b5ec0774718977c2c64216bef9e60"),
    "0.1.0-dev.integrated.209-skyfall.1": (
        "1d52df65cba22abf283308ccdd0bfbcf83ceef566165678d89a04443fb897397",
        "35034592ddc99a9c3e5437baaae075c1b4bf4ade2c956c0c2146c59a9d7fcb62",
        "512463e59dc3677ce8fcbfaf1a06a52956f9de09addc63ca6df26a0fc731d49c"),
    "0.1.0-dev.integrated.209-stellar.1": (
        "df13d512b7d24f260c86999886825783aa257a5c5e5230eba0b77c5a6e428a74",
        "f9e5cd6510f021be196f5d1894dad13d2e01957253b79fbbd44f4262d0a01ed8",
        "0816aaa4ad3b5e5bc15407d0d7694236cd7377fd6f1f8e9a9744f4a45ba5bd01"),
}
# Integrated.209 holds owned by claude-wave-chunks; this lane must leave them unchanged.
EXISTING_HOLDS = ("naturesaura", "aeinfinitybooster", "neovitae", "rftoolsbuilder", "mahoutsukai")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def check(path, expected):
    require(digest(path) == expected, f"Exact selected bytes differ: {Path(path).name}")


def verify_pairs(provider_pins, mod_id=None, absent_overlays=()):
    """Verify the four exact package pairs, their shared lock, and each provider pin in every lock.

    provider_pins maps JAR filename -> SHA-256. mod_id (the new adapter's id) must not already be packaged.
    absent_overlays are server ZIP entries (e.g. "overlay/config/goety/goety-mobs.toml") that must not exist yet.
    Returns {version: lock} for further checks.
    """
    locks = {}
    for version, (client_sha, server_sha, lock_sha) in PAIRS.items():
        base = ROOT / "testing/packaged-candidates" / version
        client, server = (base / f"ATM10-Expanded-{side}.zip" for side in ("Client", "Server"))
        check(client, client_sha)
        check(server, server_sha)
        with ZipFile(client) as client_zip, ZipFile(server) as server_zip:
            raw = server_zip.read("release-lock.json")
            require(raw == client_zip.read("overrides/atm10-expanded/release-lock.json")
                    and sha256(raw).hexdigest() == lock_sha, f"Paired release lock differs: {version}")
            lock = json.loads(raw)
            jars = locked_jars(lock)
            require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266"),
                    f"Platform differs: {version}")
            require(jars.get(COORDINATOR) == COORDINATOR_SHA, f"Budget coordinator differs: {version}")
            for name, sha in provider_pins.items():
                require(jars.get(name) == sha, f"Provider pin differs in {version}: {name}")
            names = set(server_zip.namelist())
            for entry in absent_overlays:
                require(entry not in names, f"Overlay already packaged in {version}: {entry}")
            if mod_id:
                rows = (*lock["additions"], *lock.get("replacements", ()))
                require(not any(row.get("mod_id") == mod_id for row in rows), f"{mod_id} already packaged: {version}")
        locks[version] = lock
    for path, sha in PLATFORM.items():
        check(path, sha)
    return locks


def invoke(tool, *arguments, cwd=ROOT):
    return subprocess.check_output([str(JDK / f"{tool}.exe"), *map(str, arguments)], cwd=cwd,
                                   encoding="utf-8", errors="replace", timeout=120)


def inspect(jar, class_name, option="-c"):
    return invoke("javap", "-p", "-s", "-constants", option, "-classpath", jar, class_name)


def method(bytecode, prefix):
    """Return the single javap method block whose declaration starts with prefix (after two spaces)."""
    selected = [part for part in re.split(r"(?=^  [^ \r\n])", bytecode, flags=re.M) if part.startswith("  " + prefix)]
    require(len(selected) == 1, f"Expected one native method: {prefix} (found {len(selected)})")
    return selected[0]


def mod_metadata(jar):
    with ZipFile(jar) as archive:
        return tomllib.loads(archive.read("META-INF/neoforge.mods.toml").decode())["mods"][0]


def nested(jar, names, folder):
    """Extract jar-in-jar libraries (META-INF/jarjar/<name>) into folder; return their paths."""
    out = []
    with ZipFile(jar) as archive:
        for name in names:
            target = Path(folder) / name
            target.write_bytes(archive.read("META-INF/jarjar/" + name))
            out.append(target)
    return out


def classpath(*extra):
    flag = "-DlegacyClassPath="
    lines = NEO.with_name("win_args.txt").read_text(encoding="utf-8").splitlines()
    paths = next(line.removeprefix(flag) for line in lines if line.startswith(flag)).split(os.pathsep)
    libs = [(PROFILE / name).resolve(strict=True) for name in paths]
    require(all(path.is_relative_to(LIBRARIES) and path.suffix == ".jar" for path in libs) and SPONGE in libs,
            "Unexpected detached library scope")
    return os.pathsep.join(Path(p).as_posix() for p in dict.fromkeys((PATCHED, SRG, EXTRA, NEO, *extra, *libs)))


def normalized(source, name):
    return (Path(source) / name).read_text(encoding="utf-8").encode()


def compile_package(source, scratch, java_files, mod_id, artifact_name, extra_classpath=(), resources=None):
    """Compile java_files (relative to source) and package every non-fixture class plus metadata.

    Classes whose simple name ends with 'Fixture' stay out of the JAR. The mixin config must list only
    "server" mixins. Returns (artifact path, classes dir, classpath string).
    """
    scratch = Path(scratch)
    classes = scratch / "classes"
    classes.mkdir()
    cp = classpath(*extra_classpath)
    args = scratch / "compile.args"
    args.write_text("\n".join(("--release", "21", "-proc:none", "-encoding", "UTF-8", "-classpath", f'"{cp}"',
                               "-d", f'"{classes.as_posix()}"',
                               *(f'"{(Path(source) / name).as_posix()}"' for name in java_files))) + "\n",
                    encoding="utf-8")
    invoke("javac", "@" + str(args), cwd=scratch)
    mixin_config = f"{mod_id}.mixins.json"
    entries = {"META-INF/neoforge.mods.toml": normalized(source, "neoforge.mods.toml"),
               mixin_config: normalized(source, mixin_config)}
    config = json.loads(entries[mixin_config])
    require(config.get("server") and "mixins" not in config and "client" not in config,
            "Adapters must apply only on the dedicated server")
    for path in classes.rglob("*.class"):
        relative = path.relative_to(classes).as_posix()
        if not Path(relative).stem.split("$")[0].endswith("Fixture"):
            entries[relative] = path.read_bytes()
    for name, data in (resources or {}).items():
        entries[name] = data
    artifact = scratch / artifact_name
    write_zip(artifact, entries)
    return artifact, classes, cp


def run_fixture(scratch, artifact, classes, cp, fixture, expected_last_line):
    run = Path(scratch) / "run.args"
    fixture_cp = os.pathsep.join((Path(artifact).as_posix(), Path(classes).as_posix(), cp))
    run.write_text(f'-Xmx256m\n--class-path "{fixture_cp}"\n{fixture}\n', encoding="utf-8")
    result = invoke("java", "@" + str(run), cwd=scratch).strip()
    lines = result.splitlines()
    require(lines and lines[-1] == expected_last_line, f"Detached fixture outcome differs: {result}")
    return result


def write_outputs(name, files, receipt):
    """Overwrite this adapter's outputs under testing/claude-native-chunk-provider-closure/<name>/."""
    out = OUT_ROOT / name
    out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for filename, payload in files.items():
        (out / filename).write_bytes(payload)
        hashes[filename] = sha256(payload).hexdigest()
    receipt = {**receipt, "outputs_sha256": hashes,
               "paired_release_sha256": {v: dict(zip(("client", "server", "lock"), p, strict=True))
                                         for v, p in PAIRS.items()},
               "platform_sha256": {p.name: s for p, s in PLATFORM.items()} | {SPONGE.name: digest(SPONGE)},
               "minecraft_runtime": "NOT RUN"}
    path = out / "verification.json"
    path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8", newline="\n")
    for filename, pin in hashes.items():
        print(out / filename, pin)
    print(path, digest(path))
    return hashes


def scratch_dir(name):
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    return TemporaryDirectory(prefix=f"{name}-", dir=OUT_ROOT)
