"""Build and verify the dedicated Infusion Pylon ticket-add hold."""
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import locked_jars, write_zip

OUT = ROOT / "testing/infusion-pylon-native-ticket-hold-build"
ARTIFACT = "atmx-infusion-pylon-native-ticket-hold-0.1.0.jar"
MOD = "atmxpylonhold"
MIXIN = "dev.atmx.pylonhold.mixin.InfusionPylonTicketMixin"
MIXIN_CONFIG = f"{MOD}.mixins.json"
FIXTURE = "dev.atmx.pylonhold.InfusionPylonTicketFixture"
MANAGER = "net.permutated.pylons.util.ChunkManager"
META = "META-INF/neoforge.mods.toml"
ADD = "loadChunk(Ljava/util/UUID;Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;)V"
PROVIDER = ROOT / "downloads/ServerFiles-8.6/mods/pylons-1.21.1-5.4.2.jar"
PROVIDER_SHA = "aa650d4741dfc5506468d6472d30c2a98f91e38c4f5cde259eda471895d02ba7"
CONFIG = "config/pylons-server.toml"
CONFIG_SHA = "a80f8fe3078aaf0cc90795ff6328b9a17bbc63389debb91399301e37efe7a34f"
COORDINATOR = "atm10-native-lease-experiment-0.11.2.jar"
COORDINATOR_SHA = "3a21e8f44b3725ef771d7d515910a80cdf39a1f51db466c1690eb4416bbad80b"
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
PAIRS = {
    "0.1.0-dev.integrated.202": (
        "48ed3d10ecd9c396e2abd4f3a41383558b92c3d1f5b1719cbe7f58c1a89b698b",
        "a1e9677831c4c844c9c122df5a266b68b98c6cafc77faeaffc0cfde66ad412f1",
        "6e387634b2802574e25da18e7380e9ed48b79d3e7a31d7cb1b51128fbf33d1d3",
    ),
    "0.1.0-dev.integrated.202-mobility.1": (
        "4a334b2578cdc1aa8962e9e0c8dc44d7f06df3fc20194ddd00409b8c0fad3e4f",
        "cae83ad773faef78416edc4d6eb54aab57798e8b2e191345fcf0ab48f52b4b32",
        "0e643aaa57526177e053e04816d49bbb608ac374d2377b57122d3df3f1893fe1",
    ),
    "0.1.0-dev.integrated.202-skyfall.1": (
        "e521c74acb12cbcc23cfc1da750dbdc180998f29b6cb35115e63bca0a2514401",
        "c01c68c30106c402a4258e8207414cb589b987b588666b53fc34f2b2930c10fc",
        "0f7c25ceaca805badf16038e8e7683a319bb38c7342cd3f5861dee0004d9bef5",
    ),
    "0.1.0-dev.integrated.202-stellar.1": (
        "d789dfc97e33bb181651c938cf145e15311c416edc59c1857f8055f737a34ba0",
        "b4470f27aac99b1b062bf20d2c7a74ec3c0de9c155cc92241656d470a4502d28",
        "97c6263c26d30cc8bd09a3ed61d00bc78bab8d21a357cc96f6ebc5bf16b60fb3",
    ),
}
JAVA = ("InfusionPylonTicketMixin.java", "InfusionPylonTicketFixture.java")
TEXT = (*JAVA, MIXIN_CONFIG, "neoforge.mods.toml", "README.md", "build.py")
RESULT = "PASS compiled Pylons guard, native map lifecycle, pre-reinstatement and owner isolation"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def check(path, expected):
    require(digest(path) == expected, f"Exact selected bytes differ: {path.name}")


def normalized(name):
    return (SOURCE / name).read_text(encoding="utf-8").encode()


def verify_selection():
    with ZipFile(ROOT / "downloads/ServerFiles-8.6.zip") as original:
        raw_config = original.read(CONFIG)
    require(sha256(raw_config).hexdigest() == CONFIG_SHA
            and tomllib.loads(raw_config.decode())["infusion_pylon"]["infusionChunkloads"] is True,
            "Original Pylons config no longer shows a default-active bypass")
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
            require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266")
                    and jars.get(PROVIDER.name) == PROVIDER_SHA and jars.get(COORDINATOR) == COORDINATOR_SHA,
                    f"Provider or budget coordinator differs: {version}")
            require("overlay/" + CONFIG not in server_zip.namelist()
                    and not any(row["mod_id"] == MOD for row in (*lock["additions"], *lock.get("replacements", ()))),
                    f"Existing config or hold needs review: {version}")


def invoke(tool, *arguments, cwd=ROOT):
    return subprocess.check_output([str(JDK / f"{tool}.exe"), *map(str, arguments)], cwd=cwd,
                                   encoding="utf-8", errors="replace", timeout=60)


