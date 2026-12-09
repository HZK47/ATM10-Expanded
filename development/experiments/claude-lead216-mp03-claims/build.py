"""Build and statically verify the Mekanism radiation claim boundary (atmxradiationclaims 0.1.0)
without running Minecraft.

Steps:
1. Check that the Integrated.215 server ZIP and its release lock pin the exact Mekanism and FTB JARs used here,
   and that no packaged JAR other than Mekanism itself and the known radiation attenuation companion names a
   class targeted here. The attenuation companion's mixins must target different methods.
2. Check the native Mekanism 10.7.19 reading seams: the two RadiationManager call sites, the
   RadiationLevelData source sum, and the FTB Chunks switch and API used.
3. Compile the guard against pinned platform JARs, package it deterministically and check the archive.
4. Compile and run the plain-JVM ClaimRule fixture.
5. Write a JSON receipt to testing/claude-lead216-mp03-claims/.

Usage: py -3.13 -B development/experiments/claude-lead216-mp03-claims/build.py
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

OUT = ROOT / "testing/claude-lead216-mp03-claims"
ARTIFACT = "atmx-radiation-claims-0.1.0.jar"
RECEIPT = "radiation-claims-0.1.0.json"
MOD = "atmxradiationclaims"
CONFIG = f"{MOD}.mixins.json"
META = "META-INF/neoforge.mods.toml"
NAMESPACE = "dev/atmx/radiationclaims/"
MIXINS = ["RadiationLevelDataClaimMixin", "RadiationManagerClaimMixin"]
CLASSES = {NAMESPACE + "ClaimRule.class", NAMESPACE + "RadiationClaims.class", NAMESPACE + "RadiationClaims$1.class",
           *(NAMESPACE + "mixin/" + name + ".class" for name in MIXINS)}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")

CANDIDATE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.215/ATM10-Expanded-Server.zip"
CANDIDATE_SHA = "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6"
MANAGER = "mekanism.common.lib.radiation.RadiationManager"
DATA = "mekanism.common.lib.radiation.RadiationLevelData"
TARGETS = (MANAGER, DATA)
ATTENUATION = "overlay/mods/atmx-radiation-attenuation-0.1.0.jar"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
MEKANISM = "Mekanism-1.21.1-10.7.19.85.jar"
CHUNKS = "ftb-chunks-neoforge-2101.1.24.jar"
PROVIDERS = {
    MEKANISM: "004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43",
    CHUNKS: "4fd569936a0dc966e114d92d98277baec6c9b8337b215a30648b63f9cb860a1f",
    "ftb-teams-neoforge-2101.1.12.jar": "b3f33436070b7ae4a706280561f1d2f1d1eb1a089cb13ec9851e99646165aed2",
    "ftb-library-neoforge-2101.1.39.jar": "ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95",
    "architectury-13.0.12-neoforge.jar": "aa558d884c9d35399bf5471e042d6be30c32e4a1cf0a5d06a4480ad49dba3ac0",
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
READ_CALL = ("Method mekanism/common/lib/radiation/RadiationLevelData.getRadiationLevelAndMaxMagnitude:"
             "(Lnet/minecraft/core/BlockPos;)Lmekanism/common/lib/radiation/LevelAndMaxMagnitude;")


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
    """Classes outside Mekanism itself that name a class this component mixes into."""
    needles = [re.compile(re.escape(target.replace(".", "/").encode()) + rb"(?![\w$])") for target in TARGETS]
    hits = {}
    for name, data in jars:
        for label, member, payload in nested_classes(name, data):
            if not member.startswith("mekanism/") and any(needle.search(payload) for needle in needles):
                hits[label] = payload
    return hits


def verify_selection():
    require(digest(CANDIDATE) == CANDIDATE_SHA, "Integrated.215 server ZIP differs")
    with ZipFile(CANDIDATE) as archive:
        lock = json.loads(archive.read("release-lock.json"))
        overlay = {name: archive.read(name) for name in archive.namelist() if name.endswith(".jar")}
    baseline = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    for name, pin in PROVIDERS.items():
        require(baseline.get(name) == pin, f"Integrated.215 does not lock {name} at the pinned hash")
        require(digest(MODS / name) == pin, f"Local provider differs: {name}")
    require(not any(row["mod_id"] == MOD for row in lock["additions"]), f"{MOD} is already packaged")
    require(not any(name.endswith(ARTIFACT) for name in overlay), "Artifact already present in the candidate")
    upstream = ((path.name, path.read_bytes()) for path in sorted(MODS.glob("*.jar")))
    hits = foreign_target_references([*upstream, *overlay.items()])
    # mekmm names RadiationManager only to call it; the attenuation companion mixes into other methods.
    allowed = re.compile(r"^(mekmm-1\.21\.1-1\.4\.2\.jar!com/jerry/meklm/.*\.class|"
                         + re.escape(ATTENUATION) + r"!dev/atmx/radiationattenuation/.*\.class)$")
    require(all(allowed.match(label) for label in hits), f"Another JAR names a target class: {sorted(hits)}")
    for label, payload in hits.items():
        require(b"getRadiationLevelAndMaxMagnitude" not in payload and b"IndexedCuboidMap" not in payload,
                f"{label} touches the reading this component wraps")
    require(any(label.startswith(ATTENUATION) and label.endswith("NativeRadiationAdmissionMixin.class") for label in hits),
            "Radiation attenuation companion changed; re-review shared RadiationManager mixins")
    for path, pin in PLATFORM.items():
        require(digest(path) == pin, f"Platform JAR differs: {path.name}")
    print(f"PASS selection {lock['version']}: providers pinned; {len(hits)} foreign RadiationManager references, "
          "none touch the wrapped reading")
    return lock["version"], sorted(hits)


def verify_native(work):
    mekanism = MODS / MEKANISM
    chunks = MODS / CHUNKS

    def code(jar, name):
        return tool("javap", "-p", "-c", "-classpath", jar, name, cwd=work)

    manager = code(mekanism, MANAGER)
    require(manager.count(READ_CALL) == 2, "RadiationManager no longer reads RadiationLevelData exactly twice")
    at_position = section(manager, "public double getRadiationLevel(net.minecraft.world.level.Level, net.minecraft.core.BlockPos);")
    at_entity = section(manager, "public mekanism.common.lib.radiation.LevelAndMaxMagnitude getRadiationLevelAndMaxMagnitude(net.minecraft.world.entity.Entity);")
    require(READ_CALL in at_position and READ_CALL in at_entity, "Reading call sites moved")
    via_entity = section(manager, "public double getRadiationLevel(net.minecraft.world.entity.Entity);")
    require("Method getRadiationLevel:(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;)D" in via_entity,
            "Entity level reading no longer delegates to the position reading")

    data = code(mekanism, DATA)
    reading = section(data, "public mekanism.common.lib.radiation.LevelAndMaxMagnitude getRadiationLevelAndMaxMagnitude(net.minecraft.core.BlockPos);")
    find = "Method mekanism/common/lib/collection/IndexedCuboidMap.find:(Lnet/minecraft/core/BlockPos;)Ljava/util/Iterator;"
    require(data.count(find) == 1 and find in reading and "RadiationUtil.computeExposure" in reading
            and "RadiationSource.getMagnitude" in reading, "Native source sum changed")

    exposure = code(mekanism, "mekanism.common.lib.radiation.PlayerExposure")
    require("RadiationManager.getRadiationLevel:(Lnet/minecraft/world/entity/Entity;)D" in section(exposure, "private static void updateEntityRadiation(")
            and "RadiationManager.getRadiationLevelAndMaxMagnitude:(Lnet/minecraft/world/entity/Entity;)" in exposure,
            "Entity dose no longer goes through the wrapped readings")

    world = code(chunks, "dev.ftb.mods.ftbchunks.FTBChunksWorldConfig")
    require("BooleanValue DISABLE_PROTECTION;" in world, "FTB Chunks protection switch changed")
    api = code(chunks, "dev.ftb.mods.ftbchunks.api.FTBChunksAPI$API")
    require("isManagerLoaded()" in api and "getManager()" in api, "FTB Chunks API changed")
    print("PASS native Mekanism 10.7.19 reading seams and FTB Chunks 2101.1.24 API")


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

    claims = code("dev.atmx.radiationclaims.RadiationClaims") + code("dev.atmx.radiationclaims.RadiationClaims$1")
    require(all(word in claims for word in ("DISABLE_PROTECTION", "isManagerLoaded", "ClaimRule.excludes", "ThreadLocal")),
            "RadiationClaims lost the administrator switch or the shared rule")
    forbidden = ("setBlock", "destroyBlock", "getChunk:(II", "addRegionTicket", "removeBlock", "hurt:",
                 "removeRadiationSource", "radiate:", "clearSources", "decay:", "setMagnitude")
    expected = {
        "RadiationManagerClaimMixin": ("RadiationManager;", ("getRadiationLevel(Lnet/minecraft/world/level/Level;",
                                       "getRadiationLevelAndMaxMagnitude(Lnet/minecraft/world/entity/Entity;)",
                                       "WrapOperation", "allow=1", "argsOnly")),
        "RadiationLevelDataClaimMixin": ("RadiationLevelData;", ("IndexedCuboidMap;find(", "WrapOperation", "allow=1")),
    }
    for name in ("ClaimRule", "RadiationClaims", "RadiationClaims$1", *("mixin." + mixin for mixin in MIXINS)):
        text = code("dev.atmx.radiationclaims." + name)
        require(not any(word in text for word in forbidden), f"{name} mutates the world or radiation sources")
    for mixin, (target, words) in expected.items():
        text = code("dev.atmx.radiationclaims.mixin." + mixin)
        header = text.rsplit("RuntimeInvisibleAnnotations:", 1)[1]
        require(target in header and "targets=" not in header and "remap=false" in header
                and header.count("class L") == 1 and all(word in text for word in words) and "require=1" in text,
                f"{mixin} targets changed")
        require("radiate(" not in text and "PlayerExposure" not in text,
                f"{mixin} must not target the attenuation companion's methods")
    print("PASS compiled scope: claim reads only, no world writes, source edits, damage or chunk loads")


def run_fixture(work, artifact):
    fixture = work / "fixture"
    fixture.mkdir()
    tool("javac", "--release", "21", "-encoding", "UTF-8", "-classpath", artifact, "-d", fixture,
         SOURCE / "fixture/ClaimRuleFixture.java", cwd=work)
    output = tool("java", "-classpath", os.pathsep.join([str(fixture), str(artifact)]), "ClaimRuleFixture", cwd=work)
    require(output.strip() == "PASS 6 ClaimRule cases", output)
    print(output.strip())
    return output.strip()


def build():
    version, foreign = verify_selection()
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
        "requirements": ["MP-03", "MP-02"],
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
        "mixin_targets": [MANAGER + ".getRadiationLevel(Level,BlockPos)D -> RadiationLevelData.getRadiationLevelAndMaxMagnitude WrapOperation",
                          MANAGER + ".getRadiationLevelAndMaxMagnitude(Entity) -> RadiationLevelData.getRadiationLevelAndMaxMagnitude WrapOperation",
                          DATA + ".getRadiationLevelAndMaxMagnitude(BlockPos) -> IndexedCuboidMap.find WrapOperation"],
        "foreign_target_references": foreign,
        "independent_of": {"components": ["radiation-attenuation"], "shared_mixin_methods": "NONE"},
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
