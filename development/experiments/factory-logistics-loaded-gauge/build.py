"""Compile the native loaded-only Factory Gauge probe and audit four selected profiles."""

from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
TESTING = ROOT / "testing"
BUILD = TESTING / "factory-logistics-loaded-gauge-build"
VERSION = "0.1.0-dev.integrated.195"
MOD = "atmxloadedgauge"
OUTPUT = "atmx-loaded-factory-gauge-0.1.0.jar"
MIXIN = MOD + ".mixins.json"
CREATE = "create-1.21.1-6.0.10.jar"
PONDER = "ponder-neoforge-1.0.82+mc1.21.1.jar"
LOGISTICS = "create_factory_logistics-1.21.1-1.6.1-all.jar"
ABSTRACTIONS = "create_factory_abstractions-1.21.1-1.6.1.jar"
LOCKED = {
    CREATE: "ef87fe5709f1ba1f5b8bb20a2925b5afb4669e178fd6d8bf10c167759eefe37a",
    PONDER: "0cf4611ad853042b689ac386184c5bbe02950efcffddb49e5f604e82baddb0dc",
    LOGISTICS: "afde59685f33bbd9e75335bb4bd404fba501ef248fdea5740fd6f024e64b571f",
    ABSTRACTIONS: "d17fc3aa837872aca6390275627fd3d22bb2e076490acb317ede795f57b20295",
}


def digest(data):
    return sha256(data).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        from hashlib import file_digest
        return file_digest(stream, "sha256").hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def jars(work):
    sys.path.insert(0, str(ROOT / "development/experiments/provider-reference-remaining"))
    from record_candidate import payload

    native = {}
    profiles = {}
    for mode, suffix in (("", ""), ("-stellar-1", "-stellar.1"),
                         ("-mobility-1", "-mobility.1"), ("-skyfall-1", "-skyfall.1")):
        receipt = ROOT / f"reference/audits/integrated-development-candidate-195{mode}.json"
        expected = json.loads(receipt.read_bytes())
        pair = TESTING / "packaged-candidates" / (VERSION + suffix)
        client, server = (pair / f"ATM10-Expanded-{side}.zip" for side in ("Client", "Server"))
        for path in (client, server):
            require(file_hash(path) == expected["archive_sha256"][path.name], f"Changed exact profile: {path}")
        with ZipFile(client) as front, ZipFile(server) as back:
            raw = back.read("release-lock.json")
            require(digest(raw) == expected["shared_lock_sha256"]
                    and raw == front.read("overrides/atm10-expanded/release-lock.json"), "Changed pair lock")
            lock = json.loads(raw)
            baseline = {Path(row["path"]).name: row for row in lock["baseline_server_jars"]}
            logistics, = [row for row in lock["additions"] if row["filename"] == LOGISTICS]
            require(baseline[CREATE]["sha256"] == LOCKED[CREATE]
                    and logistics["sha256"] == LOCKED[LOGISTICS]
                    and logistics["server"] and logistics["client"], "Changed selected gauge providers")
            if not native:
                native[LOGISTICS] = payload(logistics, front, back)[0]
                with ZipFile(ROOT / "downloads/ServerFiles-8.6.zip") as original:
                    native[CREATE] = original.read(baseline[CREATE]["path"])
            profiles[VERSION + suffix] = {"archive_sha256": expected["archive_sha256"],
                                           "shared_lock_sha256": expected["shared_lock_sha256"]}
    parent = work / LOGISTICS
    parent.write_bytes(native[LOGISTICS])
    with ZipFile(parent) as jar:
        native[ABSTRACTIONS] = jar.read("META-INF/jarjar/" + ABSTRACTIONS)
    create = work / CREATE
    create.write_bytes(native[CREATE])
    with ZipFile(create) as jar:
        native[PONDER] = jar.read("META-INF/jarjar/" + PONDER)
    paths = {}
    for name, data in native.items():
        require(digest(data) == LOCKED[name], f"Changed native JAR bytes: {name}")
        paths[name] = work / name
        paths[name].write_bytes(data)
    meta = "META-INF/neoforge.mods.toml"
    with ZipFile(paths[ABSTRACTIONS]) as jar:
        embedded = tomllib.loads(jar.read(meta).decode("utf-8"))
        require(any(row["modId"] == "create_factory_abstractions" for row in embedded["mods"]),
                "Unexpected embedded provider ID")
    return paths, profiles


def disassemble(javap, cp, class_name, *flags):
    return subprocess.check_output(
        [str(javap), "-classpath", cp, "-p", "-c", "-l", *flags, class_name],
        encoding="utf-8", timeout=30,
    )


def method(code, signature):
    require(signature in code, f"Missing exact native method {signature}")
    tail = code.split(signature, 1)[1]
    boundary = next((i for i, line in enumerate(tail.splitlines()) if line.startswith("  public ")
                     or line.startswith("  private ") or line.startswith("  protected ")), None)
    return "\n".join(tail.splitlines()[:boundary])


def ordered(body, *tokens):
    cursor = 0
    for token in tokens:
        at = body.find(token, cursor)
        require(at >= 0, f"Missing or out-of-order native operation {token}")
        cursor = at + len(token)