def inspect(jar, class_name, option="-c"):
    return invoke("javap", "-p", "-s", option, "-classpath", jar, class_name)


def method(bytecode, prefix):
    selected = [part for part in re.split(r"(?=^  [^ \r\n])", bytecode, flags=re.M) if part.startswith("  " + prefix)]
    require(len(selected) == 1, f"Expected one native method: {prefix}")
    return selected[0]


def inspect_native():
    with ZipFile(PROVIDER) as publisher:
        mod = tomllib.loads(publisher.read(META).decode())["mods"][0]
        require((mod["modId"], mod["version"]) == ("pylons", "5.4.2"), "Pylons metadata differs")
        force_users = []
        for name in publisher.namelist():
            if name.endswith(".class"):
                code = publisher.read(name)
                if b"/TicketController" in code and b"forceChunk" in code:
                    force_users.append(name)
        require(force_users == [MANAGER.replace(".", "/") + ".class"], "A second native ticket authority exists")
    code = inspect(PROVIDER, MANAGER)
    add = method(code, "public static void loadChunk(")
    remove = method(code, "public static void unloadChunk(")
    call = "TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;IIZZ)Z"
    require("descriptor: " + ADD.removeprefix("loadChunk") in add and add.count(call) == 1
            and add.index("infusionChunkloads") < add.index("Map.remove") < add.index("Map.put") < add.index(call)
            and re.search(r"iconst_1\s+\d+: iconst_0\s+\d+: invokevirtual[^\n]+" + re.escape(call), add),
            "The exact admission method no longer precedes native mutation")
    require(remove.count(call) == 1 and "Field unloaded:" in remove
            and re.search(r"iconst_0\s+\d+: iconst_0\s+\d+: invokevirtual[^\n]+" + re.escape(call), remove),
            "Separate native release no longer removes non-forced-tick block tickets")
    login = method(code, "public static void onLoginEvent(")
    logout = method(code, "public static void onLogoutEvent(")
    require("Method loadChunk:" in login and "getBlockEntity:" not in login and "Method unloadChunk:" in logout,
            "Known login replay or logout separation changed")
    for prefix in ("public static void beforeServerStopped(", "public static void afterServerStarted("):
        event = method(code, prefix)
        require(event.count("Map.clear:") == 2 and "Field loaded:" in event and "Field unloaded:" in event,
                "Pylons native map lifecycle changed")
    startup = method(code, "public static void validateTickets(")
    annotated = inspect(PROVIDER, MANAGER, "-v")
    require("TicketHelper.getBlockTickets:" in startup and "Set.forEach:" in startup
            and "getEntityTickets:" not in startup and "ServerLevel.getBlockEntity:" not in startup
            and "REF_invokeVirtual net/neoforged/neoforge/common/world/chunk/TicketHelper.removeAllTickets:"
                "(Lnet/minecraft/core/BlockPos;)V" in annotated,
            "Native startup no longer retires only its own saved block partition without loading")
    tick = method(inspect(PROVIDER, "net.permutated.pylons.machines.infusion.InfusionPylonTile"), "public void tick(")
    require(tick.count("ChunkManager.loadChunk:") == 1
            and tick.index("ChunkManager.loadChunk:") < tick.index("Method getEffects:") < tick.index("Player.addEffect:"),
            "Local effect application no longer follows the held call independently")
    neo = inspect(NEO, "net.neoforged.neoforge.common.world.chunk.ForcedChunkManager")
    restore = method(neo, "public static void reinstatePersistentChunks(")
    require(restore.index("gatherTicketsById") < restore.index("List.forEach") < restore.index("Method reinstatePersistentChunks:")
            and "LoadingValidationCallback.validateTickets:" in neo, "Native validation no longer precedes saved attachment")
    region = method(neo, "private static <T extends java.lang.Comparable<? super T>> void forceChunk(")
    require(len(re.findall(r"iconst_2\s+\d+: aload_3\s+\d+: iload\s+5\s+\d+: invokevirtual\s+#\d+\s+// Method "
                           r"net/minecraft/server/level/ServerChunkCache\.(?:add|remove)RegionTicket", region)) == 2,
            "Native ticket radius changed")


def classpath():
    flag = "-DlegacyClassPath="
    lines = NEO.with_name("win_args.txt").read_text(encoding="utf-8").splitlines()
    paths = next(line.removeprefix(flag) for line in lines if line.startswith(flag)).split(os.pathsep)
    libs = [(PROFILE / name).resolve(strict=True) for name in paths]
    require(all(path.is_relative_to(LIBRARIES) and path.suffix == ".jar" for path in libs) and SPONGE in libs,
            "Unexpected detached library scope")
    return os.pathsep.join(path.as_posix() for path in dict.fromkeys((PATCHED, SRG, EXTRA, NEO, PROVIDER, *libs)))


