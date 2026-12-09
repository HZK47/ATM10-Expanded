"""Build and statically verify the Oritech frame and hunter claim boundary (atmxoritechframeclaims 0.1.0)
without running Minecraft.

Steps:
1. Check the Integrated.211 server ZIP and its release lock pin the exact Oritech and FTB JARs used here,
   and that no packaged JAR (nor the separate laser claim component) mixes into the classes targeted here.
2. Check the native Oritech 1.2.13 frame-machine and hunter seams and the FTB Chunks 2101.1.24 piston rule.
3. Compile the guard against pinned platform JARs, package it deterministically and check the archive.
4. Compile and run the plain-JVM ClaimRule fixture.
5. Write a JSON receipt to testing/claude-lead211-permissions/.

Usage: py -3.13 -B development/experiments/claude-lead211-permissions-oritech-frame-claims/build.py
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
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import write_zip  # noqa: E402  (project tools are imported by module name)

OUT = ROOT / "testing/claude-lead211-permissions/oritech-frame-claims"
ARTIFACT = "atmx-oritech-frame-claims-0.1.0.jar"
RECEIPT = "oritech-frame-claims-0.1.0.json"
MOD = "atmxoritechframeclaims"
CONFIG = f"{MOD}.mixins.json"
META = "META-INF/neoforge.mods.toml"
NAMESPACE = "dev/atmx/oritechframeclaims/"
MIXINS = ["FrameWorkClaimMixin", "LaserHunterClaimMixin"]
CLASSES = {NAMESPACE + "ClaimBoundary.class", NAMESPACE + "ClaimRule.class",
           *(NAMESPACE + "mixin/" + name + ".class" for name in MIXINS)}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")

CANDIDATE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.211/ATM10-Expanded-Server.zip"
CANDIDATE_SHA = "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb"
FRAME = "rearth.oritech.block.base.entity.FrameInteractionBlockEntity"
BEHAVIOR = "rearth.oritech.block.behavior.LaserArmEntityBehavior"
TARGETS = (FRAME, BEHAVIOR, BEHAVIOR + "$2")
FRAME_MACHINES = {
    "rearth/oritech/block/entity/interaction/DestroyerBlockEntity.class": "MultiblockFrameInteractionEntity",
    "rearth/oritech/block/entity/interaction/PlacerBlockEntity.class": "ItemEnergyFrameInteractionBlockEntity",
    "rearth/oritech/block/entity/interaction/FertilizerBlockEntity.class": "ItemEnergyFrameInteractionBlockEntity",
}
# The separate laser block component must stay independent: it may only target LaserArmBlockEntity.
LASER_COMPONENT = ROOT / "testing/claude-lead211-permissions/oritech-laser-claims/atmx-oritech-laser-claims-0.1.0.jar"
LASER_COMPONENT_SHA = "43c6e365de40b85458f5e0f794ee8b5f7ee7cae2cc6fcff177881744a821bb62"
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
MIXIN_EXTRAS = ("META-INF/jarjar/mixinextras-neoforge-0.5.5.jar",
                "f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf")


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


def nested_classes(name, data, depth=0):
    """Yield (label, member, bytes) for every class or JSON in a JAR and its jar-in-jar members."""
    with ZipFile(io.BytesIO(data)) as archive:
        for member in archive.namelist():
            if member.endswith(".jar") and depth < 2:
                yield from nested_classes(f"{name}!{member}", archive.read(member), depth + 1)
            elif member.endswith(".class") or member.endswith(".json"):
                yield f"{name}!{member}", member, archive.read(member)


def foreign_target_references(jars):
    """Classes outside Oritech itself that name a class this component mixes into."""
    needles = [re.compile(re.escape(target.replace(".", "/").encode()) + rb"(?![\w$])") for target in TARGETS]
    hits = []
    for name, data in jars:
        for label, member, payload in nested_classes(name, data):
            if not member.startswith("rearth/oritech/") and any(needle.search(payload) for needle in needles):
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
    require(digest(LASER_COMPONENT) == LASER_COMPONENT_SHA, "Laser claim component JAR differs")
    upstream = ((path.name, path.read_bytes()) for path in sorted(MODS.glob("*.jar")))
    hits = foreign_target_references([*upstream, *overlay.items(), (LASER_COMPONENT.name, LASER_COMPONENT.read_bytes())])
    require(not hits, f"Another JAR already names a target class: {hits}")
    for path, pin in PLATFORM.items():
        require(digest(path) == pin, f"Platform JAR differs: {path.name}")
    print(f"PASS selection {lock['version']}: providers pinned, no other mixin on the frame base or hunter "
          f"behaviours in {len(baseline)} baseline JARs, {len(overlay)} overlay JARs or the laser component")
    return lock["version"]


def verify_native(work):
    oritech = MODS / ORITECH
    chunks = MODS / CHUNKS

    def code(jar, name):
        return tool("javap", "-p", "-c", "-classpath", jar, name, cwd=work)

    frame = code(oritech, FRAME)
    tick = section(frame, "public void serverTick(")
    work_call = "Method hasWorkAvailable:(Lnet/minecraft/core/BlockPos;)Z"
    finish_call = "Method finishBlockWork:(Lnet/minecraft/core/BlockPos;)V"
    require(tick.count(work_call) == 1 and frame.count(work_call) == 1
            and tick.count(finish_call) == 1 and frame.count(finish_call) == 1,
            "Frame work checks and finishes are no longer only in serverTick")
    require(tick.index("Field currentTarget:") < tick.index(work_call)
            and tick.index("Field lastTarget:") < tick.index(finish_call), "Frame cell arguments changed")

    with ZipFile(oritech) as jar:
        subclasses = set()
        for member in jar.namelist():
            if member.endswith(".class") and not member.startswith("rearth/oritech/block/base/entity/"):
                header = code(oritech, member[:-6].replace("/", ".")).split("{", 1)[0] \
                    if b"FrameInteraction" in jar.read(member) else ""
                if re.search(r"extends rearth\.oritech\.block\.base\.entity\.\w*FrameInteraction\w*", header):
                    subclasses.add(member)
    require(subclasses == set(FRAME_MACHINES), f"Frame machine set changed: {sorted(subclasses)}")
    for member, parent in FRAME_MACHINES.items():
        machine = code(oritech, member[:-6].replace("/", "."))
        require(f"extends rearth.oritech.block.base.entity.{parent}" in machine
                and "serverTick(" not in machine, f"{member} now overrides serverTick or changed parent")
        finish = section(machine, "public void finishBlockWork(")
        require(any(word in finish for word in ("destroyBlock:", "setBlock:", "setBlockAndUpdate:")),
                f"{member} no longer changes the world in finishBlockWork")
        require("canPlayerBreakBlock" not in machine and "BlockEvent$BreakEvent" not in machine,
                f"{member} now checks permissions; re-review whether this guard is needed")

    behavior = code(oritech, BEHAVIOR)
    fire = section(behavior, "public boolean fireAtEntity(")
    require("LivingEntity.hurt:" in fire and "getLaserPlayerEntity:" in fire, "Hunter damage moved")
    defaults = section(behavior, "public static void registerDefaults(")
    require(re.search(r"EntityType\.PLAYER:.*\n.*getstatic.*Field transferPowerBehavior:", defaults)
            and re.search(r"EntityType\.CREEPER:.*\n.*getstatic.*Field chargeEntityBehavior:", defaults)
            and "LaserArmEntityBehavior$1.\"<init>\"" in defaults and "LaserArmEntityBehavior$2.\"<init>\"" in defaults,
            "Entity behaviour registry changed")
    creeper = section(code(oritech, BEHAVIOR + "$2"), "public boolean fireAtEntity(")
    require(creeper.index("Creeper.DATA_IS_POWERED:") < creeper.index("LaserArmEntityBehavior.fireAtEntity:"),
            "Creeper behaviour changed")
    require("hurt:" not in code(oritech, BEHAVIOR + "$1"), "Player behaviour now deals damage")
    laser = code(oritech, "rearth.oritech.block.entity.interaction.LaserArmBlockEntity")
    require(laser.count("LaserArmEntityBehavior.fireAtEntity:") == 1
            and "LaserArmEntityBehavior.fireAtEntity:" in section(laser, "private void fireAtLivingEntities("),
            "Hunter dispatch changed")

    piston = section(code(chunks, "dev.ftb.mods.ftbchunks.util.PistonHelper"), "private static boolean prevent(")
    require(all(word in piston for word in ("NIL_UUID", "getTeamId:", "UUID.equals:", "PrivacyMode.PUBLIC")),
            "FTB Chunks piston rule changed; re-check ClaimRule")
    config = code(chunks, "dev.ftb.mods.ftbchunks.FTBChunksWorldConfig")
    require("BooleanValue PISTON_PROTECTION;" in config and "BooleanValue DISABLE_PROTECTION;" in config,
            "FTB Chunks protection switches changed")
    print("PASS native Oritech 1.2.13 frame and hunter seams and FTB Chunks 2101.1.24 piston rule")


def classpath(work):
    jars = [MODS / name for name in PROVIDERS] + list(PLATFORM)
    with ZipFile(NEO) as loader:
        data = loader.read(MIXIN_EXTRAS[0])
    require(sha256(data).hexdigest() == MIXIN_EXTRAS[1], "NeoForge MixinExtras differs")
    extras = work / Path(MIXIN_EXTRAS[0]).name
    extras.write_bytes(data)
    jars.append(extras)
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

    boundary = code("dev.atmx.oritechframeclaims.ClaimBoundary")
    require(all(word in boundary for word in ("PISTON_PROTECTION", "DISABLE_PROTECTION", "isManagerLoaded",
                                                "BLOCK_EDIT_MODE", "ClaimRule.prevents")),
            "ClaimBoundary lost an administrator switch or the shared rule")
    forbidden = ("setBlock", "destroyBlock", "getChunk:(II", "addRegionTicket", "removeBlock", "getBlockState", "hurt:")
    for name in ("ClaimBoundary", *("mixin." + mixin for mixin in MIXINS)):
        text = code("dev.atmx.oritechframeclaims." + name)
        require(not any(word in text for word in forbidden), f"{name} reads or mutates the world")
    expected_targets = {
        "FrameWorkClaimMixin": ("value=[class Lrearth/oritech/block/base/entity/FrameInteractionBlockEntity;]", None),
        "LaserHunterClaimMixin": ("value=[class Lrearth/oritech/block/behavior/LaserArmEntityBehavior;]",
                                  'targets=["rearth.oritech.block.behavior.LaserArmEntityBehavior$2"]'),
    }
    for mixin, (value, targets) in expected_targets.items():
        header = code("dev.atmx.oritechframeclaims.mixin." + mixin).rsplit("RuntimeInvisibleAnnotations:", 1)[1]
        require(value in header and (targets in header if targets else "targets=" not in header)
                and "remap=false" in header and "LaserArmBlockEntity" not in header,
                f"{mixin} class targets changed (LaserArmBlockEntity belongs to the laser component)")
    frame = code("dev.atmx.oritechframeclaims.mixin.FrameWorkClaimMixin")
    require(frame.count("WrapOperation") >= 2 and "FrameInteractionBlockEntity;hasWorkAvailable(" in frame
            and "FrameInteractionBlockEntity;finishBlockWork(" in frame and frame.count("allow=1") == 2
            and frame.count("require=1") == 2, "Frame mixin targets changed")
    hunter = code("dev.atmx.oritechframeclaims.mixin.LaserHunterClaimMixin")
    require("rearth.oritech.block.behavior.LaserArmEntityBehavior$2" in hunter
            and "Lrearth/oritech/block/behavior/LaserArmEntityBehavior;" in hunter
            and hunter.count("cancellable=true") == 1 and 'value="HEAD"' in hunter, "Hunter mixin targets changed")
    for text in (frame, hunter):
        require("= Utf8               remap" in text, "Mixins must stay remap=false")
    print("PASS compiled scope: claim reads only, no world reads, writes, damage or chunk loads")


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
        entries = compile_guard(work, classpath(work))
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
        "mixin_targets": [FRAME + ".serverTick -> hasWorkAvailable(BlockPos)Z WrapOperation",
                          FRAME + ".serverTick -> finishBlockWork(BlockPos)V WrapOperation",
                          BEHAVIOR + ".fireAtEntity(Level,LaserArmBlockEntity,LivingEntity)Z HEAD",
                          BEHAVIOR + "$2.fireAtEntity(Level,LaserArmBlockEntity,LivingEntity)Z HEAD"],
        "independent_of": {"component": "oritech-laser-claims", "sha256": LASER_COMPONENT_SHA,
                           "shared_mixin_targets": "NONE"},
        "server_only": True,
        "native_seams": "PASSED",
        "compiled_scope": "PASSED",
        "fixture": fixture,
        "runtime": "NOT RUN (launches paused)",
    }
    (OUT / RECEIPT).write_text(json.dumps(receipt, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"PASS {ARTIFACT} {receipt['artifact_sha256']}")


if __name__ == "__main__":
    build()
