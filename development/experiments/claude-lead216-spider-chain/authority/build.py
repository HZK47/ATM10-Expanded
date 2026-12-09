"""Spawn authority 0.4.2: add the supported public HNN Spider permit API to the exact 0.4.1 authority.

Run from the workspace root: py -3.13 -B development/experiments/claude-lead216-spider-chain/authority/build.py
Offline javac against the same pinned inputs as 0.4.1. Output: testing/claude-lead216-spider-chain/authority/.
"""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
EXP = ROOT / "development/experiments"
OUT = ROOT / "testing/claude-lead216-spider-chain/authority"
OUTPUT = "atmx-physical-spawn-admission-0.4.2.jar"
PRIOR = ROOT / "testing/hnn-skeleton-authority-build/atmx-physical-spawn-admission-0.4.1.jar"
PRIOR_SHA = "90a199523c6eadc5a9d6a64032d32ba73fb28d7992c7fa998b4decd08016fc68"
PRIOR_BUILD = EXP / "hnn-skeleton-materialization/authority"
PREV = run_path(str(PRIOR_BUILD / "build.py"))
BASE, TOOLS = PREV["BASE"], PREV["TOOLS"]
need, java, execute, args = (TOOLS[key] for key in ("require", "java", "execute", "args"))
once = BASE["SAVED"]["once"]
META, CONFIG = PREV["META"], PREV["CONFIG"]
PACKAGES = ROOT / "testing/packaged-candidates"
RECEIPTS = ROOT / "reference/audits"
VARIANTS = ("", "-mobility-1", "-skyfall-1", "-stellar-1")


def digest(raw):
    return sha256(raw).hexdigest()


def basis_215():
    """The 0.4.1 JAR must be the exact one bundled in all four Integrated.215 server archives."""
    seen = {}
    for variant in VARIANTS:
        receipt = json.loads((RECEIPTS / f"integrated-development-candidate-215{variant}.json").read_bytes())
        package = ROOT / receipt["archive_directory"]
        for name, sha in receipt["archive_sha256"].items():
            need(digest((package / name).read_bytes()) == sha, "Exact Integrated.215 archive " + name + variant)
        with ZipFile(package / "ATM10-Expanded-Server.zip") as server:
            lock = json.loads(server.read("release-lock.json"))
            row, = [r for r in lock["additions"] if r["mod_id"] == "atmxspawnadmission"]
            need(row["release_version"] == "0.4.1" and row["sha256"] == PRIOR_SHA, "Exact 0.4.1 in " + receipt["version"])
            need(digest(server.read("overlay/mods/" + row["filename"])) == PRIOR_SHA, "Bundled 0.4.1 bytes")
        seen[receipt["version"]] = receipt["archive_sha256"]
    return seen


