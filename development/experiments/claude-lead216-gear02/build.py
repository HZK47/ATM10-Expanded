"""Build and statically verify the Shock Pendant attributed residual (atmxshockresidual 0.1.0) without Minecraft.

Steps:
1. Check the Integrated.216 server ZIP, its release lock, the pinned Reliquified Artifacts, Relics and Artifacts
   JARs and the two packaged relic-residual companions; check no other JAR names the targeted handler class.
2. Check the native seams: the Shock Pendant handler has one setAmount(0) and one setCanceled(true), inside the
   lightning_bolt 'resistance' branch; vanilla lightning (weather and Channeling) uses the unattributed source.
3. Compile against pinned platform and provider JARs, package deterministically twice and compare bytes.
4. Check the compiled mixin targets and scope.
5. Compile and run the plain-JVM attribution fixture.
6. Write a JSON receipt to testing/claude-lead216-gear02/.

Usage: py -3.13 -B development/experiments/claude-lead216-gear02/build.py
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

OUT = ROOT / "testing/claude-lead216-gear02"
VERSION = "0.1.0"
ARTIFACT = f"atmx-shock-pendant-attributed-residual-{VERSION}.jar"
RECEIPT = f"shock-pendant-attributed-residual-{VERSION}.json"
MOD = "atmxshockresidual"
CONFIG = f"{MOD}.mixins.json"
META = "META-INF/neoforge.mods.toml"
NAMESPACE = "dev/atmx/shockresidual/"
CLASSES = {NAMESPACE + "ShockAttribution.class", NAMESPACE + "ShockResidualHook.class",
           NAMESPACE + "mixin/ShockPendantResidualMixin.class"}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")

CANDIDATE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.216/ATM10-Expanded-Server.zip"
CANDIDATE_SHA = "95918769aba3dea84458a404c3c7cd24fbebafbbcd949f1732e9a3a83029b31a"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
RELIQUIFIED = "reliquified_artifacts-1.21.1-1.0.9.jar"
PROVIDERS = {
    RELIQUIFIED: "b074e7bbb010b1030f4def909548ccca1b43bec82584e2cc03e29e6baa6040d6",
    "relics-1.21.1-0.12.11.jar": "74cd000a5f3c9a97ad3a1a02820ec1813fed0b2b75aedf770e1b11dd909f5c0a",
    "artifacts-neoforge-13.2.5.jar": "e36a929420a0a616abdb28f5bbbdb866a426aa3bb78d1b39bc1183927c101ce6",
}
ORITECH = ("oritech-neoforge-1.21.1-1.2.13.jar", "32600bf5b08fcf6d4a49e557f90ee45b238098170777872c8919d9fdb0a1b828")
SINKING = "overlay/mods/atmx-charm-of-sinking-residual-0.1.1.jar"
COMPANIONS = {
    SINKING: "834337ed02efa87e89fc1fafa795bf4e0392ace987aee815526a8059a2cb1f5a",
    "overlay/mods/atmx-reliquified-attributed-residual-0.1.1.jar":
        "b278da33d8ea22f97ea7a515a178a6a1863668697f6110717ee050351af4f609",
}
LIBRARIES = ROOT / "testing/release-server-0.1.0-dev.integrated.21/libraries"
NEO = LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar"
GAME = LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar"
PLATFORM = {
    NEO: "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    NEO.with_name("neoforge-21.1.266-server.jar"): "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    GAME: "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
    LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-extra.jar":
        "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd",
    LIBRARIES / "net/fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/sponge-mixin-0.16.4+mixin.0.8.7.jar":
        "921a2ca066d82d15d2939efd5eb22754e308db74b1e4277130a76625c3638dfd",
    LIBRARIES / "net/neoforged/bus/8.0.5/bus-8.0.5.jar":
        "705e24f37752809499a5cd0c7dd31eaabf3d933c5d3b2060168e94e9ef62593a",
    LIBRARIES / "net/neoforged/mergetool/2.0.0/mergetool-2.0.0-api.jar":
        "0260881294d8b218afe3d673f084d3745a55c28b35205d07d5e62d7f22202a00",
    LIBRARIES / "com/mojang/datafixerupper/8.0.16/datafixerupper-8.0.16.jar":
        "ffc138bc2596c291781b0d5e211ccac51f0f2345f27fc2742f335cedf7e2870d",
}
MIXIN_EXTRAS = ("META-INF/jarjar/mixinextras-neoforge-0.5.5.jar",
                "f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf")
TARGET = "it.hurts.shatterbyte.reliquified_artifacts.items.necklace.ShockPendantItem$CommonEvents"
HANDLER = "public static void onLivingIncomingDamage(net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent);"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def tool(name, *arguments, cwd=ROOT):
    return subprocess.check_output([str(JDK / f"{name}.exe"), *map(str, arguments)], cwd=cwd,
                                   encoding="utf-8", errors="replace", timeout=300)


def section(text, header):
    start = text.index(header)
    end = text.find("\n\n", start)
    return text[start:end if end != -1 else len(text)]


def nested(name, data, depth=0):
    with ZipFile(io.BytesIO(data)) as archive:
        for member in archive.namelist():
            if member.endswith(".jar") and depth < 2:
                yield from nested(f"{name}!{member}", archive.read(member), depth + 1)
            elif member.endswith(".class") or member.endswith(".json"):
                yield f"{name}!{member}", member, archive.read(member)


def verify_selection(work):
    require(digest(CANDIDATE) == CANDIDATE_SHA, "Integrated.216 server ZIP differs")
    with ZipFile(CANDIDATE) as archive:
        lock = json.loads(archive.read("release-lock.json"))
        overlay = {name: archive.read(name) for name in archive.namelist() if name.endswith(".jar")}
    baseline = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    for name, pin in PROVIDERS.items():
        require(baseline.get(name) == pin, f"Integrated.216 does not lock {name} at the pinned hash")
        require(digest(MODS / name) == pin, f"Local provider differs: {name}")
    require(baseline.get(ORITECH[0]) == ORITECH[1] and digest(MODS / ORITECH[0]) == ORITECH[1], "Oritech differs")
    companions = {}
    for member, pin in COMPANIONS.items():
        require(member in overlay and sha256(overlay[member]).hexdigest() == pin, f"Companion differs: {member}")
        companions[member] = work / Path(member).name
        companions[member].write_bytes(overlay[member])
    require(not any(name.endswith(ARTIFACT) for name in overlay), "Artifact already present in the candidate")
    for name, data in overlay.items():
        with ZipFile(io.BytesIO(data)) as jar:
            if META in jar.namelist():
                require(f'modId="{MOD}"' not in jar.read(META).decode("utf-8", "replace"), f"{MOD} already packaged")
    # No other packaged JAR (upstream or overlay) may already mix into or name the Shock Pendant handler.
    needle = re.compile(re.escape(TARGET.replace(".", "/").encode()) + rb"(?![\w$])")
    dotted = re.compile(re.escape(TARGET.encode()) + rb"(?![\w$])")
    hits = []
    upstream = [(path.name, path.read_bytes()) for path in sorted(MODS.glob("*.jar")) if path.name != RELIQUIFIED]
    for name, data in [*upstream, *overlay.items()]:
        for label, member, payload in nested(name, data):
            if needle.search(payload) or dotted.search(payload):
                hits.append(label)
    require(not hits, f"Another JAR already names the Shock Pendant handler: {hits}")
    for path, pin in PLATFORM.items():
        require(digest(path) == pin, f"Platform JAR differs: {path.name}")
    print(f"PASS selection {lock['version']}: providers, companions and platform pinned; no other JAR targets "
          f"the Shock Pendant handler ({len(upstream)} upstream, {len(overlay)} overlay JARs)")
    return lock["version"], companions


def verify_native(work, companions):
    def code(jar, name):
        return tool("javap", "-p", "-c", "-classpath", jar, name, cwd=work)

    handler = section(code(MODS / RELIQUIFIED, TARGET), HANDLER)
    require(handler.count("LivingIncomingDamageEvent.setAmount:(F)V") == 1
            and handler.count("LivingIncomingDamageEvent.setCanceled:(Z)V") == 1, "Handler call counts changed")
    immunity = re.search(r"iload_3\n.*ifeq\s+(\d+)\n.*iload\s+6\n.*ifeq\s+\1\n.*aload_0\n.*fconst_0\n"
                         r".*setAmount:\(F\)V\n.*aload_0\n.*iconst_1\n.*setCanceled:\(Z\)V", handler)
    lightning = re.search(r"getSource:.*\n.*Field net/minecraft/world/damagesource/DamageTypes\.LIGHTNING_BOLT:.*\n"
                          r".*DamageSource\.is:\(Lnet/minecraft/resources/ResourceKey;\)Z\n.*istore_3", handler)
    resistance = re.search(r"iload_3\n.*ifeq.*\n.*\n.*String resistance\n.*getRankModifierData:.*\n.*isEnabled:.*\n"
                           r".*ifeq.*\n.*iconst_1\n.*istore\s+6", handler)
    require(immunity and lightning and resistance, "Shock Pendant lightning immunity branch changed")
    others = [name for name in ("FlamePendantItem", "WitheredBraceletItem", "StriderShoesItem")
              if name.encode() in ZipFile(companions["overlay/mods/atmx-reliquified-attributed-residual-0.1.1.jar"])
              .read("atmxrelicresidual.mixins.json") + b"".join(
                  ZipFile(companions["overlay/mods/atmx-reliquified-attributed-residual-0.1.1.jar"]).read(m)
                  for m in ZipFile(companions["overlay/mods/atmx-reliquified-attributed-residual-0.1.1.jar"]).namelist()
                  if m.endswith(".class"))]
    require(len(others) == 3, "Packaged attributed residual no longer covers the three companion relics")
    sources = code(GAME, "net.minecraft.world.damagesource.DamageSources")
    bolt = section(sources, "public net.minecraft.world.damagesource.DamageSource lightningBolt();")
    cached = re.search(r"DamageTypes\.LIGHTNING_BOLT:.*\n.*Method source:\(Lnet/minecraft/resources/ResourceKey;\)"
                       r"Lnet/minecraft/world/damagesource/DamageSource;\n.*putfield.*Field lightningBolt:", sources)
    require(cached and "getfield" in bolt and "Field lightningBolt:" in bolt and sources.count("LIGHTNING_BOLT:") == 1,
            "Vanilla lightning source is no longer the cached unattributed source")
    thunder = section(code(GAME, "net.minecraft.world.entity.Entity"),
                      "public void thunderHit(net.minecraft.server.level.ServerLevel, net.minecraft.world.entity.LightningBolt);")
    require("lightningBolt:()" in thunder, "Vanilla thunderHit no longer uses the unattributed lightning source")
    # Evidence of the gap: packaged Oritech player weapons deal minecraft:lightning_bolt with the attacker attached.
    attributed_bolt = re.compile(r"DamageTypes\.LIGHTNING_BOLT:.*\n(?:.*\n){0,6}?.*DamageSource\.\"<init>\":"
                                 r"\(Lnet/minecraft/core/Holder;Lnet/minecraft/world/entity/Entity;\)V")
    for weapon in ("rearth.oritech.item.tools.ElectricMaceItem", "rearth.oritech.item.tools.PortableLaserItem"):
        require(attributed_bolt.search(code(MODS / ORITECH[0], weapon)), f"{weapon} no longer deals attributed lightning")
    floor = code(companions[SINKING], "dev.atmx.sinkingguard.SinkingResistance")
    require("public static double representable(double, float, float);" in floor, "Shared floor API changed")
    print("PASS native Shock Pendant lightning immunity branch, vanilla unattributed lightning, shared floor API")


def classpath(work, companions):
    jars = [MODS / name for name in PROVIDERS] + list(PLATFORM) + list(companions.values())
    with ZipFile(NEO) as loader:
        data = loader.read(MIXIN_EXTRAS[0])
    require(sha256(data).hexdigest() == MIXIN_EXTRAS[1], "NeoForge MixinExtras differs")
    extras = work / Path(MIXIN_EXTRAS[0]).name
    extras.write_bytes(data)
    jars.append(extras)
    return os.pathsep.join(path.as_posix() for path in jars)


def compile_once(work, cp):
    classes = work / "classes"
    classes.mkdir()
    sources = sorted([*SOURCE.glob("*.java"), *(SOURCE / "mixin").glob("*.java")])
    tool("javac", "--release", "21", "-proc:none", "-encoding", "UTF-8", "-Xlint:-options", "-classpath", cp,
         "-d", classes, *sources, cwd=work)
    entries = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
    require(set(entries) == CLASSES, f"Compiled entries differ: {sorted(set(entries) ^ CLASSES)}")
    entries[META] = (SOURCE / "neoforge.mods.toml").read_bytes()
    entries[CONFIG] = (SOURCE / CONFIG).read_bytes()
    config = json.loads(entries[CONFIG])
    require(config["required"] and config["server"] == ["ShockPendantResidualMixin"] and "mixins" not in config
            and "client" not in config, "Mixin must stay server-only")
    staged = work / ARTIFACT
    write_zip(staged, entries)
    return entries, staged


def verify_compiled(artifact, work):
    def code(name):
        return tool("javap", "-p", "-c", "-v", "-classpath", artifact, name, cwd=work)

    mixin = code("dev.atmx.shockresidual.mixin.ShockPendantResidualMixin")
    header = mixin.rsplit("RuntimeInvisibleAnnotations:", 1)[1]
    require(f'targets=["{TARGET}"]' in header and "remap=false" in header, "Mixin class target changed")
    require(mixin.count("WrapOperation") >= 2 and mixin.count("require=1") == 2 and mixin.count("allow=1") == 2
            and "LivingIncomingDamageEvent;setAmount(F)V" in mixin
            and "LivingIncomingDamageEvent;setCanceled(Z)V" in mixin, "Mixin injection points changed")
    forbidden = ("setHealth", "hurt:", "addEffect", "getChunk", "setBlock", "addFreshEntity", "kill:", "discard:")
    for name in ("ShockAttribution", "ShockResidualHook", "mixin.ShockPendantResidualMixin"):
        text = code("dev.atmx.shockresidual." + name)
        require(not any(word in text for word in forbidden), f"{name} scope widened")
    hook = code("dev.atmx.shockresidual.ShockResidualHook")
    require("SinkingResistance.representable:(DFF)D" in hook and "DamageTypeTags.IS_PROJECTILE" in hook,
            "Residual floor or projectile tag missing")
    print("PASS compiled scope: one Shock Pendant handler, two wrapped calls, shared floor, no other world effects")


def run_fixture(work, artifact):
    fixture = work / "fixture"
    fixture.mkdir()
    tool("javac", "--release", "21", "-encoding", "UTF-8", "-classpath", artifact, "-d", fixture,
         SOURCE / "fixture/ShockAttributionFixture.java", cwd=work)
    output = tool("java", "-classpath", os.pathsep.join([str(fixture), str(artifact)]), "ShockAttributionFixture",
                  cwd=work).strip()
    require(output == "PASS 11 ShockAttribution cases", output)
    print(output)
    return output


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="build-", dir=OUT) as temporary:
        work = Path(temporary).resolve()
        version, companions = verify_selection(work)
        verify_native(work, companions)
        cp = classpath(work, companions)
        first, second = work / "a", work / "b"
        first.mkdir()
        second.mkdir()
        entries, staged = compile_once(first, cp)
        _, again = compile_once(second, cp)
        payload = staged.read_bytes()
        require(payload == again.read_bytes(), "Two clean builds differ")
        verify_compiled(staged, work)
        fixture = run_fixture(work, staged)
        target = OUT / ARTIFACT
        if target.exists():
            require(target.read_bytes() == payload, f"Existing {ARTIFACT} differs; keep it and bump the version")
        else:
            target.write_bytes(payload)
    receipt = {
        "requirements": ["GEAR-02", "COMBAT-03"],
        "acceptance_tests": ["T-GEAR-02"],
        "mod_id": MOD,
        "release_version": VERSION,
        "artifact": ARTIFACT,
        "artifact_sha256": sha256(payload).hexdigest(),
        "reproducible": "two clean builds byte-identical",
        "members": {name: sha256(data).hexdigest() for name, data in sorted(entries.items())},
        "source_sha256": {path.relative_to(SOURCE).as_posix(): digest(path)
                          for path in sorted(SOURCE.rglob("*")) if path.is_file() and "__pycache__" not in path.parts},
        "baseline_candidate": {"version": version, "server_sha256": CANDIDATE_SHA},
        "providers_sha256": PROVIDERS,
        "companions_sha256": COMPANIONS,
        "mixin_targets": [TARGET + ".onLivingIncomingDamage -> setAmount(F)V WrapOperation",
                          TARGET + ".onLivingIncomingDamage -> setCanceled(Z)V WrapOperation"],
        "native_seams": "PASSED",
        "compiled_scope": "PASSED",
        "server_only": True,
        "fixture": fixture,
        "runtime": "NOT RUN (live-game testing hold)",
    }
    (OUT / RECEIPT).write_text(json.dumps(receipt, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"PASS {ARTIFACT} {receipt['artifact_sha256']}")


if __name__ == "__main__":
    build()
