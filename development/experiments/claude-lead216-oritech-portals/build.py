"""Build and statically verify the Oritech collision portal claim boundary (atmxoritechportalclaims 0.1.0)
without running Minecraft.

Steps:
1. Check the Integrated.216 server ZIP and its release lock pin the exact Oritech and FTB JARs used here, that the
   laser, frame and machine claim companions are still packaged, and that no packaged JAR other than the machine
   claim companion names the Particle Accelerator controller, and none names the portal methods targeted here.
2. Check the native Oritech 1.2.13 particle collision seams with javap: every world write reachable from a
   particle-on-particle collision, and that the exited-particle writes stay inside the machine companion's seams.
3. Compile the guard against pinned platform JARs, package it deterministically and check the archive.
4. Compile and run the plain-JVM ClaimRule fixture.
5. Write a JSON receipt to testing/claude-lead216-oritech-portals/.

Usage: py -3.13 -B development/experiments/claude-lead216-oritech-portals/build.py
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

OUT = ROOT / "testing/claude-lead216-oritech-portals"
ARTIFACT = "atmx-oritech-portal-claims-0.1.0.jar"
RECEIPT = "oritech-portal-claims-0.1.0.json"
MOD = "atmxoritechportalclaims"
CONFIG = f"{MOD}.mixins.json"
META = "META-INF/neoforge.mods.toml"
NAMESPACE = "dev/atmx/oritechportalclaims/"
MIXINS = ["CollisionPortalClaimMixin"]
CLASSES = {NAMESPACE + "ClaimBoundary.class", NAMESPACE + "ClaimRule.class",
           *(NAMESPACE + "mixin/" + name + ".class" for name in MIXINS)}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")

CANDIDATE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.216/ATM10-Expanded-Server.zip"
CANDIDATE_SHA = "95918769aba3dea84458a404c3c7cd24fbebafbbcd949f1732e9a3a83029b31a"
PACKAGE = "rearth.oritech.block.entity.accelerator."
CONTROLLER = PACKAGE + "AcceleratorControllerBlockEntity"
ACCELERATOR_CLASSES = [PACKAGE + name for name in (
    "AcceleratorControllerBlockEntity", "AcceleratorParticleLogic", "ParticleCollectorBlockEntity",
    "AcceleratorMotorBlockEntity", "AcceleratorSensorBlockEntity")]
PORTALS = {"spawnEndPortal": 7, "spawnNetherPortal": 5}
MACHINE_COMPANION = "overlay/mods/atmx-oritech-machine-claims-0.1.0.jar"
MACHINE_MIXIN = "dev/atmx/oritechmachineclaims/mixin/AcceleratorClaimMixin.class"
MACHINE_SEAMS = ("handleParticleBlockCollision", "handleParticleEntityCollision")
COMPANIONS = {"overlay/mods/atmx-oritech-laser-claims-0.1.0.jar", "overlay/mods/atmx-oritech-frame-claims-0.1.0.jar",
              MACHINE_COMPANION}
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
WRITES = ("setBlock", "destroyBlock", "removeBlock", "addFreshEntity", "explode", "hurt:", "teleportTo",
          "spawnAtLocation", "Level.addParticle")
SET_BLOCK = "Method net/minecraft/world/level/Level.setBlockAndUpdate:"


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


def methods(text):
    """Split javap -c output into {header: body} for every method."""
    parts = re.split(r"\n\n", text)
    return {part.strip().splitlines()[0].strip(): part for part in parts if "Code:" in part}


def nested_classes(name, data, depth=0):
    """Yield (label, member, bytes) for every class or JSON in a JAR and its jar-in-jar members."""
    with ZipFile(io.BytesIO(data)) as archive:
        for member in archive.namelist():
            if member.endswith(".jar") and depth < 2:
                yield from nested_classes(f"{name}!{member}", archive.read(member), depth + 1)
            elif member.endswith(".class") or member.endswith(".json"):
                yield f"{name}!{member}", member, archive.read(member)


def foreign_references(jars):
    """Classes outside Oritech that name the controller, or any class naming a portal method."""
    controller = re.compile(re.escape(CONTROLLER.replace(".", "/").encode()) + rb"(?![\w$])")
    portal = re.compile(rb"spawn(End|Nether)Portal")
    named, portal_hits = [], []
    for name, data in jars:
        for label, member, payload in nested_classes(name, data):
            if member.startswith("rearth/oritech/"):
                continue
            if controller.search(payload):
                named.append(label)
            if portal.search(payload):
                portal_hits.append(label)
    return named, portal_hits


def verify_selection():
    require(digest(CANDIDATE) == CANDIDATE_SHA, "Integrated.216 server ZIP differs")
    with ZipFile(CANDIDATE) as archive:
        lock = json.loads(archive.read("release-lock.json"))
        overlay = {name: archive.read(name) for name in archive.namelist() if name.endswith(".jar")}
    baseline = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    for name, pin in PROVIDERS.items():
        require(baseline.get(name) == pin, f"Integrated.216 does not lock {name} at the pinned hash")
        require(digest(MODS / name) == pin, f"Local provider differs: {name}")
    require(not any(row["mod_id"] == MOD for row in lock["additions"]), f"{MOD} is already packaged")
    require(not any(name.endswith(ARTIFACT) for name in overlay), "Artifact already present in the candidate")
    require(COMPANIONS <= set(overlay), "Integrated.216 no longer carries the laser, frame and machine claim companions")
    upstream = ((path.name, path.read_bytes()) for path in sorted(MODS.glob("*.jar")))
    named, portal_hits = foreign_references([*upstream, *overlay.items()])
    require(named == [f"{MACHINE_COMPANION}!{MACHINE_MIXIN}"],
            f"Unexpected JARs name the accelerator controller: {named}")
    require(not portal_hits, f"Another JAR already names a portal method: {portal_hits}")
    with ZipFile(io.BytesIO(overlay[MACHINE_COMPANION])) as machine:
        machine_mixin = machine.read(MACHINE_MIXIN)
    require(all(seam.encode() in machine_mixin for seam in MACHINE_SEAMS)
            and b"onParticleCollided" not in machine_mixin and b"setBlockAndUpdate" not in machine_mixin,
            "The machine claim companion's accelerator seams changed; re-check for overlap")
    for path, pin in PLATFORM.items():
        require(digest(path) == pin, f"Platform JAR differs: {path.name}")
    print(f"PASS selection {lock['version']}: providers pinned, only the machine claim companion names the "
          f"controller ({', '.join(MACHINE_SEAMS)}), no JAR names a portal method "
          f"({len(baseline)} baseline, {len(overlay)} overlay JARs)")
    return lock["version"]


def verify_native(work):
    oritech = MODS / ORITECH

    def code(name, jar=oritech):
        return tool("javap", "-p", "-c", "-classpath", jar, name, cwd=work)

    controller = code(CONTROLLER)
    collided = section(controller, "public void onParticleCollided(")
    for method, writes in PORTALS.items():
        require(controller.count(f"Method {method}:") == 1 and f"Method {method}:" in collided,
                f"{method} has a caller other than onParticleCollided")
        body = section(controller, f"private void {method}(net.minecraft.core.BlockPos);")
        require(body.count(SET_BLOCK) == writes, f"{method} no longer has exactly {writes} block writes")
        other = [word for word in WRITES if word != "setBlock" and word in body]
        require(not other and body.count("setBlock") == writes, f"{method} gained another world write: {other}")
        require("BlockPos.withinManhattan:" in body and "canPlayerBreakBlock" not in body
                and "BreakEvent" not in body, f"{method} shape changed or now checks permissions")
    require(re.search(r"bipush\s+8\n\s+\d+: iconst_4\n\s+\d+: bipush\s+8\n\s+\d+: invokestatic .*withinManhattan",
                      section(controller, "private void spawnEndPortal(")), "End portal radius changed")
    require(re.search(r"bipush\s+12\n\s+\d+: iconst_4\n\s+\d+: bipush\s+12\n\s+\d+: invokestatic .*withinManhattan",
                      section(controller, "private void spawnNetherPortal(")), "Nether portal radius changed")
    require("Blocks.END_PORTAL:" in section(controller, "private void spawnEndPortal(")
            and "Blocks.OBSIDIAN:" in section(controller, "private void spawnNetherPortal("), "Portal blocks changed")

    # Every other method of the accelerator family: world writes only where the machine companion already guards.
    owned = {"handleParticleBlockCollision": ("destroyBlock",), "createBlackHole": ("explode", "removeBlock", "setBlock"),
             "handleParticleEntityCollision": ("hurt:",)}
    found = {}
    for name in ACCELERATOR_CLASSES:
        for header, body in methods(code(name)).items():
            hits = [word for word in WRITES if word in body]
            if hits:
                method = re.search(r"(\w+)\(", header).group(1)
                found[f"{name.rsplit('.', 1)[1]}.{method}"] = hits
    expected = {f"AcceleratorControllerBlockEntity.{method}": ["setBlock"] for method in PORTALS}
    expected.update({f"AcceleratorControllerBlockEntity.{method}": [w for w in WRITES if w in words]
                     for method, words in owned.items()})
    require(found == expected, f"Accelerator world writes changed: {found}")
    require(controller.count("Method createBlackHole:") == 1
            and "Method createBlackHole:" in section(controller, "public float handleParticleBlockCollision("),
            "createBlackHole has a caller outside the machine companion's seam")
    collision_scope = collided + section(controller, "private void createCollisionParticles(") \
        + section(controller, "private boolean tryCraftResult(")
    require(not any(word in collision_scope for word in WRITES), "A collision outcome gained an unguarded world write")
    require("ParticleCollectorBlockEntity.onParticleCollided:(I)V" in section(controller, "private void createCollisionParticles("),
            "Collision energy path changed")

    piston = section(code("dev.ftb.mods.ftbchunks.util.PistonHelper", MODS / CHUNKS), "private static boolean prevent(")
    require(all(word in piston for word in ("NIL_UUID", "getTeamId:", "UUID.equals:", "PrivacyMode.PUBLIC")),
            "FTB Chunks piston rule changed; re-check ClaimRule")
    config = code("dev.ftb.mods.ftbchunks.FTBChunksWorldConfig", MODS / CHUNKS)
    require("BooleanValue PISTON_PROTECTION;" in config and "BooleanValue DISABLE_PROTECTION;" in config,
            "FTB Chunks protection switches changed")
    print(f"PASS native Oritech 1.2.13 accelerator writes: {sorted(found)}; portals 7+5 setBlockAndUpdate, "
          "black hole and hits only behind the machine companion's seams; FTB Chunks 2101.1.24 piston rule")
    return found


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

    boundary = code("dev.atmx.oritechportalclaims.ClaimBoundary")
    require(all(word in boundary for word in ("PISTON_PROTECTION", "DISABLE_PROTECTION", "isManagerLoaded",
                                                "BLOCK_EDIT_MODE", "ClaimRule.prevents")),
            "ClaimBoundary lost an administrator switch or the shared rule")
    forbidden = ("destroyBlock", "getChunk:(II", "addRegionTicket", "removeBlock", "hurt:", "addFreshEntity", "explode")
    for name in ("ClaimBoundary", "ClaimRule", *("mixin." + mixin for mixin in MIXINS)):
        text = code("dev.atmx.oritechportalclaims." + name)
        require(not any(word in text for word in forbidden), f"{name} mutates the world")
        if not name.startswith("mixin."):
            require("setBlock" not in text, f"{name} writes blocks")
    text = code("dev.atmx.oritechportalclaims.mixin.CollisionPortalClaimMixin")
    header = text.rsplit("RuntimeInvisibleAnnotations:", 1)[1]
    require("AcceleratorControllerBlockEntity;" in header and "targets=" not in header and "remap=false" in header
            and header.count("class L") == 1, "Mixin target changed")
    require(all(word in text for word in ("spawnEndPortal(Lnet/minecraft/core/BlockPos;)V", "require=7", "allow=7",
                                          "spawnNetherPortal(Lnet/minecraft/core/BlockPos;)V", "require=5", "allow=5",
                                          "WrapOperation", "Level;setBlockAndUpdate(")),
            "Portal wraps changed")
    require(not any(seam in text for seam in (*MACHINE_SEAMS, "createBlackHole", "onParticleCollided", "Inject")),
            "This companion must not wrap a seam owned by the machine claim companion")
    print("PASS compiled scope: claim reads and the two wrapped portal write sets only; no machine-companion seam")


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
        writes = verify_native(work)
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
        "mixin_targets": [CONTROLLER + ".spawnEndPortal(BlockPos) -> 7x Level.setBlockAndUpdate WrapOperation",
                          CONTROLLER + ".spawnNetherPortal(BlockPos) -> 5x Level.setBlockAndUpdate WrapOperation"],
        "accelerator_world_writes": writes,
        "independent_of": {"components": ["oritech-machine-claims", "oritech-laser-claims", "oritech-frame-claims"],
                           "shared_mixin_target_class": CONTROLLER + " (machine companion: handleParticle* HEAD only)",
                           "shared_mixin_methods": "NONE"},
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