def spider_sources():
    text = PREV["edited_sources"]()
    core = text["SpawnAdmission.java"]
    core = once(core, "import net.minecraft.world.entity.monster.Skeleton;",
                "import net.minecraft.world.entity.monster.Skeleton;\nimport net.minecraft.world.entity.monster.Spider;")
    core = once(core, "    private static MaterializationPermit reserveHnn(", '''    /** Supported public Spider permit; the same checks and counters as the Zombie and Skeleton permits. */
    public static MaterializationPermit reserveSpider(ServerPlayer owner, BlockEntity chamber,
                                                       UUID attempt, UUID team, Spider spider) {
        if (spider == null || spider.getClass() != Spider.class || !spider.isAlive() || spider.isVehicle()
                || spider.isPassenger() || owner == null
                || !NaturalSpiderDiscovery.isConnectedSurvival(owner, owner.serverLevel())) {
            return null;
        }
        return reserveHnn(owner, chamber, attempt, team, spider, EntityType.SPIDER, NaturalSpiderDiscovery::hasPersonalDiscovery);
    }

    private static MaterializationPermit reserveHnn(''')
    core = once(core, "    static boolean matchesHnnOrigin(", '''    public static boolean isManagedHnnSpider(Entity entity) {
        if (!(entity instanceof Spider spider) || spider.getClass() != Spider.class
                || spider.getType() != EntityType.SPIDER || !(spider.level() instanceof ServerLevel)) {
            return false;
        }
        var root = spider.getPersistentData();
        return root.contains(PROVENANCE, Tag.TAG_COMPOUND) && "HNN".equals(root.getCompound(PROVENANCE).getString("kind"));
    }

    /** Returns true only for the original native tracked Spider and its exact version-one paid origin. */
    public static boolean matchesMaterializedSpider(Entity entity, UUID attempt, UUID owner, UUID team, long position) {
        return isManagedHnnSpider(entity) && attempt != null && entity.getUUID().equals(attempt)
            && entity.level() instanceof ServerLevel level && level.getServer().isSameThread()
            && level.getEntity(attempt) == entity && matchesHnnOrigin(entity.getPersistentData(), attempt, owner, team,
                position, level.dimension().location().toString());
    }

    static boolean matchesHnnOrigin(''')
    core = once(core, "        NaturalSkeletonDiscovery.forget(event.getEntity());",
        "        NaturalSkeletonDiscovery.forget(event.getEntity());\n        NaturalSpiderDiscovery.forget(event.getEntity());")
    core = once(core, "        NaturalSkeletonDiscovery.clear();",
        "        NaturalSkeletonDiscovery.clear();\n        NaturalSpiderDiscovery.clear();")
    for name, event, indent in (("NaturalZombieSpawnMixin.java", "observeNaturalInsertion(mob);", "            "),
                                ("NaturalZombieDeathMixin.java", "committedDeath((LivingEntity) (Object) this, damage);", "        ")):
        source = once(text[name], "import dev.atmx.spawnadmission.NaturalSkeletonDiscovery;",
            "import dev.atmx.spawnadmission.NaturalSkeletonDiscovery;\nimport dev.atmx.spawnadmission.NaturalSpiderDiscovery;")
        source = once(source, indent + "NaturalSkeletonDiscovery." + event,
            indent + "NaturalSkeletonDiscovery." + event + "\n" + indent + "NaturalSpiderDiscovery." + event)
        text[name] = source
    text["SpawnAdmission.java"] = core
    return text


def verify_spider_abi(new, work):
    code, method, ordered = (TOOLS[key] for key in ("inspect_jar", "method", "in_order"))
    added = code(new, "dev.atmx.spawnadmission.SpawnAdmission", work)
    ordered(method(added, "reserveSpider"), "Spider.isAlive:", "isConnectedSurvival:", "EntityType.SPIDER:", "reserveHnn:")
    ordered(method(added, "matchesMaterializedSpider"), "isManagedHnnSpider:", "isSameThread:", "ServerLevel.getEntity:",
            "matchesHnnOrigin:")
    discovery = code(new, "dev.atmx.spawnadmission.NaturalSpiderDiscovery", work)
    ordered(method(discovery, "observeNaturalInsertion"), "EntityType.SPIDER:", "Level.OVERWORLD:", "isSameThread:",
            "ServerLevel.getEntity:", "hasManagedOrigin:", "Set.add:")
    ordered(method(discovery, "committedDeath"), "Set.remove:", "hasManagedOrigin:", "getDirectEntity:", "getEntity:",
            "DamageTypes.PLAYER_ATTACK:", "isConnectedSurvival:", "DiscoveryRecords.recordPlayerWitness:")
    for target, callback in (("NaturalZombieSpawnMixin", "observeNaturalInsertion"), ("NaturalZombieDeathMixin", "committedDeath")):
        mixin = code(new, "dev.atmx.spawnadmission.mixin." + target, work)
        ordered(mixin, "NaturalZombieDiscovery." + callback + ":", "NaturalSkeletonDiscovery." + callback + ":",
                "NaturalSpiderDiscovery." + callback + ":")


