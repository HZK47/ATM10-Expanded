"""Verify the Functional Storage puller/pusher early exit against the exact native bytecode, with no Minecraft launch."""
import io
import json
import os
from pathlib import Path
import re
import sys
from runpy import run_path
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
HNN = run_path(str(SOURCE.parent / "server-performance/hnn-idle-fabrication/build.py"))
ROOT, TOOLS, ASM, quote, write_args, require, digest = (
    HNN[key] for key in ("ROOT", "TOOLS", "ASM", "quoted", "write_args", "require", "digest"))
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import locked_jars  # noqa: E402

MODS = ROOT / "downloads/ServerFiles-8.6/mods"
PROVIDER = MODS / "functionalstorage-1.21.1-1.5.8.jar"
PROVIDER_SHA = "e3e7368c28a24e7de5b877988aa92cc94ca7417c8f60b7d28e7f584a94a51147"
TITANIUM = MODS / "titanium-1.21-4.0.52.jar"
TITANIUM_SHA = "404beac4211b11172cabb2bb0ff5cad28c10d1d6f4ebff79aeb2888a981c3a41"
ARTIFACT = "atmx-fs-move-early-exit-0.1.1.jar"
MOD = "atmxfsmoveexit"
TARGET = "com.buuz135.functionalstorage.item.component.MoveItemsBehavior"
MIXIN = "dev.atmx.fsmoveexit.mixin.MoveItemsEarlyExitMixin"
CONFIG = MOD + ".mixins.json"
META = "META-INF/neoforge.mods.toml"
OUT = ROOT / "testing/functional-storage-move-early-exit-build"
RANDOM_CASES = "20000"


def javap(*arguments):
    return TOOLS["invoke"]("javap", "-p", "-c", *arguments)


def method_body(listing, header):
    start = listing.index(header)
    return listing[start:].split("\n\n", 1)[0]


def ordered(body, *tokens):
    cursor = 0
    for token in tokens:
        at = body.find(token, cursor)
        require(at >= 0, "Missing or out-of-order native operation " + token)
        cursor = at + len(token)


def shape(body):
    """Counts of the operations that define the transfer loop, plus the number of return instructions."""
    names = ("getCapability:", "getSlots:", "extractItem:", "getStackInSlot:", "getSlotLimit:", "insertItem:")
    result = {name.rstrip(":"): body.count(name) for name in names}
    result["return"] = len(re.findall(r"(?m)^\s+\d+: return$", body))
    return result


def verify_packages():
    """The pinned provider must be the same bytes in every Integrated.199 profile and no project hook touches it."""
    reports = {}
    for folder in sorted((ROOT / "testing/packaged-candidates").glob("0.1.0-dev.integrated.199*")):
        server = folder / "ATM10-Expanded-Server.zip"
        with ZipFile(server) as archive:
            lock = json.loads(archive.read("release-lock.json"))
            chosen = locked_jars(lock)
            require(chosen.get(PROVIDER.name) == PROVIDER_SHA and chosen.get(TITANIUM.name) == TITANIUM_SHA,
                    "Selected Functional Storage or Titanium bytes differ: " + folder.name)
            require(not any(row["mod_id"] == MOD for row in (*lock["additions"], *lock["replacements"])),
                    "The companion is already selected: " + folder.name)
            hooks = 0
            for name in archive.namelist():
                if name.startswith("overlay/mods/atmx") and name.endswith(".jar"):
                    with ZipFile(io.BytesIO(archive.read(name))) as companion:
                        for member in companion.namelist():
                            if member.endswith(".class") and b"functionalstorage" in companion.read(member):
                                raise ValueError("Another project hook references Functional Storage: " + name)
                    hooks += 1
        reports[folder.name] = {"server_zip_sha256": TOOLS["file_hash"](server), "project_companions_scanned": hooks}
        print("PASS exact provider selection and no overlapping project hook " + folder.name)
    require(reports, "No Integrated.199 package found")
    return reports


def verify_native():
    TOOLS["check"](PROVIDER, PROVIDER_SHA)
    TOOLS["check"](TITANIUM, TITANIUM_SHA)
    with ZipFile(PROVIDER) as jar:
        info = tomllib.loads(jar.read(META).decode("utf-8"))["mods"][0]
        manifest = jar.read("META-INF/MANIFEST.MF").decode("utf-8").splitlines()
        require(info["modId"] == "functionalstorage" and info["version"] == "${file.jarVersion}"
                and "Implementation-Version: 1.21.1-1.5.8" in manifest, "Unexpected provider identity")
        native_class = jar.read(TARGET.replace(".", "/") + ".class")
    listing = javap("-classpath", str(PROVIDER), TARGET)
    stock = method_body(listing, "public void work(")
    # Native order: neighbor lookup, source slot loop with simulated extraction, target slot scan with the
    # room test, simulated then real insertion. No other world access happens inside the loops.
    ordered(stock, "getCapability:", "getSlots:", "extractItem:", "getSlots:", "getStackInSlot:", "getSlotLimit:",
            "insertItem:", "extractItem:", "insertItem:")
    require("getBlockEntity" not in stock and "getBlockState" not in stock, "Native method reads more world state")
    native_shape = shape(stock)
    require(native_shape == {"getCapability": 1, "getSlots": 2, "extractItem": 2, "getStackInSlot": 1,
                             "getSlotLimit": 1, "insertItem": 2, "return": 2}, "Native method shape changed")
    schedule = javap("-constants", "-classpath", str(PROVIDER), "com.buuz135.functionalstorage.block.config.FunctionalStorageConfig")
    require(re.search(r"iconst_4\s+\d+: putstatic\s+#\d+\s+// Field UPGRADE_TICK:I", method_body(schedule, "static {};")),
            "The native default work period is no longer four ticks")
    return {"class_sha256": digest(native_class), "native_work_shape": native_shape}