def publish(path, payload):
    if path.exists():
        require(path.read_bytes() == payload, f"Frozen output differs: {path.name}")
    else:
        with path.open("xb") as stream:
            stream.write(payload)


def build(scratch):
    classes = scratch / "classes"
    classes.mkdir()
    cp = classpath()
    args = scratch / "compile.args"
    args.write_text("\n".join(("--release", "21", "-proc:none", "-encoding", "UTF-8", "-classpath", f'"{cp}"',
        "-d", f'"{classes.as_posix()}"', *(f'"{(SOURCE / name).as_posix()}"' for name in JAVA))) + "\n",
        encoding="utf-8")
    invoke("javac", "@" + str(args), cwd=scratch)
    entries = {META: normalized("neoforge.mods.toml"), MIXIN_CONFIG: normalized(MIXIN_CONFIG)}
    config = json.loads(entries[MIXIN_CONFIG])
    require(config["server"] == ["InfusionPylonTicketMixin"] and "mixins" not in config,
            "The ticket hold must exist only on the dedicated server")
    compiled_path = MIXIN.replace(".", "/") + ".class"
    artifact = scratch / ARTIFACT
    write_zip(artifact, entries | {compiled_path: (classes / compiled_path).read_bytes()})
    compiled = inspect(artifact, MIXIN, "-v")
    require(compiled.count("require=1") == 1 and compiled.count("allow=1") == 1
            and "cancellable=true" in compiled and 'value="HEAD"' in compiled and ADD in compiled
            and "CallbackInfo.cancel:" in compiled, "The compiled sole HEAD cancellation changed")
    run = scratch / "run.args"
    fixture_cp = os.pathsep.join((artifact.as_posix(), classes.as_posix(), cp))
    run.write_text(f'-Xmx192m\n--class-path "{fixture_cp}"\n{FIXTURE}\n', encoding="utf-8")
    result = invoke("java", "@" + str(run), cwd=scratch).strip()
    require(result.splitlines() and result.splitlines()[-1] == RESULT, f"Detached native ticket outcome differs: {result}")
    return artifact.read_bytes()


def main():
    verify_selection()
    for path, expected in {PROVIDER: PROVIDER_SHA, **PLATFORM}.items():
        check(path, expected)
    inspect_native()
    require(OUT.resolve() == OUT, "Expected an ordinary, isolated output path")
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="pylons-ticket-hold-", dir=OUT) as folder:
        artifact = build(Path(folder))
    pin = sha256(artifact).hexdigest()
    receipt = {
        "requirements": ["CHUNK-03", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "archive": ARTIFACT, "archive_sha256": pin, "dedicated_server_only": True,
        "paired_release_sha256": {version: dict(zip(("client", "server", "lock"), pins, strict=True))
                                   for version, pins in PAIRS.items()},
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, COORDINATOR: COORDINATOR_SHA,
                                   **{path.name: sha for path, sha in PLATFORM.items()}, SPONGE.name: digest(SPONGE)},
        "unmodified_original_config": {"path": CONFIG, "sha256": CONFIG_SHA, "native_value": True},
        "controller": "pylons:block",
        "native_hook": f"{MANAGER}.{ADD} HEAD",
        "native_lifecycle": {"add_callers": ["InfusionPylonTile.tick", "ChunkManager.onLoginEvent"],
                             "release": "ChunkManager.unloadChunk is outside the injection",
                             "startup": "Original ChunkManager validation retires its own block owners before attachment"},
        "native_footprint": {"dependency_radius": 2, "additional_halo_full_cells": 24, "force_ticks": False},
        "editable_source_sha256_lf": {name: sha256(normalized(name)).hexdigest() for name in TEXT},
        "detached": RESULT,
        "detached_cases": ["invoked compiled cancellable callback independently of Mixin bootstrap",
                           "seeded active and replay map entries unchanged; native restart/stop clears both",
                           "native startup removes two saved Pylons block owners without a ServerLevel or exception",
                           "second native save and restore does not reinstate retired tickets",
                           "foreign block and entity, same-controller entity, vanilla and another dimension retained"],
        "minecraft_runtime": "NOT RUN",
    }
    publish(OUT / ARTIFACT, artifact)
    path = OUT / "verification.json"
    publish(path, (json.dumps(receipt, indent=2) + "\n").encode())
    print(RESULT)
    print(OUT / ARTIFACT, pin)
    print(path, digest(path))


if __name__ == "__main__":
    main()
