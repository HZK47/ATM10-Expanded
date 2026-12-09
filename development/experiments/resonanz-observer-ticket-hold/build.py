"""Build and verify the dedicated Resonanz Observer ticket hold."""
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

MOD = "atmxresonanzhold"
OUT = ROOT / "testing/resonanz-observer-ticket-hold-build"
ARTIFACT = "atmx-resonanz-observer-ticket-hold-0.1.0.jar"
LOGIC = "blusunrize.immersiveengineering.common.blocks.multiblocks.logic.ChunkLoaderLogic"
CONTEXT = "Lblusunrize/immersiveengineering/api/multiblocks/blocks/env/IMultiblockContext;"
MIXIN = "dev.atmx.resonanzhold.mixin.ResonanzObserverMixin"
DATA = f"{MOD}.mixins.json"
META = "META-INF/neoforge.mods.toml"
PROVIDER = ROOT / "downloads/ServerFiles-8.6/mods/ImmersiveEngineering-1.21.1-12.4.2-194.jar"
PROVIDER_SHA = "45942985a4a4aebf265b8e22a0c54a96208637471f36f2532ff5d4911322debc"
COORDINATOR = ROOT / "testing/chunk-activity-native-integration/atm10-native-lease-experiment-0.11.2.jar"
COORDINATOR_SHA = "3a21e8f44b3725ef771d7d515910a80cdf39a1f51db466c1690eb4416bbad80b"
PROFILE = ROOT / "testing/release-server-0.1.0-dev.integrated.21"
LIBRARIES = PROFILE / "libraries"
NEO = LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar"
PATCHED = NEO.with_name("neoforge-21.1.266-server.jar")
SRG = LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar"
EXTRA = SRG.with_name("server-1.21.1-20240808.144430-extra.jar")
PLATFORM = {
    NEO: "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    PATCHED: "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    SRG: "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
    EXTRA: "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd",
}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
PAIRS = {
    "0.1.0-dev.integrated.201": (
        "6bfff3e88f51850c7c8c3eb64e6f5e4ab96a857c1f0449d59b4f1df6c1c5d857",
        "cee036d79b47fe049314c8e52e529aeb062ec1499fab8b53047c6cbf0cdaad95",
        "a1857bf4c08e70edfcaaafcd1460bf45744ac49f66d34ebd6496ec577313c3d3",
    ),
    "0.1.0-dev.integrated.201-mobility.1": (
        "78b8694f28a3547d1f2d10fa30d4812574ae9535236065af4eece5c2e1a832d9",
        "de4acbcf4b5f7a949e376c0fd023bb70e1eaa487175f212294b0e87b17b568d3",
        "3d4869863a8af8b1b7d094f39a73a25850328c5d541494b103633241ee351cda",
    ),
    "0.1.0-dev.integrated.201-skyfall.1": (
        "4cd0c3f6518283d21cebbea4e6530202660efb5d8f0d38731938bbe88c18531f",
        "7dfffa9cd52e71d7d3b86572ed1178a354fa4c3736326c8281666a5dcbf9b5d7",
        "76551fa2fedd343f6e083854c62b3248b45817e1e3d4689c57e37f0746babd34",
    ),
    "0.1.0-dev.integrated.201-stellar.1": (
        "5686c3be13f6726aba384013637d8b26eb6326bef5eca2398ba80fdbeaa35f2d",
        "eeff4a7ea2aa5da8f29b8efe3580bc24aa283fc3c5dad45007e39b829977af34",
        "5756b8e220915712f2f9b2e77a7882d550050a87dacbee724b2449a876a1fdb9",
    ),
}
JAVA = ("ResonanzObserverHold.java", "ResonanzObserverMixin.java", "ResonanzObserverTicketFixture.java")
TEXT = (*JAVA, DATA, "neoforge.mods.toml", "README.md", "build.py")
RESULT = "PASS native Observer pre-reinstatement, repeated saves, and block owner isolation"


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
    for version, (client_sha, server_sha, lock_sha) in PAIRS.items():
        directory = ROOT / "testing/packaged-candidates" / version
        client = directory / "ATM10-Expanded-Client.zip"
        server = directory / "ATM10-Expanded-Server.zip"
        check(client, client_sha)
        check(server, server_sha)
        with ZipFile(client) as client_zip, ZipFile(server) as server_zip:
            raw = server_zip.read("release-lock.json")
            require(raw == client_zip.read("overrides/atm10-expanded/release-lock.json")
                    and sha256(raw).hexdigest() == lock_sha, f"Paired release lock differs: {version}")
            lock = json.loads(raw)
            jars = locked_jars(lock)
            require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266")
                    and jars.get(PROVIDER.name) == PROVIDER_SHA and jars.get(COORDINATOR.name) == COORDINATOR_SHA,
                    f"Provider or budget coordinator differs: {version}")
            require(COORDINATOR_SHA == sha256(server_zip.read("overlay/mods/" + COORDINATOR.name)).hexdigest(),
                    f"Packaged coordinator differs: {version}")
            require(not any(row["mod_id"] == MOD for row in (*lock["additions"], *lock.get("replacements", ()))),
                    "The hold is already in this source baseline")


