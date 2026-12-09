"""Build and statically verify the Advanced Ignis Crucible (atmxignisadvanced 0.1.0) without running Minecraft.

Steps:
1. Check the Integrated.215 server ZIP, its release lock and the pinned Cataclysm, lionfishapi and project JARs.
2. Check the native Cataclysm 3.33 Ignis seams: public PHASE_3 / NO_ANIMATION animations, the native one-third
   third-phase start in tick(), the PHASE_3 animation committing boss phase 2, and the paid rematch origin marker
   written by atmxignisrematch 0.1.3.1.
3. Compile against pinned platform and provider JARs, package deterministically twice and compare bytes.
4. Check the compiled scope (no mixins, no spawn, damage, loot, health, attribute or chunk calls).
5. Compile and run the plain-JVM CrucibleRule fixture.
6. Write a JSON receipt to testing/claude-lead216-boss-rematch/.

Usage: py -3.13 -B development/experiments/claude-lead216-boss-rematch/build.py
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

OUT = ROOT / "testing/claude-lead216-boss-rematch"
VERSION = "0.1.0.1"
ARTIFACT = f"atmx-ignis-advanced-crucible-{VERSION}.jar"
RECEIPT = f"ignis-advanced-crucible-{VERSION}.json"
MOD = "atmxignisadvanced"
META = "META-INF/neoforge.mods.toml"
NAMESPACE = "dev/atmx/ignisadvanced/"
CLASSES = {NAMESPACE + "IgnisCrucible.class", NAMESPACE + "CrucibleRule.class"}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")

CANDIDATE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.215/ATM10-Expanded-Server.zip"
CANDIDATE_SHA = "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
CATACLYSM = "L_Ender's Cataclysm 1.21.1-3.33.jar"
PROVIDERS = {
    CATACLYSM: "371956d0c2e3b56729ee93b955e936875d210e372fe734cdb74326d89ef79875",
    "lionfishapi-3.1.jar": "aeebf0692650afbbc78259c0d4e3d5b7edf037707e8ae5d56045066d83a19cf6",
}
# Project companions inside the Integrated.215 server overlay.
# atmxignisrematch 0.1.3.1 as packaged in Integrated.215; its class files must equal the 0.1.3.2 successor.
OLD_REMATCH = ("overlay/mods/atmx-paid-ignis-rematch-0.1.3.1.jar",
               "4e754a3515810dab2a53c73909f65597ef5cb894bc2d28a394398fdb0d625696")
# Integrated.217 Spider chain successor (metadata only: atmxspawnadmission [0.4.2]).
REMATCH_JAR = ROOT / "testing/claude-lead216-spider-chain/consumers/atmx-paid-ignis-rematch-0.1.3.2.jar"
REMATCH_SHA = "02b5289267f674a46ff250fe123ebb9590a773fa75fc8d649dc0c795dd777d7b"
COMPANIONS = {
    "overlay/mods/atmx-creature-mastery-0.1.0.jar":
        "e9f9c0196034e67ce3295288e77b4d64724cafc6071cbf07c0e800cc8724f450",
    "overlay/mods/atmx-star-fabrication-0.1.0.jar":
        "f837f65872b55d7d5dfc36b7eae9118a14c9f00f680a79de100cf1484d5a0939",
    "overlay/mods/atmx-progression-provenance-0.1.0.jar":
        "2b210fcc05bae4a8e92f1931bc691198efbafbe90cbe750bedd3dcfb5e2732e0",
}
REMATCH = "atmx-paid-ignis-rematch-0.1.3.2.jar"
LIBRARIES = ROOT / "testing/release-server-0.1.0-dev.integrated.21/libraries"
NEO = LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar"
PLATFORM = {
    NEO: "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    NEO.with_name("neoforge-21.1.266-server.jar"): "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar":
        "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
    LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-extra.jar":
        "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd",
    LIBRARIES / "com/mojang/brigadier/1.3.10/brigadier-1.3.10.jar":
        "c8ee4136e474ac7723ca2b432ec8d1a2bc88ef7d1ec57c314ba9e33cdc83dd75",
    LIBRARIES / "com/mojang/datafixerupper/8.0.16/datafixerupper-8.0.16.jar":
        "ffc138bc2596c291781b0d5e211ccac51f0f2345f27fc2742f335cedf7e2870d",
    LIBRARIES / "com/mojang/logging/1.2.7/logging-1.2.7.jar":
        "3dc3190204bac5f4184d8405bfe1f724f73a6a15a0d3f36ec7f69e6872c1a76c",
    LIBRARIES / "net/neoforged/bus/8.0.5/bus-8.0.5.jar":
        "705e24f37752809499a5cd0c7dd31eaabf3d933c5d3b2060168e94e9ef62593a",
    LIBRARIES / "net/neoforged/fancymodloader/loader/4.0.45/loader-4.0.45.jar":
        "8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4",
    LIBRARIES / "net/neoforged/mergetool/2.0.0/mergetool-2.0.0-api.jar":
        "0260881294d8b218afe3d673f084d3745a55c28b35205d07d5e62d7f22202a00",
    LIBRARIES / "org/slf4j/slf4j-api/2.0.9/slf4j-api-2.0.9.jar":
        "0818930dc8d7debb403204611691da58e49d42c50b6ffcfdce02dadb7c3c2b6c",
}
IGNIS = "com.github.L_Ender.cataclysm.entity.AnimationMonster.BossMonsters.Ignis_Entity"
ORIGIN = b"atmx_paid_ignis_rematch_origin_v1"
ARMED = b"atmx_ignis_advanced_rematch_v1"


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


def verify_selection(work):
    require(digest(CANDIDATE) == CANDIDATE_SHA, "Integrated.215 server ZIP differs")
    with ZipFile(CANDIDATE) as archive:
        lock = json.loads(archive.read("release-lock.json"))
        overlay = {name: archive.read(name) for name in archive.namelist() if name.endswith(".jar")}
    baseline = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    for name, pin in PROVIDERS.items():
        require(baseline.get(name) == pin, f"Integrated.215 does not lock {name} at the pinned hash")
        require(digest(MODS / name) == pin, f"Local provider differs: {name}")
    companions = {}
    for member, pin in COMPANIONS.items():
        require(member in overlay and sha256(overlay[member]).hexdigest() == pin, f"Companion differs: {member}")
        path = work / Path(member).name
        path.write_bytes(overlay[member])
        companions[member] = path
    require(digest(REMATCH_JAR) == REMATCH_SHA, "Ignis rematch 0.1.3.2 JAR differs")
    require(sha256(overlay[OLD_REMATCH[0]]).hexdigest() == OLD_REMATCH[1], "Packaged Ignis rematch 0.1.3.1 differs")
    with ZipFile(io.BytesIO(overlay[OLD_REMATCH[0]])) as old, ZipFile(REMATCH_JAR) as new:
        old_classes = {m: old.read(m) for m in old.namelist() if m.endswith(".class")}
        new_classes = {m: new.read(m) for m in new.namelist() if m.endswith(".class")}
    require(old_classes and old_classes == new_classes, "Ignis rematch 0.1.3.2 class files differ from 0.1.3.1")
    companions[REMATCH] = work / REMATCH
    companions[REMATCH].write_bytes(REMATCH_JAR.read_bytes())
    require(not any(name.endswith(ARTIFACT) for name in overlay), "Artifact already present in the candidate")
    toml = "\n".join(ZipFile(io.BytesIO(data)).read(META).decode("utf-8", "replace")
                     for data in overlay.values() if META in ZipFile(io.BytesIO(data)).namelist())
    require(f'modId="{MOD}"' not in toml, f"{MOD} is already packaged")
    for name, data in overlay.items():
        with ZipFile(io.BytesIO(data)) as jar:
            require(not any(ARMED in jar.read(member) for member in jar.namelist() if member.endswith(".class")),
                    f"{name} already uses the advanced marker")
    for path, pin in PLATFORM.items():
        require(digest(path) == pin, f"Platform JAR differs: {path.name}")
    print(f"PASS selection {lock['version']}: providers, companions and platform pinned; {MOD} not yet packaged")
    return lock["version"], companions


def verify_native(work, companions):
    cataclysm = MODS / CATACLYSM

    def code(jar, name, verbose=False):
        return tool("javap", "-p", "-c", *(["-v"] if verbose else []), "-classpath", jar, name, cwd=work)

    ignis = code(cataclysm, IGNIS)
    for signature in ("public static final com.github.L_Ender.lionfishapi.server.animation.Animation PHASE_3;",
                      "public static final com.github.L_Ender.lionfishapi.server.animation.Animation PHASE_2;",
                      "public int getBossPhase();", "public int getShieldDurability();",
                      "public boolean getIsShieldBreak();", "public void tick();"):
        require(signature in ignis, f"Ignis signature changed: {signature}")
    tick = section(ignis, "public void tick();")
    # Native order: shield break, then phase 2 at 2/3 (phase < 1), then phase 3 at 1/3 (phase < 2).
    shield = tick.index("Field BREAK_THE_SHIELD:")
    second = re.search(r"getHealth:\(\)F\n.*aload_0\n.*getMaxHealth:\(\)F\n.*fconst_2\n.*fmul\n.*float 3\.0f\n.*fdiv\n"
                       r".*fcmpg\n.*ifgt.*\n.*aload_0\n.*getBossPhase:\(\)I\n.*iconst_1\n.*if_icmpge.*\n.*aload_0\n"
                       r".*Field PHASE_2:.*\n.*setAnimation:", tick)
    third = re.search(r"getHealth:\(\)F\n.*aload_0\n.*getMaxHealth:\(\)F\n.*fconst_1\n.*fmul\n.*float 3\.0f\n.*fdiv\n"
                      r".*fcmpg\n.*ifgt.*\n.*aload_0\n.*getBossPhase:\(\)I\n.*iconst_2\n.*if_icmpge.*\n.*aload_0\n"
                      r".*Field PHASE_3:.*\n.*setAnimation:", tick)
    require(second and third and shield < second.start() < third.start(),
            "Native Ignis phase transition order or thresholds changed")
    require(len(re.findall(r"Field PHASE_3:.*\n.*setAnimation:", ignis)) == 1,
            "Another native path now starts PHASE_3; re-check the advanced start")
    ai_step = section(ignis, "public void aiStep();")
    require(re.search(r"getAnimation:.*\n.*Field PHASE_3:.*\n.*if_acmpne.*\n(?:.*\n){0,40}?.*getAnimationTick:\(\)I\n"
                      r".*bipush\s+58\n.*if_icmpne.*\n.*aload_0\n.*iconst_2\n.*setBossPhase:\(I\)V", ai_step),
            "Native PHASE_3 animation no longer commits boss phase 2 at tick 58")
    hurt = section(ignis, "public boolean hurt(net.minecraft.world.damagesource.DamageSource, float);")
    require("float 3.0f" in hurt and "getBossPhase:()I" in hurt, "Native phase damage gate changed")
    neo = tool("javap", "-classpath", NEO, "net.neoforged.neoforge.event.tick.EntityTickEvent$Pre", cwd=work)
    require("class net.neoforged.neoforge.event.tick.EntityTickEvent$Pre" in neo, "EntityTickEvent.Pre changed")

    with ZipFile(companions[REMATCH]) as jar:
        rematch = jar.read("dev/atmx/ignisrematch/IgnisRematch.class")
        meta = jar.read(META).decode()
    require(ORIGIN in rematch and all(key in rematch for key in (b"attempt", b"owner", b"dimension", b"version")),
            "Paid rematch origin marker changed")
    require('modId="atmxignisrematch"' in meta and re.search(r'modId="atmxignisrematch"\s*\nversion="0\.1\.3\.2"', meta), "Paid rematch metadata changed")
    origin = code(companions[REMATCH], "dev.atmx.ignisrematch.IgnisRematch")
    # The published boss takes the attempt UUID, then receives the origin tag (owner, team, attempt, dimension).
    require(re.search(r"Ignis_Entity\.setUUID:.*\n(?:.*\n){0,2}.*Ignis_Entity\.getPersistentData:.*\n"
                      r".*String atmx_paid_ignis_rematch_origin_v1\n.*\n.*Method paymentTag:", origin)
            and b"minecraft:the_nether" in rematch,
            "Paid rematch no longer stamps its published boss with the attempt UUID and origin tag")
    mastery = code(companions["overlay/mods/atmx-creature-mastery-0.1.0.jar"], "dev.atmx.creaturemastery.IgnisMastery")
    require("public static boolean hasPersonalIgnisMastery(net.minecraft.server.level.ServerPlayer);" in mastery,
            "Creature mastery API changed")
    star = code(companions["overlay/mods/atmx-star-fabrication-0.1.0.jar"],
                "dev.atmx.starfabrication.FirstStarFabrication")
    require("public static boolean hasFabricated(net.minecraft.server.level.ServerLevel);" in star,
            "First Star API changed")
    print("PASS native Cataclysm 3.33 Ignis seams, paid rematch origin, mastery and First Star APIs")


def classpath(companions):
    jars = [MODS / name for name in PROVIDERS] + list(PLATFORM) + list(companions.values())
    return os.pathsep.join(path.as_posix() for path in jars)


def compile_once(work, cp):
    classes = work / "classes"
    classes.mkdir()
    sources = sorted(SOURCE.glob("*.java"))
    tool("javac", "--release", "21", "-proc:none", "-encoding", "UTF-8", "-Xlint:-options", "-classpath", cp,
         "-d", classes, *sources, cwd=work)
    entries = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
    require(set(entries) == CLASSES, f"Compiled entries differ: {sorted(set(entries) ^ CLASSES)}")
    entries[META] = (SOURCE / "neoforge.mods.toml").read_bytes()
    staged = work / ARTIFACT
    write_zip(staged, entries)
    return entries, staged


def verify_compiled(artifact, work):
    def code(name):
        return tool("javap", "-p", "-c", "-v", "-classpath", artifact, name, cwd=work)

    crucible = code("dev.atmx.ignisadvanced.IgnisCrucible")
    rule = code("dev.atmx.ignisadvanced.CrucibleRule")
    forbidden = ("addFreshEntity", "spawn", "setHealth", "hurt:", "getAttribute", "addItem", "LivingDrops",
                 "getChunk", "addRegionTicket", "setBlock", "LootTable", "setBossPhase", "Mixin", "discard:", "kill:")
    for text in (crucible, rule):
        require(not any(word in text for word in forbidden), "Compiled scope widened")
    require("Ignis_Entity.PHASE_3:" in crucible and "setAnimation:" in crucible
            and "Ignis_Entity.NO_ANIMATION:" in crucible and "EntityTickEvent$Pre" in crucible
            and "hasPersonalIgnisMastery:" in crucible and "hasFabricated:" in crucible,
            "Advanced start or gates missing")
    plain = tool("javap", "-p", "-c", "-classpath", artifact, "dev.atmx.ignisadvanced.IgnisCrucible", cwd=work)
    require(plain.count("setAnimation:") == 1 and "Ignis_Entity.PHASE_2:" not in plain,
            "Only one native PHASE_3 animation call is allowed")
    require("float 0.5f" in rule, "Advanced threshold changed")
    print("PASS compiled scope: one native PHASE_3 start, no mixin, spawn, damage, health, loot or chunk calls")


def run_fixture(work, artifact):
    fixture = work / "fixture"
    fixture.mkdir()
    tool("javac", "--release", "21", "-encoding", "UTF-8", "-classpath", artifact, "-d", fixture,
         SOURCE / "fixture/CrucibleRuleFixture.java", cwd=work)
    output = tool("java", "-classpath", os.pathsep.join([str(fixture), str(artifact)]), "CrucibleRuleFixture",
                  cwd=work).strip()
    require(output == "PASS 16 CrucibleRule cases", output)
    print(output)
    return output


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="build-", dir=OUT) as temporary:
        work = Path(temporary).resolve()
        version, companions = verify_selection(work)
        verify_native(work, companions)
        cp = classpath(companions)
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
        "requirements": ["BOSS-01", "BOSS-02", "PHIL-04"],
        "acceptance_tests": ["T-BOSS-01"],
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
        "companions_sha256": {**COMPANIONS, REMATCH_JAR.relative_to(ROOT).as_posix(): REMATCH_SHA},
        "rematch_class_files": "0.1.3.2 identical to packaged 0.1.3.1",
        "native_seams": "PASSED",
        "compiled_scope": "PASSED",
        "mixins": "NONE",
        "server_only": True,
        "fixture": fixture,
        "runtime": "NOT RUN (live-game testing hold)",
    }
    (OUT / RECEIPT).write_text(json.dumps(receipt, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"PASS {ARTIFACT} {receipt['artifact_sha256']}")


if __name__ == "__main__":
    build()
