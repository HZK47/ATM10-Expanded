"""Build and statically verify the Roller Skate residual (atmxskateresidual 0.1.0) without running Minecraft.

Steps:
1. Check the four Integrated.215 server ZIPs (receipt archive_sha256) and their release locks pin the exact
   Relics JAR used here, that the component is not yet packaged, and that no packaged or upstream JAR outside
   Relics names the targeted handler class.
2. Check the native Relics 0.12.11 Roller Skate damage seam: one setNewDamage, written from the original hit
   minus the summed skating resistance, with the 0.99988 resistance target and a 100-tick duration cap.
3. Compile the companion against pinned platform JARs, package it deterministically and check the archive.
4. Compile and run the plain-JVM floor fixture.
5. Write a JSON receipt to testing/claude-lead216-combat03/.

Usage: py -3.13 -B development/experiments/claude-lead216-combat03/build.py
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

OUT = ROOT / "testing/claude-lead216-combat03"
VERSION = "0.1.0"
ARTIFACT = f"atmx-roller-skate-residual-{VERSION}.jar"
RECEIPT = f"roller-skate-residual-{VERSION}.json"
MOD = "atmxskateresidual"
CONFIG = f"{MOD}.mixins.json"
META = "META-INF/neoforge.mods.toml"
LANG = "assets/relics/lang/en_us.json"
LANG_KEY = "relics.description.roller_skate.ability.skating.rank_modifier.resistance"
NAMESPACE = "dev/atmx/skateresidual/"
MIXINS = ["RollerSkateResidualMixin"]
CLASSES = {NAMESPACE + "RollerSkateFloor.class", NAMESPACE + "RollerSkateResidual.class",
           *(NAMESPACE + "mixin/" + name + ".class" for name in MIXINS)}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")

PACKAGES = ROOT / "testing/packaged-candidates"
CANDIDATES = {
    "0.1.0-dev.integrated.215": "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6",
    "0.1.0-dev.integrated.215-mobility.1": "3ffbb3141e683381266838d7e6ec80b402e6659253f42f584c6689e9a2347e35",
    "0.1.0-dev.integrated.215-skyfall.1": "02524ef6c7be3fe79a0bcf6247955541636909936dfbbe226e1707061f23a3a7",
    "0.1.0-dev.integrated.215-stellar.1": "28422626d75715f5cfbf6ea1168cb1622053438435dc75c379a04e66dbf7ef8f",
}
SKATE = "it.hurts.sskirillss.relics.items.relics.feet.RollerSkateItem"
TARGET = SKATE + "$Events"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
RELICS = "relics-1.21.1-0.12.11.jar"
PROVIDERS = {RELICS: "74cd000a5f3c9a97ad3a1a02820ec1813fed0b2b75aedf770e1b11dd909f5c0a"}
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
FIXTURE_OUTPUT = "PASS 20015 Roller Skate floor cases"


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
    """Classes or Mixin configs outside Relics itself that name the targeted handler class."""
    needles = [re.compile(re.escape(form) + rb"(?![\w$])")
               for form in (TARGET.encode(), TARGET.replace(".", "/").encode())]
    hits = []
    for name, data in jars:
        for label, member, payload in nested_classes(name, data):
            if not member.startswith("it/hurts/sskirillss/relics/") and any(n.search(payload) for n in needles):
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
    require(not hits, f"Another JAR already names the Roller Skate handler: {hits}")
    for path, pin in PLATFORM.items():
        require(digest(path) == pin, f"Platform JAR differs: {path.name}")
    print(f"PASS selection: {len(CANDIDATES)} Integrated.215 server packages lock {RELICS}; no other JAR among "
          f"{len(upstream)} upstream and {len(overlays)} packaged JARs names {TARGET}")
    return sorted(CANDIDATES)


def verify_native(work):
    relics = MODS / RELICS
    events = tool("javap", "-p", "-c", "-classpath", relics, TARGET, cwd=work)
    handler = section(events, "public static void onLivingDamage(net.neoforged.neoforge.event.entity.living."
                              "LivingDamageEvent$Pre);")
    write = "LivingDamageEvent$Pre.setNewDamage:(F)V"
    require(events.count(write) == 1 and handler.count(write) == 1, "Roller Skate no longer has one damage write")
    for marker in ("LivingDamageEvent$Pre.getOriginalDamage:", 'String skating', 'String resistance',
                   "RollerSkateItem.getDuration:", "RollerSkateItem.getMaxDuration:", "java/lang/Math.max:(DD)D"):
        require(marker in handler, f"Roller Skate handler lost {marker}")
    order = [handler.index(marker) for marker in ("LivingDamageEvent$Pre.getOriginalDamage:",
                                                   "AbilityStatData.getValue:", "java/lang/Math.max:(DD)D", write)]
    require(order == sorted(order), "Roller Skate reduction order changed")
    require("LivingDamageEvent$Pre.getNewDamage:" not in handler,
            "Roller Skate now reads the reduced amount; re-review the floor basis")
    require(not re.search(r"(?:DamageTypes|DamageTypeTags)\.", handler) and "getSource:" not in handler,
            "Roller Skate now filters damage sources; re-review the qualifying predicate")

    item = tool("javap", "-p", "-c", "-classpath", relics, SKATE, cwd=work)
    require(re.search(r"String resistance\n.*AbilityStatTemplate\.builder.*\n.*double 0\.1d\n.*double 0\.25d\n"
                      r".*initialValue.*\n(?:.*\n){0,3}?.*double 0\.99988d\n.*targetValue", item),
            "Roller Skate resistance range changed")
    require(re.search(r"rankModifier.*\n(?:.*\n)?.*iconst_3\n.*String resistance", item) or
            re.search(r"iconst_3\n.*String resistance\n.*rankModifier", item), "Resistance rank unlock changed")
    maximum = section(item, "public int getMaxDuration();")
    require("bipush        100" in maximum, "Roller Skate duration cap changed")
    tick = item[item.index("Method getDuration:(Lnet/minecraft/world/item/ItemStack;)I\n"):]
    require(all(word in tick for word in ("isSprinting:", "onGround:", "isInLiquid:", "isFallFlying:")),
            "Roller Skate charge condition changed")
    print("PASS native Relics 0.12.11 Roller Skate seam: one setNewDamage from the original hit, resistance target "
          "0.99988, 100-tick charge while sprinting on ground")
    return handler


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
    lang = json.loads((SOURCE / "lang/en_us.json").read_text(encoding="utf-8"))
    require(set(lang) == {LANG_KEY} and "%3$s%%" in lang[LANG_KEY] and "one tenth" in lang[LANG_KEY],
            "Tooltip must replace only the Roller Skate resistance line and keep its value placeholder")
    entries[LANG] = (SOURCE / "lang/en_us.json").read_text(encoding="utf-8").encode()
    with ZipFile(MODS / RELICS) as relics:
        native = json.loads(relics.read(LANG))
    require(LANG_KEY in native and "%3$s%%" in native[LANG_KEY], "Native Roller Skate resistance text changed")
    config = json.loads(entries[CONFIG])
    require(config["required"] and config["mixins"] == MIXINS and "server" not in config and "client" not in config,
            "Mixins must stay common and complete")
    return entries


def verify_compiled(artifact, work):
    def code(name):
        return tool("javap", "-p", "-v", "-classpath", artifact, name, cwd=work)

    mixin = code("dev.atmx.skateresidual.mixin.RollerSkateResidualMixin")
    header = mixin.rsplit("RuntimeInvisibleAnnotations:", 1)[1]
    require(f'targets=["{TARGET}"]' in header and "remap=false" in header, "Mixin class target changed")
    require(mixin.count("WrapOperation") >= 1 and "LivingDamageEvent$Pre;setNewDamage(F)V" in mixin
            and "allow=1" in mixin and "require=1" in mixin, "Mixin injection point changed")
    forbidden = ("setBlock", "destroyBlock", "getChunk", "addRegionTicket", "hurt:", "setHealth", "setCanceled",
                 "ItemStack.set:", "addExperience", "putfield")
    for name in ("RollerSkateFloor", "RollerSkateResidual", "mixin.RollerSkateResidualMixin"):
        text = code("dev.atmx.skateresidual." + name)
        require(not any(word in text for word in forbidden), f"{name} mutates state beyond the one damage value")
    residual = code("dev.atmx.skateresidual.RollerSkateResidual")
    require(all(word in residual for word in ("LivingDamageEvent$Pre.getNewDamage:", "getOriginalDamage:",
                                               "DamageTypeTags.IS_FALL", "DamageTypeTags.IS_PROJECTILE",
                                               "RollerSkateFloor.residual:")),
            "Residual hook lost its basis or qualifying rule")
    print("PASS compiled scope: one wrapped damage write, no saved data, experience, world or entity writes")


def run_fixture(work, artifact):
    fixture = work / "fixture"
    fixture.mkdir()
    tool("javac", "--release", "21", "-encoding", "UTF-8", "-classpath", artifact, "-d", fixture,
         SOURCE / "fixture/SkateFloorFixture.java", cwd=work)
    output = tool("java", "-classpath", os.pathsep.join([str(fixture), str(artifact)]), "SkateFloorFixture", cwd=work)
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
        "mixin_targets": [TARGET + ".onLivingDamage(LivingDamageEvent$Pre)V -> setNewDamage(F)V WrapOperation"],
        "side": "both",
        "native_seam": "PASSED",
        "compiled_scope": "PASSED",
        "fixture": fixture,
        "runtime": "NOT RUN (live-game testing hold)",
    }
    (OUT / RECEIPT).write_text(json.dumps(receipt, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"PASS {ARTIFACT} {receipt['artifact_sha256']}")


if __name__ == "__main__":
    build()