def invoke(tool, *arguments, cwd=ROOT):
    return subprocess.check_output([str(JDK / f"{tool}.exe"), *map(str, arguments)], cwd=cwd,
                                   encoding="utf-8", errors="replace", timeout=60)


def inspect(jar, class_name, option="-c"):
    return invoke("javap", "-p", "-s", option, "-classpath", jar, class_name)


def method(bytecode, prefix):
    pieces = re.split(r"(?=^  [^ \r\n])", bytecode, flags=re.M)
    selected = [piece for piece in pieces if piece.startswith("  " + prefix)]
    require(len(selected) == 1, f"Expected one native method: {prefix}")
    return selected[0]


def inspect_hooks():
    with ZipFile(PROVIDER) as jar:
        mod = tomllib.loads(jar.read(META).decode())["mods"][0]
        require((mod["modId"], mod["version"]) == ("immersiveengineering", "12.4.2-194"),
                "Immersive Engineering metadata differs")
    bytecode = inspect(PROVIDER, LOGIC)
    tick = method(bytecode, "public void tickServer(")
    instructions = {int(offset): opcode for offset, opcode in re.findall(r"^\s+(\d+): (.+)$", tick, re.M)}
    require(f"descriptor: ({CONTEXT})V" in tick and tick.count("RSState.isEnabled:") == 1
            and "RSState.isEnabled:" in instructions.get(49, "") and instructions.get(52) == "ifeq          168"
            and "ItemStack.shrink:" in instructions.get(115, "")
            and instructions.get(123) == "iconst_0" and "extractEnergy:(IZ)I" in instructions.get(124, "")
            and instructions.get(152) == "iconst_1" and "Method forceChunks:" in instructions.get(153, ""),
            "The denied native branch no longer bypasses paper, FE and add-ticket calls")
    require("refreshTimer:I" in instructions.get(169, "") and instructions.get(172) == "ifle          186"
            and instructions.get(176) == "iconst_0" and "refreshTimer:I" in instructions.get(177, "")
            and instructions.get(182) == "iconst_0" and "Method forceChunks:" in instructions.get(183, "")
            and "requestMasterBESync:" in instructions.get(218, ""),
            "Native disabled transition no longer clears, releases and synchronizes")
    removed = method(bytecode, "public void onRemoved(")
    require("iconst_0" in removed and "Method forceChunks:" in removed, "Native removal no longer releases tickets")
    constructor = method(bytecode, "static {};")
    require(constructor.count('TicketController."<init>"') == 1
            and "String immersiveengineering" in constructor and "String resonanz_observer" in constructor
            and "LoadingValidationCallback" in constructor and "Field TICKET_CONTROLLER" in constructor,
            "Observer startup construction differs")
    validation = method(bytecode, "private static void lambda$static$0(")
    require("TicketHelper.getBlockTickets:" in validation and "ServerLevel.getBlockEntity:" in validation
            and "refreshTimer:I" in validation and "TicketHelper.removeAllTickets:" in validation,
            "Original native Observer startup validation differs")
    native_force = method(bytecode, "private static void lambda$forceChunks$1(")
    require("iload_2" in native_force and "iconst_1" in native_force
            and "TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;IIZZ)Z"
                in native_force, "Observer no longer operates its own block-owned ticking tickets")
    manager = inspect(NEO, "net.neoforged.neoforge.common.world.chunk.ForcedChunkManager")
    restore = method(manager, "public static void reinstatePersistentChunks(")
    require(restore.index("gatherTicketsById") < restore.index("List.forEach") < restore.index("Method reinstatePersistentChunks:")
            and "LoadingValidationCallback.validateTickets:" in manager,
            "Native controller validation no longer precedes saved ticket attachment")
    force = method(manager, "private static <T extends java.lang.Comparable<? super T>> void forceChunk(")
    require(len(re.findall(r"iconst_2\s+\d+: aload_3\s+\d+: iload\s+5\s+\d+: invokevirtual\s+#\d+\s+// Method "
                           r"net/minecraft/server/level/ServerChunkCache\.(?:add|remove)RegionTicket", force)) == 2,
            "The native ticking ticket dependency radius changed")
    helper = inspect(NEO, "net.neoforged.neoforge.common.world.chunk.TicketHelper")
    scope = method(helper, "private <T extends java.lang.Comparable<? super T>> void removeAllTickets(")
    require("Field controllerId" in scope and "Map.remove:" in scope and "ForcedChunksSavedData.setDirty:" in scope,
            "Native removal no longer isolates a controller's persisted block records")
    coordinator = inspect(COORDINATOR, "atm10expanded.activity.NativeLeaseExperiment")
    limits = method(coordinator, "static {};")
    require(re.search(r"bipush\s+25\s+\d+: bipush\s+9\s+\d+: iconst_4\s+\d+: iconst_0\s+\d+: iconst_3\s+"
                      r"\d+: bipush\s+10\s+\d+: invokespecial.*AdmissionPlanner\$Limits", limits),
            "The selected default paid chunk budget changed")