def main():
    need(OUT.resolve() == OUT, "Use the isolated lead216 output")
    OUT.mkdir(parents=True, exist_ok=True)
    basis = basis_215()
    prior = PRIOR.read_bytes()
    need(digest(prior) == PRIOR_SHA, "Exact 0.4.1 input")
    with TemporaryDirectory(prefix="spider-authority-", dir=OUT) as folder:
        work = Path(folder)
        project, cp, _ = PREV["exact_inputs"](work)
        sources = []
        for name, contents in spider_sources().items():
            path = work / name
            path.write_text(contents, encoding="utf-8", newline="\n")
            sources.append(path)
        sources.extend(PRIOR_BUILD / name for name in ("NaturalSkeletonDiscovery.java", "ManagedSkeletonConversionMixin.java"))
        sources.append(HERE / "NaturalSpiderDiscovery.java")
        classes = BASE["PREVIOUS"]["compile_into"](work, "classes", cp, sources)
        with ZipFile(BytesIO(prior)) as original:
            base_members = {name: original.read(name) for name in original.namelist()}
        compiled = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
        changed = sorted(n for n, raw in compiled.items() if base_members.get(n) != raw)
        allowed = {"dev/atmx/spawnadmission/SpawnAdmission.class", "dev/atmx/spawnadmission/NaturalSpiderDiscovery.class",
                   "dev/atmx/spawnadmission/mixin/NaturalZombieSpawnMixin.class",
                   "dev/atmx/spawnadmission/mixin/NaturalZombieDeathMixin.class"}
        inner = {n for n in changed if n.startswith("dev/atmx/spawnadmission/SpawnAdmission$")}
        need(set(changed) - inner <= allowed and "dev/atmx/spawnadmission/NaturalSpiderDiscovery.class" in changed,
             "Only the Spider edit changes classes: " + ", ".join(changed))
        overrides = {n: compiled[n] for n in changed}
        overrides[META] = once(base_members[META].decode(), 'version="0.4.1"', 'version="0.4.2"').encode()
        all_members = base_members | overrides
        payload = TOOLS["SOURCE"]["RETIRE"]["PRESS"]["WRITE"](all_members)
        new = work / OUTPUT
        new.write_bytes(payload)
        with ZipFile(BytesIO(payload)) as archive:
            need(archive.testzip() is None and {name: archive.read(name) for name in archive.namelist()} == all_members,
                 "Exact authority contents")
        need(json.loads(all_members[CONFIG]) == json.loads(base_members[CONFIG]), "Mixin config unchanged")
        old_jar = work / "prior-0.4.1.jar"
        old_jar.write_bytes(prior)
        PREV["verify_abi"](old_jar, new, work)  # every 0.4.1 public static method still links
        for name in sorted(inner):  # only line-number tables move; bytecode and members must be identical
            cls = name.removesuffix(".class").replace("/", ".")
            need(TOOLS["inspect_jar"](old_jar, cls, work) == TOOLS["inspect_jar"](new, cls, work), "Inner class code " + cls)
        verify_spider_abi(new, work)
        witnesses = []
        for fixture in (PRIOR_BUILD / "SkeletonAuthorityReadback.java", HERE / "SpiderAuthorityReadback.java"):
            out = BASE["PREVIOUS"]["compile_into"](work, "fixture-" + fixture.stem, [new, *cp], [fixture])
            fixture_cp = os.pathsep.join(path.as_posix() for path in (out, new, *cp))
            readback = execute(java, args(work / (fixture.stem + ".args"), ("-Xmx256m", "-classpath", fixture_cp,
                "dev.atmx.spawnadmission." + fixture.stem)), work=work)
            witness, = [line for line in readback.splitlines() if line.startswith("PASS ")]
            witnesses.append(witness)
    receipt = {"requirements": ["BIO-02", "BIO-03"], "artifact": OUTPUT, "artifact_sha256": digest(payload),
               "authority_version": "0.4.2", "prior_version": "0.4.1", "prior_sha256": PRIOR_SHA,
               "integrated_215_archives": basis, "fixtures": witnesses, "changed_members": sorted(overrides),
               "source_sha256": {path.name: digest(path.read_bytes()) for path in sorted(HERE.iterdir()) if path.is_file()},
               "minecraft_launched": False}
    for name, raw in ((OUTPUT, payload), ("verification.json", (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())):
        path = OUT / name
        if path.exists():
            need(path.read_bytes() == raw, "Versioned output changed " + name)
        else:
            with path.open("xb") as stream:
                stream.write(raw)
        print(name, digest(raw))
    for witness in witnesses:
        print(witness)


if __name__ == "__main__":
    main()