def verify_hooks(javap, native_cp, classes):
    level = disassemble(javap, native_cp, "net.minecraft.world.level.Level")
    ordered(method(level, "getBlockState(net.minecraft.core.BlockPos);"), "isOutsideBuildHeight", "getChunk:(II)")
    ordered(method(level, "getBlockEntity(net.minecraft.core.BlockPos);"), "isOutsideBuildHeight", "getChunkAt:")
    reader = disassemble(javap, native_cp, "net.minecraft.world.level.LevelReader")
    ordered(method(reader, "getChunk(int, int, net.minecraft.world.level.chunk.status.ChunkStatus);"),
            "iconst_1", "getChunk:(IILnet/minecraft/world/level/chunk/status/ChunkStatus;Z)")
    cache = disassemble(javap, native_cp, "net.minecraft.server.level.ServerChunkCache")
    resident = method(cache, "getChunkNow(int, int);")
    ordered(resident, "getVisibleChunkIfPresent:", "ChunkStatus.FULL:", "ChunkHolder.getChunkIfPresent:")
    require("addTicket" not in resident and "getChunkFuture" not in resident, "The residency probe may load terrain")

    code = disassemble(javap, str(classes), "dev.atmx.loadedgauge.GaugeSupportResidency")
    ordered(code, "instanceof", "isOutsideBuildHeight:", "SectionPos.blockToSectionCoord:",
            "SectionPos.blockToSectionCoord:", "ServerChunkCache.getChunkNow:")
    require("Level.getChunk:" not in code and "ServerChunkCache.getChunk:" not in code, "Guard calls a loading method")

    targets = (
        ("ItemGaugeSupportMixin", "com.simibubi.create.content.logistics.factoryBoard.FactoryPanelBlockEntity",
         "getBlockState", "Lnet/minecraft/world/level/block/state/BlockState;"),
        ("GenericGaugeSupportMixin", "ru.zznty.create_factory_abstractions.logistics.panel.AbstractFactoryPanelBlockEntity",
         "getBlockEntity", "Lnet/minecraft/world/level/block/entity/BlockEntity;"),
    )
    for mixin, owner, call, result in targets:
        token = f"Level.{call}:(Lnet/minecraft/core/BlockPos;){result}"
        body = method(disassemble(javap, native_cp, owner), "lazyTick();")
        require(body.count(token) == 1, f"Native supported lazy-tick lookup differs: {owner}")
        ordered(body, "activePanels:", "setBlockAndUpdate:", "BlockPos.relative:", token, "Field restocker:Z", "sendData:")
        guard = disassemble(javap, str(classes), "dev.atmx.loadedgauge.mixin." + mixin, "-v")
        ordered(guard, "GaugeSupportResidency.canRead:", "CallbackInfo.cancel:")
        patch_target = f"Lnet/minecraft/world/level/Level;{call}(Lnet/minecraft/core/BlockPos;){result}"
        require(patch_target in guard and 'method=["lazyTick()V"]' in guard
                and "cancellable=true" in guard and "require=1" in guard,
                f"Compiled patch does not target the pinned support lookup: {mixin}")
        if mixin == "GenericGaugeSupportMixin":
            require("1   pos   Lnet/minecraft/core/BlockPos;" in body and "index=1" in guard,
                    "The generic gauge support operand no longer occupies local slot one")


def save_once(path, data):
    if path.exists():
        require(not path.is_symlink() and path.read_bytes() == data, f"Different existing artifact: {path}")
    else:
        with path.open("xb") as output:
            output.write(data)


def main():
    require(BUILD.resolve() == BUILD, "Expected a project-owned build directory")
    BUILD.mkdir(exist_ok=True)
    driver = run_path(str(ROOT / "development/experiments/paid-water-separator/build.py"))
    with TemporaryDirectory(dir=BUILD, prefix="gauge-") as directory:
        work = Path(directory)
        native, profiles = jars(work)
        cp = os.pathsep.join((driver["classpath"](work), *(path.as_posix() for path in native.values())))
        classes = work / "classes"
        classes.mkdir()
        args = work / "javac.args"
        sources = sorted(SOURCE.glob("*.java"))
        options = ["--release", "21", "-proc:none", "-encoding", "UTF-8", "-classpath", f'"{cp}"',
                   "-d", f'"{classes.as_posix()}"', *(f'"{path.as_posix()}"' for path in sources)]
        args.write_text("\n".join(options) + "\n", encoding="utf-8")
        javac = driver["JAVAC"]
        subprocess.run([str(javac), f"@{args}"], check=True, cwd=work, timeout=45)
        verify_hooks(javac.with_name("javap.exe"), cp, classes)
        members = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
        members["META-INF/neoforge.mods.toml"] = (SOURCE / "neoforge.mods.toml").read_bytes()
        members[MIXIN] = (SOURCE / MIXIN).read_bytes()
        artifact = work / OUTPUT
        with ZipFile(artifact, "w", compression=ZIP_DEFLATED, compresslevel=9) as jar:
            for name, data in sorted(members.items()):
                jar.writestr(ZipInfo(name, (2026, 1, 1, 0, 0, 0)), data, compress_type=ZIP_DEFLATED, compresslevel=9)
        with ZipFile(artifact) as jar:
            require(jar.testzip() is None and {name: jar.read(name) for name in jar.namelist()} == members,
                    "The built gauge archive differs from the checked contents")
        inputs = [*sources, SOURCE / "build.py", SOURCE / MIXIN, SOURCE / "neoforge.mods.toml"]
        receipt = {
            "requirements": ["IND-01", "PERF-04"],
            "artifact": OUTPUT,
            "artifact_sha256": file_hash(artifact),
            "source_sha256": {path.name: file_hash(path) for path in inputs},
            "providers_sha256": LOCKED,
            "profiles": profiles,
            "static_result": "PASSED",
            "runtime_mixin_application": "UNVERIFIED",
            "minecraft_launched": False,
        }
        save_once(BUILD / OUTPUT, artifact.read_bytes())
        save_once(BUILD / "verification.json", (json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    print(f"PASS both exact gauge chunk-edge probes and deterministic JAR {receipt['artifact_sha256']}")


if __name__ == "__main__":
    main()