def classpath():
    flag = "-DlegacyClassPath="
    lines = NEO.with_name("win_args.txt").read_text(encoding="utf-8").splitlines()
    files = next(line.removeprefix(flag) for line in lines if line.startswith(flag)).split(os.pathsep)
    libs = [(PROFILE / name).resolve(strict=True) for name in files]
    require(all(path.is_relative_to(LIBRARIES) and path.suffix == ".jar" for path in libs),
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

    entries = {META: normalized("neoforge.mods.toml"), DATA: normalized(DATA)}
    names = ("dev/atmx/resonanzhold/ResonanzObserverHold.class", MIXIN.replace(".", "/") + ".class")
    require(json.loads(entries[DATA])["server"] == ["ResonanzObserverMixin"]
            and json.loads(entries[DATA])["package"] == "dev.atmx.resonanzhold.mixin",
            "A non-Mixin class entered the reserved namespace")
    artifact = scratch / ARTIFACT
    write_zip(artifact, entries | {name: (classes / name).read_bytes() for name in names})
    compiled = inspect(artifact, MIXIN, "-v")
    require(compiled.count("require=1") == 2 and compiled.count("allow=1") == 2 and "index=1" in compiled
            and "<clinit>()V" in compiled and f"tickServer({CONTEXT})V" in compiled
            and f"RSState;isEnabled({CONTEXT})Z" in compiled and "IMultiblockContext.markMasterDirty:" in compiled
            and "ResonanzObserverHold.holdSavedTickets:" in compiled and "iconst_0" in compiled,
            "Compiled exact restart and live denial selectors differ")
    run = scratch / "run.args"
    fixture_cp = os.pathsep.join((artifact.as_posix(), classes.as_posix(), cp))
    run.write_text(f'-Xmx192m\n--class-path "{fixture_cp}"\ndev.atmx.resonanzhold.ResonanzObserverTicketFixture\n',
                   encoding="utf-8")
    result = invoke("java", "@" + str(run), cwd=scratch).strip()
    require(result.splitlines() and result.splitlines()[-1] == RESULT, f"Detached native ticket outcome differs: {result}")
    return artifact.read_bytes()


def main():
    verify_selection()
    for path, expected in {PROVIDER: PROVIDER_SHA, COORDINATOR: COORDINATOR_SHA, **PLATFORM}.items():
        check(path, expected)
    inspect_hooks()
    require(OUT.resolve() == OUT, "Expected an ordinary, isolated test output path")
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="resonanz-ticket-hold-", dir=OUT) as folder:
        artifact = build(Path(folder))
    pin = sha256(artifact).hexdigest()
    receipt = {
        "requirements": ["CHUNK-05", "CHUNK-06"],
        "archive": ARTIFACT, "archive_sha256": pin, "dedicated_server_only": True,
        "paired_release_sha256": {version: dict(zip(("client", "server", "lock"), pins, strict=True))
                                   for version, pins in PAIRS.items()},
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, COORDINATOR.name: COORDINATOR_SHA,
                                   **{path.name: sha for path, sha in PLATFORM.items()}},
        "controller": "immersiveengineering:resonanz_observer",
        "native_hooks": [f"ChunkLoaderLogic.tickServer({CONTEXT})V RSState.isEnabled redirect",
                         "ChunkLoaderLogic.<clinit>()V TicketController callback argument"],
        "native_budget": {"global_requested": 25, "entity": 9, "halo": 0, "single_native_halo": 24},
        "editable_source_sha256_lf": {name: sha256(normalized(name)).hexdigest() for name in TEXT},
        "detached": RESULT,
        "detached_cases": ["native validation before attachment with no ServerLevel",
                           "positive saved block tickets cleared across a second saved round trip",
                           "multiple owners and old radius cells under only the Observer controller",
                           "foreign controller, entity owners, vanilla administrator ticket and another dimension retained"],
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
