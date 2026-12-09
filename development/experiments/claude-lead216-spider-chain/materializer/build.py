"""Materializer 0.1.11: add the paid Spider route to the exact 0.1.10 (Zombie + Skeleton) materializer.

Run: py -3.13 -B development/experiments/claude-lead216-spider-chain/materializer/build.py
Offline javac against the pinned 0.1.9 inputs, authority 0.4.2 and the Spider outcome bridge.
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
PROD_DIR = EXP / "hnn-skeleton-materialization/production"
PROD = run_path(str(PROD_DIR / "build.py"))
EDITS, TOOLS, need, execute, args, java = (PROD[k] for k in ("EDITS", "TOOLS", "need", "execute", "args", "java"))
once = EDITS["once"]
OUT = ROOT / "testing/claude-lead216-spider-chain/materializer"
ARTIFACT = "atmx-hnn-zombie-materializer-0.1.11.jar"
META, PKG = PROD["META"], PROD["PKG"]
PARENT_SHA = "9233b6c1a2a8d009" # prefix check below; full hash read from the 215 lock
PRIOR_AUTH = ROOT / "testing/hnn-skeleton-authority-build/atmx-physical-spawn-admission-0.4.1.jar"
PRIOR_AUTH_SHA = "90a199523c6eadc5a9d6a64032d32ba73fb28d7992c7fa998b4decd08016fc68"
AUTH = ROOT / "testing/claude-lead216-spider-chain/authority/atmx-physical-spawn-admission-0.4.2.jar"
AUTH_SHA = "a678f0899ddaab4dfff7065877eaabf520fb0f35f4336b13f3a536805b51009c"
BRIDGE = json.loads((HERE / "bridge.json").read_text(encoding="utf-8"))
VARIANTS = ("", "-mobility-1", "-skyfall-1", "-stellar-1")


def digest(raw):
    return sha256(raw).hexdigest()


def parent_from_215():
    blobs, archives = set(), {}
    for variant in VARIANTS:
        receipt = json.loads((ROOT / f"reference/audits/integrated-development-candidate-215{variant}.json").read_bytes())
        package = ROOT / receipt["archive_directory"]
        for name, sha in receipt["archive_sha256"].items():
            need(digest((package / name).read_bytes()) == sha, "Exact 215 archive " + name + variant)
        with ZipFile(package / "ATM10-Expanded-Server.zip") as server:
            lock = json.loads(server.read("release-lock.json"))
            row, = [r for r in lock["additions"] if r["mod_id"] == "atmxhnnmaterializer"]
            need(row["release_version"] == "0.1.10" and row["sha256"].startswith(PARENT_SHA), "Exact 0.1.10")
            blob = server.read("overlay/mods/" + row["filename"])
            need(digest(blob) == row["sha256"], "Bundled 0.1.10 bytes")
            blobs.add(blob)
        archives[receipt["version"]] = receipt["archive_sha256"]
    need(len(blobs) == 1, "Same 0.1.10 in every variant")
    return blobs.pop(), archives


def spider_sources():
    text = {name: after for name, (_, after) in EDITS["all_sources"]().items()}
    core = text["ProductionMaterialization.java"]
    core = once(core, '''            .then(manualCommands("skeleton", HnnOrdinarySpecies.SKELETON))''',
        '''            .then(manualCommands("skeleton", HnnOrdinarySpecies.SKELETON))
            .then(manualCommands("spider", HnnOrdinarySpecies.SPIDER))''')
    core = once(core, '''                UUID other = selectedAttempt(marker, species.other());
                if (other != null) {
                    Receipt current = new AttemptJournal(world, pos, other, species.other()).read();
                    if (current == null || !current.phase().terminal()) {
                        return failure(source, "Finish or retire the other model's attempt at this chamber first.");
                    }
                }''', '''                for (HnnOrdinarySpecies another : species.others()) {
                    UUID other = selectedAttempt(marker, another);
                    if (other != null) {
                        Receipt current = new AttemptJournal(world, pos, other, another).read();
                        if (current == null || !current.phase().terminal()) {
                            return failure(source, "Finish or retire the other model's attempt at this chamber first.");
                        }
                    }
                }''')
    core = once(core, '''            mob.finalizeSpawn(level, difficulty, MobSpawnType.MOB_SUMMONED, null);
        }''', '''            mob.finalizeSpawn(level, difficulty, MobSpawnType.MOB_SUMMONED, null);
            if (!species.withoutUnpaidPassengers(mob)) return null;
        }''')
    text["ProductionMaterialization.java"] = core
    return text


def audit(candidate, work):
    inspect, method, ordered = (TOOLS[key] for key in ("inspect_jar", "method", "in_order"))
    species = inspect(candidate, PKG + "HnnOrdinarySpecies", work)
    for call in ("SpawnAdmission.reserveZombie:", "SpawnAdmission.reserveSkeleton:", "SpawnAdmission.reserveSpider:"):
        need(call in method(species, "reserve"), "Typed public permit " + call)
    need("SpawnAdmission.matchesMaterializedSpider:" in method(species, "matches")
         and "DefectiveSpider.mark:" in method(species, "markDefective")
         and "DefectiveSpider.hasMatchingMark:" in method(species, "matchesDefective")
         and "SpiderOutcome.tierOf:" in method(species, "paidTier")
         and "NaturalSpiderDiscovery.hasPersonalDiscovery:" in method(species, "discovered")
         and "SpiderOutcome.withoutUnpaidRider:" in method(species, "withoutUnpaidPassengers"), "Spider route calls the bridge")
    launch = inspect(candidate, PKG + "ProductionMaterialization", work)
    ordered(method(launch, "prepareMob"), "finalizeSpawn:", "withoutUnpaidPassengers:")
    need("invoke" not in species.lower().replace("invokestatic", "").replace("invokevirtual", "").replace("invokespecial", "")
         .replace("invokeinterface", "").replace("invokedynamic", ""), "No Mixin invoker on authority members")


def main():
    need(OUT.resolve() == OUT, "Use the isolated lead216 output")
    OUT.mkdir(parents=True, exist_ok=True)
    parent, archives = parent_from_215()
    bridge = ROOT / BRIDGE["path"]
    need(digest(bridge.read_bytes()) == BRIDGE["sha256"], "Exact Spider bridge")
    need(digest(AUTH.read_bytes()) == AUTH_SHA and digest(PRIOR_AUTH.read_bytes()) == PRIOR_AUTH_SHA, "Exact authorities")
    with TemporaryDirectory(prefix="spider-materializer-", dir=OUT) as folder:
        work = Path(folder)
        files, _ = PROD["pinned_profiles"](work)
        native = {n: TOOLS["RETURN"]["pin"](PROD["SUPPORT"].RUNTIME / "mods" / n, s) for n, s in PROD["SUPPORT"].MODS.items()}
        _, _, _, _, local, _, _ = TOOLS["BASE"]["dependencies"]()
        runtime = TOOLS["RETURN"]
        resources = tuple(runtime["pin"](runtime["RUNTIME"] / n, s) for n, s in runtime["ANALYSIS_LIBS"].items())
        cp = [*files.values(), *native.values(), *local, *resources]
        old_authority = files[PROD["AUTH"]["OLD"]]
        rest = [p for p in cp if p != old_authority]
        compiler = PROD["PREVIOUS"]["PREVIOUS"]["compile_into"]
        additions = [PROD_DIR / n for n in ("DefectiveSkeleton.java", "DefectiveSpeciesMixin.java", "ManagedSkeletonFreeze.java")]
        with ZipFile(BytesIO(parent)) as jar:
            parent_members = {n: jar.read(n) for n in jar.namelist()}
        # 1. The 0.1.9 sources still reproduce every 0.1.10 class byte for byte.
        base_dir = work / "base"
        base_dir.mkdir()
        base_sources = []
        for name, (_, after) in EDITS["all_sources"]().items():
            path = base_dir / name
            path.write_text(after, encoding="utf-8", newline="\n")
            base_sources.append(path)
        baseline = compiler(work, "baseline", [PRIOR_AUTH, *rest], [*base_sources, PROD_DIR / "HnnOrdinarySpecies.java", *additions])
        for cls in baseline.rglob("*.class"):
            need(parent_members.get(cls.relative_to(baseline).as_posix()) == cls.read_bytes(), "0.1.10 class reproduces " + cls.name)
        # 2. The Spider route.
        new_cp = [AUTH, bridge, *rest]
        mod_dir = work / "modified"
        mod_dir.mkdir()
        sources = []
        for name, contents in spider_sources().items():
            path = mod_dir / name
            path.write_text(contents, encoding="utf-8", newline="\n")
            sources.append(path)
        generated = compiler(work, "classes", new_cp, [*sources, HERE / "HnnOrdinarySpecies.java", *additions])
        compiled = {p.relative_to(generated).as_posix(): p.read_bytes() for p in generated.rglob("*.class")}
        changed = sorted(n for n, raw in compiled.items() if parent_members.get(n) != raw)
        entries = parent_members | {n: compiled[n] for n in changed}
        meta = once(parent_members[META].decode(), 'version="0.1.10"', 'version="0.1.11"')
        meta = once(meta, 'modId="atmxspawnadmission"\ntype="required"\nversionRange="[0.4.1]"',
                    'modId="atmxspawnadmission"\ntype="required"\nversionRange="[0.4.2]"')
        anchor = '[[dependencies.atmxhnnmaterializer]]\nmodId="atmxdzombie"'
        meta = once(meta, anchor, '[[dependencies.atmxhnnmaterializer]]\nmodId="atmxdspider"\ntype="required"\nversionRange="['
                    + BRIDGE["version"] + ']"\nordering="AFTER"\nside="SERVER"\n\n' + anchor)
        entries[META] = meta.encode()
        candidate = work / ARTIFACT
        EDITS["SAVED"]["write_jar"](candidate, entries)
        payload = candidate.read_bytes()
        with ZipFile(BytesIO(payload)) as jar:
            need(jar.testzip() is None and {n: jar.read(n) for n in jar.namelist()} == entries, "Exact successor readback")
        audit(candidate, work)
        defective, = [files[n] for n in files if n.startswith("atmx-defective-zombie-")]
        PROD["native_audit"](candidate, defective, work)  # the 0.1.9 Zombie/Skeleton order checks still hold
        prior = EDITS["PARENT"]
        fixtures = compiler(work, "fixtures", [candidate, *new_cp],
            [PROD_DIR / "SkeletonProductionReadback.java", HERE / "SpiderProductionReadback.java",
             prior / "industrial-production-runs/ZombieRunFixture.java", prior / "saved-production-debit/SavedProductionDebitFixture.java"])
        fixture_cp = os.pathsep.join(p.as_posix() for p in (fixtures, candidate, *new_cp))
        proof = []
        for main_class in ("SkeletonProductionReadback", "SpiderProductionReadback"):
            directory = work / ("proof-" + main_class)
            directory.mkdir()
            readback = execute(java, args(work / (main_class + ".args"), ("-Xmx256m", "-classpath", fixture_cp,
                PKG + main_class, directory.as_posix())), work=work)
            proof += [line for line in readback.splitlines() if line.startswith("PASS ")]
        need(len(proof) == 4, "Existing Zombie/Skeleton witnesses and the Spider witness pass: " + repr(proof))
    report = {"requirements": ["BIO-02", "BIO-03"], "artifact": ARTIFACT, "artifact_sha256": digest(payload), "side": "server",
              "mod_id": "atmxhnnmaterializer", "version": "0.1.11", "prior_version": "0.1.10", "prior_sha256": digest(parent),
              "integrated_215_archives": archives, "authority_sha256": AUTH_SHA, "spider_bridge": BRIDGE,
              "fixtures": proof, "changed_members": sorted([*changed, META]),
              "source_sha256": {p.name: digest(p.read_bytes()) for p in sorted(HERE.iterdir()) if p.is_file()},
              "minecraft_launched": False}
    for name, raw in ((ARTIFACT, payload), ("verification.json", (json.dumps(report, sort_keys=True, indent=2) + "\n").encode())):
        path = OUT / name
        if path.exists():
            need(path.read_bytes() == raw, "Existing version differs " + name)
        else:
            with path.open("xb") as stream:
                stream.write(raw)
        print(name, digest(raw))
    print(*proof, sep="\n")


if __name__ == "__main__":
    main()
