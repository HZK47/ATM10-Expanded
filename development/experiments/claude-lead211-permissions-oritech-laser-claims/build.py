"""Build and statically verify the Oritech laser claim boundary (atmxoritechlaserclaims 0.1.0) without running Minecraft.

Steps:
1. Check the Integrated.211 server ZIP and its release lock pin the exact Oritech and FTB JARs used here,
   and that no packaged JAR already mixes into the Laser Arm block entity.
2. Check the native Oritech 1.2.13 Laser Arm seams and the FTB Chunks 2101.1.24 piston rule with javap.
3. Compile the guard against pinned platform JARs, package it deterministically and check the archive.
4. Compile and run the plain-JVM ClaimRule fixture.
5. Write a JSON receipt to testing/claude-lead211-permissions/.

Usage: py -3.13 -B development/experiments/claude-lead211-permissions-oritech-laser-claims/build.py
"""
from hashlib import file_digest, sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import write_zip  # noqa: E402  (project tools are imported by module name)

OUT = ROOT / "testing/claude-lead211-permissions/oritech-laser-claims"
ARTIFACT = "atmx-oritech-laser-claims-0.1.0.jar"
RECEIPT = "oritech-laser-claims-0.1.0.json"
MOD = "atmxoritechlaserclaims"
CONFIG = f"{MOD}.mixins.json"
META = "META-INF/neoforge.mods.toml"
NAMESPACE = "dev/atmx/oritechlaserclaims/"
MIXINS = ["LaserArmClaimMixin"]
CLASSES = {NAMESPACE + "ClaimBoundary.class", NAMESPACE + "ClaimRule.class",
           *(NAMESPACE + "mixin/" + name + ".class" for name in MIXINS)}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")