def compile_companion(work):
    libraries = [TOOLS["LIBRARIES"] / relative for relative in ASM]
    for native, pin in zip(libraries, ASM.values(), strict=True):
        TOOLS["check"](native, pin)
    cp = os.pathsep.join((PROVIDER.as_posix(), TITANIUM.as_posix(), *(path.as_posix() for path in libraries),
                          TOOLS["classpath"](work)))
    classes = work / "classes"
    classes.mkdir()
    arguments = work / "javac.args"
    write_args(arguments, ("--release", "21", "-proc:none", "-encoding", "UTF-8", "-classpath", quote(cp),
                           "-d", quote(classes), *(quote(path) for path in sorted(SOURCE.glob("*.java")))))
    TOOLS["invoke"]("javac", "@" + str(arguments), cwd=work)
    keeper = MIXIN.replace(".", "/") + ".class"
    files = {keeper: (classes / keeper).read_bytes(), CONFIG: (SOURCE / CONFIG).read_bytes(),
             META: (SOURCE / "neoforge.mods.toml").read_bytes()}
    metadata = tomllib.loads(files[META].decode("utf-8"))
    require(metadata["mods"][0]["modId"] == MOD
            and all(row["side"] == "SERVER" for row in metadata["dependencies"][MOD])
            and json.loads(files[CONFIG])["server"] == ["MoveItemsEarlyExitMixin"],
            "Incorrect dedicated namespace or selector")
    jar = work / ARTIFACT
    TOOLS["write_zip"](jar, files)
    verbose = javap("-v", "-classpath", str(jar), MIXIN)
    require("org.spongepowered.asm.mixin.Overwrite" in verbose and "org.spongepowered.asm.mixin.Shadow" in verbose
            and "com/buuz135/functionalstorage/item/component/MoveItemsBehavior" in verbose, "Exact compiled scope changed")
    patched = method_body(javap("-classpath", str(jar), MIXIN), "public void work(")
    patched_shape = shape(patched)
    # Same loops and handler calls as the native method; the only addition is one more return (the early exit).
    require(patched_shape == {"getCapability": 1, "getSlots": 2, "extractItem": 2, "getStackInSlot": 1,
                              "getSlotLimit": 1, "insertItem": 2, "return": 4}, "Override shape differs: " + str(patched_shape))
    return jar, classes, cp, files, patched_shape


def run_java(work, entry, arguments, label, cp):
    argument_file = work / (label + ".args")
    write_args(argument_file, ("-Xmx256m", "-Xverify:all", "-classpath", quote(cp), entry,
                               *(quote(value) for value in arguments)))
    return TOOLS["invoke"]("java", "@" + str(argument_file), cwd=work).splitlines()


def parse_operations(lines):
    scenarios, current = {}, None
    for line in lines:
        header = re.match(r"OPS (\S+) calls=(\d+)$", line)
        if header:
            current = scenarios.setdefault(header.group(1), {"calls": int(header.group(2))})
            continue
        row = re.match(r"OPS\s+(original|override) (.*) total=(\d+)$", line)
        if row:
            counts = dict(pair.split("=") for pair in row.group(2).split())
            current[row.group(1)] = {key: int(value) for key, value in counts.items()} | {"total": int(row.group(3))}
    return scenarios


def main():
    require(OUT.resolve() == OUT, "Expected the isolated project test folder")
    packages = verify_packages()
    native = verify_native()
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="fs-move-", dir=OUT) as scratch:
        work = Path(scratch)
        jar, classes, cp, files, patched_shape = compile_companion(work)
        shadow = work / "shadow"
        run_java(work, "DetachedMoveMethod", (PROVIDER, jar, shadow), "lift", os.pathsep.join((classes.as_posix(), cp)))
        lines = run_java(work, "NativeMoveFixture", (RANDOM_CASES,), "fixture",
                         os.pathsep.join((shadow.as_posix(), classes.as_posix(), TOOLS["classpath"](work))))
        code = jar.read_bytes()
    for line in lines:
        print(line)
    require(any(line.startswith("PASS ") for line in lines), "The detached comparison did not complete")
    random_line = next(line for line in lines if line.startswith("RANDOM cases="))
    receipt = {
        "requirement": "PERF-04", "artifact": ARTIFACT, "artifact_sha256": digest(code), "mod_id": MOD,
        "dedicated_only": True, "provider": PROVIDER.name, "provider_sha256": PROVIDER_SHA,
        "titanium_sha256": TITANIUM_SHA, "native": native, "override_shape": patched_shape,
        "default_work_period_ticks": 4, "default_period_source": "FunctionalStorageConfig.<clinit> UPGRADE_TICK=4",
        "exact_packages": packages, "detached_operations": parse_operations(lines),
        "detached_random": random_line, "minecraft_runtime": "not run", "timing": "not measured",
        "source_sha256": {p.name: digest(p.read_bytes()) for p in sorted(SOURCE.iterdir())
                          if p.is_file() and p.suffix in {".java", ".json", ".toml", ".py", ".md"}},
    }
    audit = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    TOOLS["publish"](OUT / ARTIFACT, code)
    TOOLS["publish"](OUT / "verification.json", audit)
    print(digest(code), OUT / ARTIFACT)
    print(digest(audit), OUT / "verification.json")


if __name__ == "__main__":
    main()
