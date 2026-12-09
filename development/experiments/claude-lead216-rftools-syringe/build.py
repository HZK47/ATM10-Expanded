"""Build and statically verify the RFTools syringe and spawner boss guard (atmxrftoolsbossguard 0.1.0)
without running Minecraft.

Steps:
1. Check the Integrated.215 server ZIP and its release lock pin the exact RFTools Utility, McJtyLib and
   RFTools Base JARs used here, and that no other packaged JAR names a class targeted here.
2. Check the native RFTools Utility 1.21-7.0.13 seams with javap: the syringe fill path in SyringeItem, the
   spawner mob reads in SpawnerTileEntity, the boss spawner recipes that make the gap real, the NeoForge
   attack hook that calls Item.onLeftClickEntity and the NeoForge #c:bosses tag.
3. Compile the guard against pinned platform JARs, package it deterministically and check the archive.
4. Compile and run the detached plain-JVM BossRule fixture.
5. Write a JSON receipt to testing/claude-lead216-rftools-syringe/.

Usage: py -3.13 -B development/experiments/claude-lead216-rftools-syringe/build.py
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

OUT = ROOT / "testing/claude-lead216-rftools-syringe"
ARTIFACT = "atmx-rftools-boss-guard-0.1.0.jar"
RECEIPT = "rftools-boss-guard-0.1.0.json"
MOD = "atmxrftoolsbossguard"
CONFIG = f"{MOD}.mixins.json"
META = "META-INF/neoforge.mods.toml"
NAMESPACE = "dev/atmx/rftoolsbossguard/"
MIXINS = ["SpawnerBossMixin", "SyringeBossMixin"]
CLASSES = {NAMESPACE + "BossGuard.class", NAMESPACE + "BossRule.class",
           *(NAMESPACE + "mixin/" + name + ".class" for name in MIXINS)}
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")

CANDIDATE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.215/ATM10-Expanded-Server.zip"
CANDIDATE_SHA = "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6"
SYRINGE = "mcjty.rftoolsutility.modules.spawner.items.SyringeItem"
SPAWNER = "mcjty.rftoolsutility.modules.spawner.blocks.SpawnerTileEntity"
TARGETS = (SYRINGE, SPAWNER)
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
UTILITY = "rftoolsutility-1.21-7.0.13.jar"
PROVIDERS = {
    UTILITY: "2efc3224137184b5ed9d9c1ad448b9edb724dfb6f23950ce95051e32793b0c77",
    "mcjtylib-1.21-9.0.22.jar": "f4b66e52844599eca0e3647ad674ccd7adb753af9f2cbc1c06ec884e8339d060",
    "rftoolsbase-1.21-6.0.11.jar": "5195ba530e6cf9ba61c9954a3297679e6d29aa1b6182e27ae14ea43463dd4b00",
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
BOSS_RECIPES = {"minecraft:wither", "minecraft:ender_dragon"}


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
    """Classes outside RFTools Utility itself that name a class this component mixes into."""
    needles = [re.compile(re.escape(target.replace(".", "/").encode()) + rb"(?![\w$])") for target in TARGETS]
    hits = []
    for name, data in jars:
        for label, member, payload in nested_classes(name, data):
            if not member.startswith("mcjty/rftoolsutility/") and any(needle.search(payload) for needle in needles):
                hits.append(label)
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
    upstream = ((path.name, path.read_bytes()) for path in sorted(MODS.glob("*.jar")) if path.name != UTILITY)
    hits = foreign_target_references([*upstream, *overlay.items()])
    require(not hits, f"Another JAR already names a target class: {hits}")
    for path, pin in PLATFORM.items():
        require(digest(path) == pin, f"Platform JAR differs: {path.name}")
    print(f"PASS selection {lock['version']}: providers pinned, no other JAR names SyringeItem or "
          f"SpawnerTileEntity in {len(baseline)} baseline or {len(overlay)} overlay JARs")
    return lock["version"]


def verify_native(work):
    utility = MODS / UTILITY

    def code(name, jar=utility):
        return tool("javap", "-p", "-c", "-classpath", jar, name, cwd=work)

    syringe = code(SYRINGE)
    require(syringe.count("Method findSelectedMobId:") == 1, "findSelectedMobId has a new caller")
    require(re.search(r"private net\.minecraft\.resources\.ResourceLocation findSelectedMobId\(net\.minecraft\.world\.entity\.Entity\);",
                      syringe), "findSelectedMobId signature changed")
    click = section(syringe, "public boolean onLeftClickEntity(")
    fill = re.search(r"Method findSelectedMobId:.*\n\s+\d+: astore\s+(\d+)\n\s+\d+: aload\s+\1\n\s+\d+: ifnull\s+(\d+)", click)
    require(fill, "onLeftClickEntity no longer skips on a null mob id")
    require(re.search(rf"\n\s+{fill.group(2)}: aload_0\n\s+\d+: aload_1\n\s+\d+: aload_2\n\s+\d+: aload_3\n"
                      r"\s+\d+: invokespecial .*BaseItem\.onLeftClickEntity:", click),
            "The null-id branch no longer jumps straight to the super call")
    require(click.count("ItemStack.set:") == 1 and click.index("Method findSelectedMobId:") < click.index("ItemStack.set:"),
            "onLeftClickEntity writes the syringe before reading the mob id")
    require("Entity.getType:" in section(syringe, "private net.minecraft.resources.ResourceLocation findSelectedMobId("),
            "findSelectedMobId no longer reads the entity type")

    spawner = code(SPAWNER)
    syringe_mob = "Method mcjty/rftoolsutility/modules/spawner/data/SyringeData.mob:"
    spawner_mob = "Method mcjty/rftoolsutility/modules/spawner/data/SpawnerData.mob:"
    test = section(spawner, "private void testSyringe(")
    require(test.count(syringe_mob) == 1 and re.search(
        r"SyringeData\.mob:.*\n\s+\d+: astore\s+(\d+)\n\s+\d+: aload\s+\1\n\s+\d+: ifnonnull\s+\d+\n\s+\d+: aload_0\n"
        r"\s+\d+: invokevirtual .*Method clearMatter:\(\)V\n\s+\d+: return", test),
            "testSyringe no longer clears and stops on a null syringe mob")
    require(test.index("SpawnerData.withMob:") < test.index(syringe_mob), "testSyringe no longer resets the mob first")
    tick = section(spawner, "protected void tickServer(")
    require(tick.count(spawner_mob) == 1 and re.search(
        r"SpawnerData\.mob:.*\n\s+\d+: astore_2\n\s+\d+: aload_2\n\s+\d+: ifnonnull\s+\d+\n\s+\d+: return", tick),
            "tickServer no longer returns on a null mob")
    require(tick.index(spawner_mob) < tick.index("Method getMobData:") < tick.index("Tools.getEntity:")
            < tick.index("Level.addFreshEntity:"), "tickServer spawn order changed")
    matter = section(spawner, "public boolean addMatter(")
    require(matter.count(spawner_mob) == 1 and re.search(
        r"SpawnerData\.mob:.*\n\s+\d+: astore\s+(\d+)\n\s+\d+: aload\s+\1\n\s+\d+: ifnonnull\s+\d+\n\s+\d+: iconst_0\n\s+\d+: ireturn",
        matter), "addMatter no longer refuses matter for a null mob")
    require(matter.index(spawner_mob) < matter.index("Method getMobData:"), "addMatter order changed")
    for name, text in ((SYRINGE, syringe), (SPAWNER, spawner)):
        require("Tags$EntityTypes" not in text and "BOSSES" not in text and "TagKey" not in text,
                f"{name} now checks a tag; re-review whether this guard is needed")

    with ZipFile(utility) as archive:
        recipes = {json.loads(archive.read(member)).get("entity") for member in archive.namelist()
                   if member.startswith("data/rftoolsutility/recipe/") and member.endswith(".json")
                   and b'"rftoolsutility:spawner"' in archive.read(member)}
    require(BOSS_RECIPES <= recipes, "RFTools no longer ships Wither and Ender Dragon spawner recipes")

    hooks = section(tool("javap", "-p", "-c", "-classpath", NEO, "net.neoforged.neoforge.common.CommonHooks", cwd=work),
                    "public static boolean onPlayerAttackTarget(")
    require("Item.onLeftClickEntity:" in hooks, "NeoForge no longer calls Item.onLeftClickEntity on attack")
    with ZipFile(NEO) as archive:
        bosses = {value if isinstance(value, str) else value["id"]
                  for value in json.loads(archive.read("data/c/tags/entity_type/bosses.json"))["values"]}
    require(BOSS_RECIPES <= bosses, "NeoForge #c:bosses no longer holds the Wither and Ender Dragon")
    print(f"PASS native RFTools Utility 1.21-7.0.13 syringe and spawner seams; {len(recipes)} spawner recipes "
          f"include {sorted(BOSS_RECIPES)}; NeoForge #c:bosses holds them")
    return sorted(recipes & bosses)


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

    guard = code("dev.atmx.rftoolsbossguard.BossGuard")
    require(all(word in guard for word in ("Tags$EntityTypes.BOSSES", "EntityType.is:", "EntityType.byString:",
                                            "BossRule.refuses")), "BossGuard no longer reads #c:bosses through BossRule")
    forbidden = ("ItemStack.set:", "setData:", "addFreshEntity", "setBlock", "destroyBlock", "hurt:", "discard:",
                 "clearMatter", "withMob:", "withLevel:")
    expected = {
        "SyringeBossMixin": ("SyringeItem;", ("findSelectedMobId(Lnet/minecraft/world/entity/Entity;)",
                                              "onLeftClickEntity(", "cancellable=true", 'value="HEAD"',
                                              "sendAllDataToRemote")),
        "SpawnerBossMixin": ("SpawnerTileEntity;", ("testSyringe()V", "tickServer()V", "addMatter(", "WrapOperation",
                                                    "allow=1", "SyringeData;mob()", "SpawnerData;mob()")),
    }
    for name in ("BossGuard", "BossRule", *("mixin." + mixin for mixin in MIXINS)):
        text = code("dev.atmx.rftoolsbossguard." + name)
        require(not any(word in text for word in forbidden), f"{name} writes the world, the stack or the spawner")
    for mixin, (target, words) in expected.items():
        text = code("dev.atmx.rftoolsbossguard.mixin." + mixin)
        header = text.rsplit("RuntimeInvisibleAnnotations:", 1)[1]
        require(target in header and "targets=" not in header and "remap=false" in header
                and header.count("class L") == 1 and all(word in text for word in words) and "require=1" in text,
                f"{mixin} targets changed")
    print("PASS compiled scope: tag reads and inventory resync only, no stack, spawner or world writes")


def run_fixture(work, artifact):
    fixture = work / "fixture"
    fixture.mkdir()
    tool("javac", "--release", "21", "-encoding", "UTF-8", "-classpath", artifact, "-d", fixture,
         SOURCE / "fixture/BossRuleFixture.java", cwd=work)
    output = tool("java", "-classpath", os.pathsep.join([str(fixture), str(artifact)]), "BossRuleFixture", cwd=work)
    require(output.strip() == "PASS 11 BossRule cases", output)
    print(output.strip())
    return output.strip()


def build():
    version = verify_selection()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="build-", dir=OUT) as temporary:
        work = Path(temporary).resolve()
        spawnable_bosses = verify_native(work)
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
        "requirements": ["BIO-05"],
        "acceptance_tests": ["T-BIO-01", "T-BIO-02", "T-BIO-03", "T-BIO-04", "T-BIO-05"],
        "mod_id": MOD,
        "release_version": "0.1.0",
        "artifact": ARTIFACT,
        "artifact_sha256": sha256(payload).hexdigest(),
        "members": {name: sha256(data).hexdigest() for name, data in sorted(entries.items())},
        "source_sha256": {path.relative_to(SOURCE).as_posix(): digest(path)
                          for path in sorted(SOURCE.rglob("*")) if path.is_file() and "__pycache__" not in path.parts},
        "baseline_candidate": {"version": version, "server_sha256": CANDIDATE_SHA},
        "providers_sha256": PROVIDERS,
        "mixin_targets": [SYRINGE + ".findSelectedMobId(Entity)ResourceLocation HEAD cancellable",
                          SYRINGE + ".onLeftClickEntity(ItemStack,Player,Entity)Z HEAD (resync only)",
                          SPAWNER + ".testSyringe -> SyringeData.mob() WrapOperation",
                          SPAWNER + ".tickServer -> SpawnerData.mob() WrapOperation",
                          SPAWNER + ".addMatter(ItemStack,I,F)Z -> SpawnerData.mob() WrapOperation"],
        "spawner_recipe_bosses_in_neoforge_tag": spawnable_bosses,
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
