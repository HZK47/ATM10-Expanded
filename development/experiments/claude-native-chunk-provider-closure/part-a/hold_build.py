"""Shared offline build steps for the part-a native chunk-ticket hold companions.

Each component's build.py imports this module by name. Every native input is pinned by SHA-256 and the build
stops on the first mismatch. Nothing here launches Minecraft, writes shared plans or touches worlds.
"""
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib
from zipfile import ZipFile

PART = Path(__file__).resolve().parent
ROOT = PART.parents[3]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import locked_jars, write_zip  # noqa: E402

OUT_ROOT = ROOT / "testing/claude-native-chunk-provider-closure-a"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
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
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
# The four exact Integrated.210 packages this part was traced against (base and three variants).
CANDIDATES = ("", "-stellar-1", "-mobility-1", "-skyfall-1")
FIXTURE_SOURCE = PART / "common/SavedTicketFixture.java"
FIXTURE_MAIN = "dev.atmx.chunkclosure.fixture.SavedTicketFixture"
REINSTATE_ORDER = ("gatherTicketsById", "List.forEach", "Method reinstatePersistentChunks:")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with Path(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def check(path, expected):
    require(digest(path) == expected, f"Exact selected bytes differ: {Path(path).name}")


def lf_bytes(path):
    return Path(path).read_text(encoding="utf-8").encode()


def invoke(tool, *arguments, cwd=ROOT):
    return subprocess.check_output([str(JDK / f"{tool}.exe"), *map(str, arguments)], cwd=cwd,
                                   encoding="utf-8", errors="replace", timeout=120)


def inspect(classpath, class_name, option="-c"):
    return invoke("javap", "-p", "-s", option, "-classpath", classpath, class_name)


def method(bytecode, prefix):
    selected = [part for part in re.split(r"(?=^  [^ \r\n])", bytecode, flags=re.M)
                if part.startswith("  " + prefix)]
    require(len(selected) == 1, f"Expected one native method: {prefix}")
    return selected[0]


def ticket_users(jar):
    """Classes in the provider that touch NeoForge or vanilla chunk tickets."""
    users = []
    with ZipFile(jar) as archive:
        for name in archive.namelist():
            if name.endswith(".class"):
                code = archive.read(name)
                if (b"TicketController" in code and b"forceChunk" in code) or b"setChunkForced" in code:
                    users.append(name.removesuffix(".class"))
    return sorted(users)


def mod_metadata(jar):
    with ZipFile(jar) as archive:
        return tomllib.loads(archive.read("META-INF/neoforge.mods.toml").decode())["mods"][0]


def verify_platform():
    for path, expected in PLATFORM.items():
        check(path, expected)
    neo = inspect(NEO, "net.neoforged.neoforge.common.world.chunk.ForcedChunkManager")
    restore = method(neo, "public static void reinstatePersistentChunks(")
    positions = [restore.index(marker) for marker in REINSTATE_ORDER]
    require(positions == sorted(positions) and "LoadingValidationCallback.validateTickets:" in neo,
            "Native validation no longer precedes saved ticket attachment")
    add = method(neo, "static <T extends java.lang.Comparable<? super T>> boolean forceChunk(")
    require(add.index("Map.containsKey:") < add.index("IllegalArgumentException"),
            "NeoForge no longer resolves controllers by registered id")
    return {path.name: sha for path, sha in PLATFORM.items()} | {SPONGE.name: digest(SPONGE)}


def verify_candidates(provider, provider_sha, mod_id):
    """Confirm the provider is pinned in every exact Integrated.210 lock and the hold is not yet selected."""
    profiles = {}
    for variant in CANDIDATES:
        receipt = json.loads((ROOT / f"reference/audits/integrated-development-candidate-210{variant}.json").read_bytes())
        directory = ROOT / receipt["archive_directory"]
        files = [directory / f"ATM10-Expanded-{side}.zip" for side in ("Client", "Server")]
        require({f.name: digest(f) for f in files} == receipt["archive_sha256"],
                f"Candidate archive changed: {receipt['version']}")
        with ZipFile(files[0]) as client, ZipFile(files[1]) as server:
            raw = server.read("release-lock.json")
            require(raw == client.read("overrides/atm10-expanded/release-lock.json")
                    and sha256(raw).hexdigest() == receipt["shared_lock_sha256"],
                    f"Candidate lock changed: {receipt['version']}")
            lock = json.loads(raw)
            require((lock["minecraft"], lock["neoforge"]) == ("1.21.1", "21.1.266"), "Platform differs")
            require(locked_jars(lock).get(provider.name) == provider_sha,
                    f"Provider not pinned in {receipt['version']}: {provider.name}")
            require(mod_id not in {row["mod_id"] for row in (*lock["additions"], *lock.get("replacements", ()))},
                    f"Hold already selected in {receipt['version']}")
        profiles[receipt["version"]] = {"archive_sha256": receipt["archive_sha256"],
                                        "shared_lock_sha256": receipt["shared_lock_sha256"]}
    return profiles


def classpath(*providers):
    flag = "-DlegacyClassPath="
    lines = NEO.with_name("win_args.txt").read_text(encoding="utf-8").splitlines()
    paths = next(line.removeprefix(flag) for line in lines if line.startswith(flag)).split(os.pathsep)
    libs = [(PROFILE / name).resolve(strict=True) for name in paths]
    require(all(path.is_relative_to(LIBRARIES) and path.suffix == ".jar" for path in libs) and SPONGE in libs,
            "Unexpected detached library scope")
    return os.pathsep.join(path.as_posix() for path in dict.fromkeys((PATCHED, SRG, EXTRA, NEO, *providers, *libs)))


def args_file(path, arguments):
    path.write_text("\n".join(f'"{argument}"' for argument in arguments) + "\n", encoding="utf-8", newline="\n")
    return "@" + str(path)


def compile_sources(scratch, sources, dependency_path):
    classes = scratch / "classes"
    classes.mkdir()
    parameters = ("--release", "21", "-proc:none", "-encoding", "UTF-8", "-Xlint:-options", "-classpath",
                  dependency_path, "-d", classes.as_posix(), *(Path(p).as_posix() for p in sources))
    invoke("javac", args_file(scratch / "compile.args", parameters), cwd=scratch)
    return classes


def run_fixture(scratch, classes, dependency_path, main, expected):
    arguments = ("-Xmx256m", "-classpath", os.pathsep.join((classes.as_posix(), dependency_path)), main)
    output = invoke("java", args_file(scratch / "fixture.args", arguments), cwd=scratch)
    require(expected in output.splitlines(), f"Detached fixture outcome differs:\n{output}")
    return expected


def package(scratch, source, artifact, mod, package_path, classes, class_names, mixins):
    """Write the companion with only server-side mixins and verify the compiled selectors are strict."""
    config_name = f"{mod}.mixins.json"
    meta = "META-INF/neoforge.mods.toml"
    config = json.loads(lf_bytes(source / config_name))
    require(config["server"] == list(mixins) and "mixins" not in config and "client" not in config
            and config["injectors"] == {"defaultRequire": 1}, "Companion mixins must be dedicated-server only")
    toml = tomllib.loads(lf_bytes(source / "neoforge.mods.toml").decode())
    require(toml["mods"][0]["modId"] == mod and toml["mixins"] == [{"config": config_name}], "Metadata differs")
    members = {meta: lf_bytes(source / "neoforge.mods.toml"), config_name: lf_bytes(source / config_name)}
    for name in class_names:
        member = f"{package_path}/{name}.class"
        members[member] = (classes / member).read_bytes()
    path = scratch / artifact
    write_zip(path, members)
    with ZipFile(path) as archive:
        require(set(archive.namelist()) == members.keys() and archive.testzip() is None, "Artifact readback differs")
    return path


def strict_selectors(compiled, expected_count):
    """Every injector in a hold must be require=1 and allow=1 so a changed target fails loudly."""
    require(compiled.count("require=1") == expected_count and compiled.count("allow=1") == expected_count,
            f"Expected {expected_count} strict injectors")


def publish(path, payload):
    if path.exists():
        require(path.read_bytes() == payload, f"Frozen output differs: {path.name}")
    else:
        with path.open("xb") as stream:
            stream.write(payload)


def source_pins(source):
    own = {p.name: sha256(lf_bytes(p)).hexdigest() for p in sorted(source.iterdir())
           if p.is_file() and p.suffix in {".java", ".json", ".toml", ".py", ".md"}}
    shared = {f"../{p.relative_to(PART).as_posix()}": sha256(lf_bytes(p)).hexdigest()
              for p in (PART / "hold_build.py", FIXTURE_SOURCE)}
    return own | shared


def finish(out, artifact_name, payload, receipt):
    publish(out / artifact_name, payload)
    record = out / "verification.json"
    publish(record, (json.dumps(receipt, indent=2) + "\n").encode())
    print(receipt["detached"])
    print(out / artifact_name, receipt["archive_sha256"])
    print(record, digest(record))