CANDIDATE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.211/ATM10-Expanded-Server.zip"
CANDIDATE_SHA = "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb"
LASER = "rearth.oritech.block.entity.interaction.LaserArmBlockEntity"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
ORITECH = "oritech-neoforge-1.21.1-1.2.13.jar"
CHUNKS = "ftb-chunks-neoforge-2101.1.24.jar"
PROVIDERS = {
    ORITECH: "32600bf5b08fcf6d4a49e557f90ee45b238098170777872c8919d9fdb0a1b828",
    CHUNKS: "4fd569936a0dc966e114d92d98277baec6c9b8337b215a30648b63f9cb860a1f",
    "ftb-teams-neoforge-2101.1.12.jar": "b3f33436070b7ae4a706280561f1d2f1d1eb1a089cb13ec9851e99646165aed2",
    "ftb-library-neoforge-2101.1.39.jar": "ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95",
    "architectury-13.0.12-neoforge.jar": "aa558d884c9d35399bf5471e042d6be30c32e4a1cf0a5d06a4480ad49dba3ac0",
    "geckolib-neoforge-1.21.1-4.9.3.jar": "20a1995e4074f387ff549e2c57ea79dd7d41ee83c6afb9dd6a6e840e592d1c47",
}
LIBRARIES = ROOT / "testing/release-server-0.1.0-dev.integrated.21/libraries"
NEO = LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar"
PLATFORM = {
    NEO: "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    NEO.with_name("neoforge-21.1.266-server.jar"): "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar":
        "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
    LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-extra.jar":
        "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd",
    LIBRARIES / "net/fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/sponge-mixin-0.16.4+mixin.0.8.7.jar":
        "921a2ca066d82d15d2939efd5eb22754e308db74b1e4277130a76625c3638dfd",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def tool(name, *arguments, cwd=ROOT):
    return subprocess.check_output([str(JDK / f"{name}.exe"), *map(str, arguments)], cwd=cwd,
                                   encoding="utf-8", errors="replace", timeout=180)


def section(text, header):
    start = text.index(header)
    end = text.find("\n\n", start)
    return text[start:end if end != -1 else len(text)]


def nested_jars(name, data, depth=0):
    """Yield (label, class bytes) for every class in a JAR and its jar-in-jar members."""
    with ZipFile(io.BytesIO(data)) as archive:
        for member in archive.namelist():
            if member.endswith(".jar") and depth < 2:
                yield from nested_jars(f"{name}!{member}", archive.read(member), depth + 1)
            elif member.endswith(".class") or member.endswith(".json"):
                yield f"{name}!{member}", member, archive.read(member)


def foreign_laser_mixins(jars):
    """Classes outside Oritech itself that name the Laser Arm block entity (mixin or accessor targets)."""
    needle = LASER.replace(".", "/").encode()
    hits = []
    for name, data in jars:
        for label, member, payload in nested_jars(name, data):
            if needle in payload and not member.startswith("rearth/oritech/"):
                hits.append(label)
    return hits


def verify_selection():
    require(digest(CANDIDATE) == CANDIDATE_SHA, "Integrated.211 server ZIP differs")
    with ZipFile(CANDIDATE) as archive:
        lock = json.loads(archive.read("release-lock.json"))
        overlay = {name: archive.read(name) for name in archive.namelist() if name.endswith(".jar")}
    baseline = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    for name, pin in PROVIDERS.items():
        require(baseline.get(name) == pin, f"Integrated.211 does not lock {name} at the pinned hash")
        require(digest(MODS / name) == pin, f"Local provider differs: {name}")
    require(not any(row["mod_id"] == MOD for row in lock["additions"]), f"{MOD} is already packaged")
    require(not any(name.endswith(ARTIFACT) for name in overlay), "Artifact already present in the candidate")
    upstream = ((path.name, path.read_bytes()) for path in sorted(MODS.glob("*.jar")))
    hits = foreign_laser_mixins([*upstream, *overlay.items()])
    require(not hits, f"Another JAR already targets the Laser Arm: {hits}")
    for path, pin in PLATFORM.items():
        require(digest(path) == pin, f"Platform JAR differs: {path.name}")
    print(f"PASS selection {lock['version']}: providers pinned, no other Laser Arm mixin in "
          f"{len(baseline)} baseline and {len(overlay)} overlay JARs")
    return lock["version"]


def verify_native(work):
    oritech = MODS / ORITECH
    chunks = MODS / CHUNKS

    def code(jar, name):
        return tool("javap", "-p", "-c", "-classpath", jar, name, cwd=work)

    laser = code(oritech, LASER)
    require("private net.minecraft.core.BlockPos currentTarget;" in laser, "Laser target field changed")
    fire = "Method fireAtBlocks:(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;" \
           "Lnet/minecraft/world/level/block/state/BlockState;Lrearth/oritech/block/entity/interaction/LaserArmBlockEntity;)V"
    tick = section(laser, "public void serverTick(")
    require(laser.count(fire) == 1 and fire in tick, "fireAtBlocks is no longer the single block dispatch")
    body = section(laser, "private void fireAtBlocks(")
    require("Field currentTarget:" in body and "LaserArmBlockBehavior.fireAtBlock:" in body,
            "fireAtBlocks no longer dispatches currentTarget to the block behaviour")
    try_set = "Method trySetNewTarget:(Lnet/minecraft/core/BlockPos;Z)Z"
    require("private boolean trySetNewTarget(net.minecraft.core.BlockPos, boolean);" in laser
            and section(laser, "private void findNextBlockBreakTarget(").count(try_set) == 2
            and section(laser, "public boolean setTargetFromDesignator(").count(try_set) == 1
            and laser.count(try_set) == 3, "Block target selection no longer passes through trySetNewTarget")
    require("Level.destroyBlock:" in section(laser, "public void finishBlockBreaking("),
            "Laser break path changed; re-review the guard")
    with ZipFile(oritech) as jar:
        for member in jar.namelist():
            if member.startswith("rearth/oritech/block/") and "Laser" in member and member.endswith(".class"):
                payload = jar.read(member)
                require(b"canPlayerBreakBlock" not in payload and b"BlockEvent$BreakEvent" not in payload,
                        f"Oritech now checks permissions in {member}; re-review whether this guard is needed")

    piston = section(code(chunks, "dev.ftb.mods.ftbchunks.util.PistonHelper"), "private static boolean prevent(")
    require(all(word in piston for word in ("NIL_UUID", "getTeamId:", "UUID.equals:", "PrivacyMode.PUBLIC")),
            "FTB Chunks piston rule changed; re-check ClaimRule")
    config = code(chunks, "dev.ftb.mods.ftbchunks.FTBChunksWorldConfig")
    require("BooleanValue PISTON_PROTECTION;" in config and "BooleanValue DISABLE_PROTECTION;" in config,
            "FTB Chunks protection switches changed")
    print("PASS native Oritech 1.2.13 Laser Arm seams and FTB Chunks 2101.1.24 piston rule")


def classpath():
    jars = [MODS / name for name in PROVIDERS] + list(PLATFORM)
    return os.pathsep.join(path.as_posix() for path in jars)


def compile_guard(work, cp):
    classes = work / "classes"
    classes.mkdir()
    sources = sorted([*SOURCE.glob("*.java"), *(SOURCE / "mixin").glob("*.java")])
    tool("javac", "--release", "21", "-proc:none", "-encoding", "UTF-8", "-Xlint:-options", "-classpath", cp,
         "-d", classes, *sources, cwd=work)
    entries = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
    require(set(entries) == CLASSES, f"Compiled entries differ: {sorted(set(entries) ^ CLASSES)}")
    entries[META] = (SOURCE / "neoforge.mods.toml").read_text(encoding="utf-8").encode()
    entries[CONFIG] = (SOURCE / CONFIG).read_text(encoding="utf-8").encode()
    config = json.loads(entries[CONFIG])
    require(config["required"] and sorted(config["server"]) == MIXINS and "mixins" not in config
            and "client" not in config, "Mixins must stay server-only and complete")
    return entries


def verify_compiled(artifact, work):
    def code(name):
        return tool("javap", "-p", "-v", "-classpath", artifact, name, cwd=work)

    boundary = code("dev.atmx.oritechlaserclaims.ClaimBoundary")
    require(all(word in boundary for word in ("PISTON_PROTECTION", "DISABLE_PROTECTION", "isManagerLoaded",
                                                "BLOCK_EDIT_MODE", "ClaimRule.prevents")),
            "ClaimBoundary lost an administrator switch or the shared rule")
    forbidden = ("setBlock", "destroyBlock", "getChunk:(II", "addRegionTicket", "removeBlock", "getBlockState")
    for name in ("ClaimBoundary", *("mixin." + mixin for mixin in MIXINS)):
        text = code("dev.atmx.oritechlaserclaims." + name)
        require(not any(word in text for word in forbidden), f"{name} reads or mutates the world")
    mixin = code("dev.atmx.oritechlaserclaims.mixin.LaserArmClaimMixin")
    require('method=["trySetNewTarget(Lnet/minecraft/core/BlockPos;Z)Z"]' in mixin
            and mixin.count('value="HEAD"') == 2 and mixin.count("cancellable=true") == 2
            and mixin.count("require=1") == 2 and "Lrearth/oritech/block/entity/interaction/LaserArmBlockEntity;" in mixin
            and 'method=["fireAtBlocks(Lnet/minecraft/world/level/Level;' in mixin, "Mixin targets changed")
    require("Lorg/spongepowered/asm/mixin/Mixin;" in mixin and "= Utf8               remap" in mixin,
            "Mixin must stay remap=false for the NeoForge Mojang-named runtime")
    print("PASS compiled scope: claim reads only, no world reads, writes or chunk loads")


def run_fixture(work, artifact):
    fixture = work / "fixture"
    fixture.mkdir()
    tool("javac", "--release", "21", "-encoding", "UTF-8", "-classpath", artifact, "-d", fixture,
         SOURCE / "fixture/ClaimRuleFixture.java", cwd=work)
    output = tool("java", "-classpath", os.pathsep.join([str(fixture), str(artifact)]), "ClaimRuleFixture", cwd=work)
    require(output.strip() == "PASS 7 ClaimRule cases", output)
    print(output.strip())
    return output.strip()


def build():
    version = verify_selection()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="build-", dir=OUT) as temporary:
        work = Path(temporary).resolve()
        verify_native(work)
        entries = compile_guard(work, classpath())
        staged = work / ARTIFACT
        write_zip(staged, entries)
        payload = staged.read_bytes()
        verify_compiled(staged, work)
        fixture = run_fixture(work, staged)
        target = OUT / ARTIFACT
        if target.exists():
            require(target.read_bytes() == payload, f"Existing {ARTIFACT} differs; keep it and bump the version")
        else:
            target.write_bytes(payload)
    receipt = {
        "requirements": ["MP-02"],
        "acceptance_tests": ["T-MP-01"],
        "mod_id": MOD,
        "release_version": "0.1.0",
        "artifact": ARTIFACT,
        "artifact_sha256": sha256(payload).hexdigest(),
        "members": {name: sha256(data).hexdigest() for name, data in sorted(entries.items())},
        "source_sha256": {path.relative_to(SOURCE).as_posix(): digest(path)
                          for path in sorted(SOURCE.rglob("*")) if path.is_file() and "__pycache__" not in path.parts},
        "baseline_candidate": {"version": version, "server_sha256": CANDIDATE_SHA},
        "providers_sha256": PROVIDERS,
        "mixin_targets": [LASER + ".trySetNewTarget(Lnet/minecraft/core/BlockPos;Z)Z HEAD",
                          LASER + ".fireAtBlocks(Level,BlockPos,BlockState,LaserArmBlockEntity)V HEAD"],
        "server_only": True,
        "foreign_laser_mixins": "NONE",
        "native_seams": "PASSED",
        "compiled_scope": "PASSED",
        "fixture": fixture,
        "runtime": "NOT RUN (launches paused)",
    }
    (OUT / RECEIPT).write_text(json.dumps(receipt, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"PASS {ARTIFACT} {receipt['artifact_sha256']}")


if __name__ == "__main__":
    build()
