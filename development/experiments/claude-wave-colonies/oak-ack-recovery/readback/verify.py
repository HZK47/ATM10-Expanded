"""Verify the successor Oak acknowledgment readback (saved closure and saved open state) on a detached Java 21 JVM.

    py -3.13 -B development/experiments/claude-wave-colonies/oak-ack-recovery/readback/verify.py

Reuses the draft verifier's pinned MineColonies, NeoForge and Minecraft inputs, repeats its native-layout javap check,
and runs the draft's closed-state cases unchanged plus the new open-state cases.
No Minecraft server or client starts.
"""
import os
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
DRAFT = runpy.run_path(str(ROOT / "development/experiments/colony-oak-native-ack/readback/verify.py"))
OUT = ROOT / "testing/claude-wave-colonies"
SOURCES = ("OakNativeAckSaved.java", "OakNativeAckSavedFixture.java")
STATE_ORDER = ("CREATED", "REPORTED", "ASSIGNING", "ASSIGNED", "IN_PROGRESS")


def native_classpath():
    """The draft's pin and layout checks, plus the request state index this successor relies on."""
    from hashlib import file_digest
    for jar, pin in DRAFT["PINS"].items():
        with jar.open("rb") as contents:
            if file_digest(contents, "sha256").hexdigest() != pin:
                raise ValueError(f"Pinned native input differs: {jar.name}")
    run = DRAFT["run"]
    declarations = run("javap", "-p", "-c", "-classpath", DRAFT["MC"],
        "com.minecolonies.core.colony.requestsystem.management.manager.StandardRequestManager",
        "com.minecolonies.core.colony.requestsystem.resolvers.factory.StandardPlayerRequestResolverFactory",
        "com.minecolonies.core.colony.managers.RegisteredStructureManager",
        "com.minecolonies.core.colony.buildings.AbstractSchematicProvider",
        "com.minecolonies.api.colony.buildings.ModBuildings")
    fields = ("String RequestIdentitiesStoreId", "String RequestResolverAssignmentsStoreId",
              "String RequestResolverIdentitiesStoreId", "String PlayerRequestResolverId",
              "String Requests", "String building", "String location")
    if any(field not in declarations for field in fields) or "bipush        24" not in declarations:
        raise ValueError("Pinned native building and request store layout differs")
    states = run("javap", "-p", "-c", "-classpath", DRAFT["MC"],
                 "com.minecolonies.api.colony.requestsystem.request.RequestState")
    serialize = states.split("public net.minecraft.nbt.IntTag serialize();", 1)[1].split("\n\n", 1)[0]
    if "Field indexList" not in serialize or "List.indexOf" not in serialize \
            or "Method values:()" not in states.split("static {};", 1)[1]:
        raise ValueError("Native request state serialization differs")
    initializer = states.split("static {};", 1)[1]
    positions = [initializer.index(f"// String {name}\n") for name in STATE_ORDER]
    if positions != sorted(positions):
        raise ValueError("Native request state order differs")
    factories = run("javap", "-p", "-c", "-classpath", DRAFT["MC"],
                    "com.minecolonies.core.colony.requestsystem.requests.StandardRequestFactories")
    for key in ("String Token", "String State", "String Children", "String Deliveries", "String Parent", "String Result"):
        if key not in factories:
            raise ValueError(f"Native request NBT key differs: {key}")
    flag = "-DlegacyClassPath="
    args = DRAFT["NEO"].with_name("win_args.txt").read_text(encoding="utf-8").splitlines()
    paths = next(line.removeprefix(flag) for line in args if line.startswith(flag)).split(os.pathsep)
    libraries = [(DRAFT["PROFILE"] / name).resolve(strict=True) for name in paths]
    if any(not path.is_relative_to(DRAFT["LIBRARIES"]) or path.suffix != ".jar" for path in libraries):
        raise ValueError("Detached native library scope differs")
    return os.pathsep.join(path.as_posix() for path in dict.fromkeys(
        (DRAFT["PATCHED"], DRAFT["SRG"], DRAFT["NEO"], *libraries)))


def main():
    run = DRAFT["run"]
    cp = native_classpath()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT, prefix="oak-readback-") as tmp:
        work = Path(tmp)
        compile_args = work / "compile.args"
        compile_args.write_text("\n".join(("--release", "21", "-proc:none", "-encoding", "UTF-8",
            f'-cp "{cp}"', f'-d "{work.as_posix()}"', *(f'"{(HERE / name).as_posix()}"' for name in SOURCES))) + "\n",
            encoding="utf-8")
        run("javac", "@" + str(compile_args), work=work)
        fixture_args = work / "fixture.args"
        fixture_args.write_text(f'-Xmx192m\n-cp "{work.as_posix()}{os.pathsep}{cp}"\n{DRAFT["FIXTURE"]}\n',
                                encoding="utf-8")
        print(run("java", "@" + str(fixture_args), work=work).strip())


if __name__ == "__main__":
    main()
