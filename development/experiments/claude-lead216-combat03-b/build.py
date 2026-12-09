"""Build and statically verify the Antidote Vessel and Steadfast Spikes residual (atmxrelicfloorb 0.1.0)
without running Minecraft.

Steps:
1. Check the four Integrated.216 server ZIPs (receipt archive_sha256) and their release locks pin the exact
   Relics and Reliquified Artifacts JARs, that the component is not yet packaged, and that no upstream or packaged
   JAR outside Reliquified Artifacts names either targeted handler class.
2. Check both native seams: one LivingIncomingDamageEvent.setAmount per handler class, derived from the exposed
   amount and a clamped relic stat, with the pinned stat templates.
3. Compile against pinned platform JARs, package deterministically and check the archive scope.
4. Compile and run the plain-JVM floor fixture.
5. Write a JSON receipt to testing/claude-lead216-combat03/antidote-spikes/.

Usage: py -3.13 -B development/experiments/claude-lead216-combat03-b/build.py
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

OUT = ROOT / "testing/claude-lead216-combat03/antidote-spikes"
VERSION = "0.1.0"
ARTIFACT = f"atmx-antidote-spikes-residual-{VERSION}.jar"
RECEIPT = f"antidote-spikes-residual-{VERSION}.json"
MOD = "atmxrelicfloorb"
CONFIG = f"{MOD}.mixins.json"
META = "META-INF/neoforge.mods.toml"
NAMESPACE = "dev/atmx/relicfloorb/"
MIXINS = ["RelicReductionFloorMixin"]
CLASSES = {NAMESPACE + "RelicFloor.class", NAMESPACE + "RelicFloorHook.class",
           *(NAMESPACE + "mixin/" + name + ".class" for name in MIXINS)}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")

PACKAGES = ROOT / "testing/packaged-candidates"
CANDIDATES = {
    "0.1.0-dev.integrated.216": "95918769aba3dea84458a404c3c7cd24fbebafbbcd949f1732e9a3a83029b31a",
    "0.1.0-dev.integrated.216-mobility.1": "e90a02f9569e3524e6f0f1cdb083ce766383dde7548910c5f8def8cf99c72055",
    "0.1.0-dev.integrated.216-skyfall.1": "be0add2a728f42931f9ec6a3ac330437eb4ff181b910f126f311f564047eaa35",
    "0.1.0-dev.integrated.216-stellar.1": "ba621914c70023f7d16d25adfd09a3267f4d5adf300727596d225125bece9d27",
}
ITEMS = "it.hurts.shatterbyte.reliquified_artifacts.items."
ANTIDOTE = ITEMS + "charm.AntidoteVesselItem"
SPIKES = ITEMS + "feet.SteadfastSpikesItem"
TARGETS = {"antidote_vessel": ANTIDOTE + "$CommonEvents", "steadfast_spikes": SPIKES + "$SteadfastSpikesEvent"}
HANDLER = ("public static void onLivingIncomingDamage(net.neoforged.neoforge.event.entity.living."
           "LivingIncomingDamageEvent);")
WRITE = "LivingIncomingDamageEvent.setAmount:(F)V"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
RELICS = "relics-1.21.1-0.12.11.jar"
RA = "reliquified_artifacts-1.21.1-1.0.9.jar"
PROVIDERS = {
    RELICS: "74cd000a5f3c9a97ad3a1a02820ec1813fed0b2b75aedf770e1b11dd909f5c0a",
    RA: "b074e7bbb010b1030f4def909548ccca1b43bec82584e2cc03e29e6baa6040d6",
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
    LIBRARIES / "net/neoforged/bus/8.0.5/bus-8.0.5.jar":
        "705e24f37752809499a5cd0c7dd31eaabf3d933c5d3b2060168e94e9ef62593a",
    LIBRARIES / "net/fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/sponge-mixin-0.16.4+mixin.0.8.7.jar":
        "921a2ca066d82d15d2939efd5eb22754e308db74b1e4277130a76625c3638dfd",
}
MIXIN_EXTRAS = ("META-INF/jarjar/mixinextras-neoforge-0.5.5.jar",
                "f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf")
FIXTURE_OUTPUT = "PASS 20018 relic floor cases"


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
    """Classes or Mixin configs outside Reliquified Artifacts that name a targeted handler class."""
    needles = [re.compile(re.escape(form) + rb"(?![\w$])")
               for target in TARGETS.values() for form in (target.encode(), target.replace(".", "/").encode())]
    hits = []
    for name, data in jars:
        for label, member, payload in nested_classes(name, data):
            if not member.startswith("it/hurts/shatterbyte/reliquified_artifacts/") and any(
                    n.search(payload) for n in needles):
                hits.append(label)
    return hits


def verify_selection():
    overlays = {}
    for version, pin in CANDIDATES.items():
        server = PACKAGES / version / "ATM10-Expanded-Server.zip"
        require(digest(server) == pin, f"{version} server ZIP differs from its receipt")
        with ZipFile(server) as archive:
            lock = json.loads(archive.read("release-lock.json"))
            for name in archive.namelist():
                if name.endswith(".jar"):
                    overlays[f"{version}/{name}"] = archive.read(name)
        require(lock["version"] == version, f"{version} lock names {lock['version']}")
        baseline = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
        for name, jar_pin in PROVIDERS.items():
            require(baseline.get(name) == jar_pin, f"{version} does not lock {name} at the pinned hash")
        require(not any(row["mod_id"] == MOD for row in lock["additions"]), f"{MOD} is already packaged in {version}")
    for name, jar_pin in PROVIDERS.items():
        require(digest(MODS / name) == jar_pin, f"Local provider differs: {name}")
    upstream = [(path.name, path.read_bytes()) for path in sorted(MODS.glob("*.jar"))]
    hits = foreign_target_references([*upstream, *overlays.items()])
    require(not hits, f"Another JAR already names a targeted handler: {hits}")
    for path, pin in PLATFORM.items():
        require(digest(path) == pin, f"Platform JAR differs: {path.name}")
    print(f"PASS selection: {len(CANDIDATES)} Integrated.216 server packages lock {RELICS} and {RA}; no other JAR "
          f"among {len(upstream)} upstream and {len(overlays)} packaged JARs names either handler")
    return sorted(CANDIDATES)


def stat_template(item, stat, low, high, target):
    pattern = (rf"String {stat}\n.*AbilityStatTemplate\.builder.*\n.*double {re.escape(low)}d\n"
               rf".*double {re.escape(high)}d\n.*initialValue.*\n(?:.*\n){{0,3}}?.*double {re.escape(target)}d\n"
               rf".*targetValue")
    require(re.search(pattern, item), f"{stat} template changed")


def verify_native(work):
    ra = MODS / RA

    def code(name):
        return tool("javap", "-p", "-c", "-classpath", ra, name, cwd=work)

    handlers = {}
    for role, target in TARGETS.items():
        events = code(target)
        handler = section(events, HANDLER)
        require(events.count(WRITE) == 1 and handler.count(WRITE) == 1, f"{role} no longer has one damage write")
        require("LivingIncomingDamageEvent.setCanceled:" not in handler, f"{role} now cancels the hit")
        require("getOriginalAmount" not in handler and "getSource:" not in handler
                and not re.search(r"(?:DamageTypes|DamageTypeTags)\.", handler),
                f"{role} now filters sources or reads the original amount; re-review the predicate")
        require(handler.index("LivingIncomingDamageEvent.getAmount:") < handler.index(WRITE), f"{role} write order")
        handlers[role] = handler
    antidote = handlers["antidote_vessel"]
    require(all(word in antidote for word in ("countNegativeEffects:", "String resilience",
                                               "String resistance_per_effect", "java/lang/Math.min:(DD)D")),
            "Antidote Vessel reduction changed")
    spikes = handlers["steadfast_spikes"]
    require(all(word in spikes for word in ("isWallSliding:", "String damage_resistance", "java/lang/Math.min:(DD)D")),
            "Steadfast Spikes reduction changed")
    stat_template(code(ANTIDOTE), "resistance_per_effect", "0.025", "0.05", "0.10005")
    stat_template(code(SPIKES), "damage_resistance", "0.15", "0.35", "1.00048")
    print("PASS native Reliquified Artifacts 1.0.9 seams: one setAmount each; Antidote Vessel 0.10005 per harmful "
          "effect clamped to 1, Steadfast Spikes 1.00048 clamped to 1 while wall-sliding")


def classpath(work):
    jars = list(PLATFORM)
    with ZipFile(NEO) as loader:
        data = loader.read(MIXIN_EXTRAS[0])
    require(sha256(data).hexdigest() == MIXIN_EXTRAS[1], "NeoForge MixinExtras differs")
    extras = work / Path(MIXIN_EXTRAS[0]).name
    extras.write_bytes(data)
    jars.append(extras)
    return os.pathsep.join(path.as_posix() for path in jars)


def compile_companion(work, cp):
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
    require(config["required"] and config["mixins"] == MIXINS and "server" not in config and "client" not in config,
            "Mixins must stay common and complete")
    return entries


def verify_compiled(artifact, work):
    def code(name):
        return tool("javap", "-p", "-v", "-classpath", artifact, name, cwd=work)

    mixin = code("dev.atmx.relicfloorb.mixin.RelicReductionFloorMixin")
    header = mixin.rsplit("RuntimeInvisibleAnnotations:", 1)[1]
    expected = "targets=[" + ",".join(f'"{target}"' for target in TARGETS.values()) + "]"
    require(expected in header and "remap=false" in header, "Mixin class targets changed")
    require("LivingIncomingDamageEvent;setAmount(F)V" in mixin and "allow=1" in mixin and "require=1" in mixin,
            "Mixin injection point changed")
    forbidden = ("setBlock", "destroyBlock", "getChunk", "addRegionTicket", "hurt:", "setHealth", "setCanceled",
                 "ItemStack.set:", "addExperience", "putfield", "removeEffect", "addEffect")
    for name in ("RelicFloor", "RelicFloorHook", "mixin.RelicReductionFloorMixin"):
        text = code("dev.atmx.relicfloorb." + name)
        require(not any(word in text for word in forbidden), f"{name} mutates state beyond the one damage value")
    hook = code("dev.atmx.relicfloorb.RelicFloorHook")
    require(all(word in hook for word in ("LivingIncomingDamageEvent.getAmount:", "getOriginalAmount:", "isCanceled:",
                                           "isClientSide:", "DamageTypeTags.IS_FALL", "DamageTypeTags.IS_PROJECTILE",
                                           "RelicFloor.residual:")),
            "Hook lost its basis, side check or qualifying rule")
    print("PASS compiled scope: one wrapped damage write per handler, no saved data, experience, effect or world writes")


def run_fixture(work, artifact):
    fixture = work / "fixture"
    fixture.mkdir()
    tool("javac", "--release", "21", "-encoding", "UTF-8", "-classpath", artifact, "-d", fixture,
         SOURCE / "fixture/RelicFloorFixture.java", cwd=work)
    output = tool("java", "-classpath", os.pathsep.join([str(fixture), str(artifact)]), "RelicFloorFixture", cwd=work)
    require(output.strip() == FIXTURE_OUTPUT, output)
    print(output.strip())
    return output.strip()


def build():
    versions = verify_selection()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="build-", dir=OUT) as temporary:
        work = Path(temporary).resolve()
        verify_native(work)
        entries = compile_companion(work, classpath(work))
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
        "requirements": ["COMBAT-03", "GEAR-02", "PHIL-03"],
        "mod_id": MOD,
        "release_version": VERSION,
        "artifact": ARTIFACT,
        "artifact_sha256": sha256(payload).hexdigest(),
        "members": {name: sha256(data).hexdigest() for name, data in sorted(entries.items())},
        "source_sha256": {path.relative_to(SOURCE).as_posix(): digest(path)
                          for path in sorted(SOURCE.rglob("*")) if path.is_file() and "__pycache__" not in path.parts},
        "baseline_candidates": {version: CANDIDATES[version] for version in versions},
        "providers_sha256": PROVIDERS,
        "mixin_targets": [target + ".onLivingIncomingDamage(LivingIncomingDamageEvent)V -> setAmount(F)V WrapOperation"
                          for target in TARGETS.values()],
        "side": "both",
        "native_seams": "PASSED",
        "compiled_scope": "PASSED",
        "fixture": fixture,
        "runtime": "NOT RUN (live-game testing hold)",
    }
    (OUT / RECEIPT).write_text(json.dumps(receipt, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"PASS {ARTIFACT} {receipt['artifact_sha256']}")


if __name__ == "__main__":
    build()
