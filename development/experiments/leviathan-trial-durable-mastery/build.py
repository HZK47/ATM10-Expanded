"""Build the dedicated 0.1.3 repair from Claude's exact detached 0.1.2 and Integrated.207."""
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
CLAUDE = run_path(str(SOURCE.parent / "claude-wave-bosses/abyssal-trial-mastery/build.py"))
BASE, TRIAL, REFERENCE, ARCANE, digest, require = (
    CLAUDE[key] for key in ("BASE", "TRIAL", "REFERENCE", "ARCANE", "digest", "require")
)
OUT = ROOT / "testing/leviathan-trial-durable-mastery-build"
OLD = CLAUDE["OLD"]
OLD_SHA = CLAUDE["OLD_SHA"]
PARENT = CLAUDE["OUT"] / CLAUDE["NAME"]
PARENT_SHA = "b8f4b41073dcc49001f753093995531497e4b3bfa89924c664184e6ab2290818"
PARENT_PROOF = "2cc60e4e5feeaadecc1b9d6d42faa16753fcdcfe06d6e6a06e7f291292f770c4"
OUTPUT = "atmx-leviathan-abyssal-trial-0.1.3.jar"
PACKAGE = TRIAL["PACKAGE"]
PREFIX = PACKAGE.replace(".", "/")
META = CLAUDE["META"]
ARCHIVE_NAMES = ("ATM10-Expanded-Client.zip", "ATM10-Expanded-Server.zip")
RELEASE = "0.1.0-dev.integrated.207"
PROFILES = {
    "": (
        "e914d64a4242d9077e35e38e22de028fc7002a7abe028093d7dd6012e36a7ac8",
        "e61b3a69b45cc13b061d20829253a4372fa326689bc5f5119d03e00f9dfd7106",
        "8bc2a6920d172fe765bff2b3f69772f0b6d507c1f344384cf2a6cc16f0b107cf",
    ),
    "-mobility.1": (
        "c2e235b36a32452f2d7df049850ccdc985b42ab003923057da892786d435ea81",
        "b187a6e9d4cb9e334f410db07f2558e19570b4c583d7318cc61563223251b033",
        "6ab1d940c24486393049602b6372809fd140c4d97055717cbdec9afb55a5bf28",
    ),
    "-skyfall.1": (
        "267c854959c645b3e5e6fb9984ac858cb7ef30b86d93c61a27db783fb0eb92a6",
        "6c13e925e683dc50e9c32eaa27b30e19cdbbd0d43bca951045b999d9ca1b42f0",
        "e24bd6166e9efd019bd2d70fe58c975cbbaa0be5692963cf2a92999c22b7c637",
    ),
    "-stellar.1": (
        "1f1d80ea347c7ca5fa738599d14790d1d61cfe2c52bd69aa4dabc18c983930b3",
        "df63c6fe776cddcec8882cf80cea23e20ccd7355a3b568eccced36afdda8450e",
        "001ae1087fed0b72b37cbcd4fcbf16aedca153851ed32422137539de644461f1",
    ),
}
FIXTURE_SOURCE_SHA = "bb1b768e2067b7fce4367144fe942e41392942ed8fa64b16da16419cee5c5702"
EXTRA_SHA = "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd"
MIXIN_EXTRAS_SHA = "f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf"


def exact_inputs(work):
    paths, evidence = {}, {}
    for suffix, (client_sha, server_sha, lock_sha) in PROFILES.items():
        version = RELEASE + suffix
        package = ROOT / "testing/packaged-candidates" / version
        client_path = BASE["pin"](package / ARCHIVE_NAMES[0], client_sha)
        server_path = BASE["pin"](package / ARCHIVE_NAMES[1], server_sha)
        with ZipFile(client_path) as client, ZipFile(server_path) as server:
            lock_bytes = server.read("release-lock.json")
            require(digest(lock_bytes) == lock_sha and client.read("overrides/atm10-expanded/release-lock.json") == lock_bytes,
                    "The release locks differ")
            lock = json.loads(lock_bytes)
            require(lock["version"] == version, "Wrong candidate lock")
            added = {row["filename"]: row for row in lock["additions"]}
            original = {Path(row["path"]).name: row for row in lock["baseline_server_jars"]}
            require(added[OLD]["server"] and not added[OLD]["client"] and added[OLD]["release_version"] == "0.1.1",
                    "The selected predecessor must be dedicated 0.1.1")
            for name, sha in CLAUDE["PROVIDERS"].items():
                if name in added:
                    require(added[name]["sha256"] == sha, "Selected add-on pin differs " + name)
                    raw = server.read("overlay/mods/" + name)
                    require(digest(raw) == sha, "Selected add-on bytes differ " + name)
                    if not suffix:
                        path = work / name
                        path.write_bytes(raw)
                        paths[name] = path
                else:
                    require(original[name]["sha256"] == sha, "Stock provider pin differs " + name)
                    if not suffix:
                        paths[name] = BASE["pin"](ROOT / "downloads/ServerFiles-8.6/mods" / name, sha)
        evidence[version] = {"client_sha256": client_sha, "server_sha256": server_sha, "lock_sha256": lock_sha}
    return paths, evidence


def native_contract(paths, archive):
    native = CLAUDE["native_contract"](paths)
    javap, body, ordered = (REFERENCE[key] for key in ("javap", "body", "ordered"))
    game = next(p for p in TRIAL["MATRIX"]["LIBRARIES"] if p.name == "neoforge-21.1.266-server.jar")
    living = javap(str(game), "net.minecraft.world.entity.LivingEntity")
    ordered(body(living, "void actuallyHurt("), "Method setHealth:", "CommonHooks.onLivingDamagePost:")
    loot = javap(str(game), "net.minecraft.world.level.storage.loot.LootTable")
    raw = body(loot, "void getRandomItemsRaw(net.minecraft.world.level.storage.loot.LootParams,")
    require("Method getRandomItemsRaw:" in raw and "CommonHooks.modifyLoot:" not in raw
            and "CommonHooks.modifyLoot:" in loot, "Native raw table roll no longer bypasses global modifiers")
    trial = javap(str(archive), PACKAGE + "AbyssalTrial")
    ordered(body(trial, "void contribute("), "getHealth:", "acceptedContribution:", "eligibleSite:",
            "TrialParty.add:", "TrialParty.write:")
    ordered(body(trial, "void reward("), "qualifiedFinisher:", "matchingPaidOrigin:", "eligibleSite:",
            "TrialEncounterJournal.acquire:", "Stage.SPENT:", "TrialState.write:", "Collection.add:", "DeepTrialLoot.roll:")
    journal = javap(str(archive), PACKAGE + "TrialEncounterJournal")
    ordered(body(journal, "boolean acquire("), "CREATE_NEW:", "FileChannel.write:", "FileChannel.force:",
            "StandardOpenOption.READ:", "FileChannel.read:", "Arrays.equals:")
    deep = javap(str(archive), PACKAGE + "DeepTrialLoot")
    ordered(body(deep, "roll("), "getLootTable:", "ModItems.TIDAL_CLAWS:", "ModItems.ABYSSAL_EGG:",
            "ModItems.MUSIC_DISC_THE_LEVIATHAN:", "LootTable.getRandomItemsRaw:", "Method bounded:")
    completion = javap(str(archive), PACKAGE + "TrialCompletion")
    ordered(body(completion, "void aroundDeath("), "Operation.call:", "Method confirmed:", "TrialParty.credited:",
            "AbyssalTrial.creditable:", "Method credit:")
    native["contribution"] = "Native Post after health; finite positive nonlethal hit in same loaded claimed city"
    native["deep_payout"] = "Raw Cataclysm Leviathan roll, one stack of each of three allowed native item IDs, no GLM"
    return native


def build(work, paths):
    native_libs = BASE["classpath"](work)
    neo = next(jar for jar in native_libs if jar.name == "neoforge-21.1.266-universal.jar")
    mixinextras = work / "mixinextras-neoforge-0.5.5.jar"
    with ZipFile(neo) as loader:
        raw = loader.read("META-INF/jarjar/" + mixinextras.name)
        require(digest(raw) == MIXIN_EXTRAS_SHA, "Embedded MixinExtras differs")
        mixinextras.write_bytes(raw)
    game = next(jar for jar in native_libs if jar.name.endswith("-srg.jar"))
    assets = BASE["pin"](game.with_name("server-1.21.1-20240808.144430-extra.jar"), EXTRA_SHA)
    parent = BASE["pin"](PARENT, PARENT_SHA)
    BASE["pin"](PARENT.with_name("verification.json"), PARENT_PROOF)
    old_fixture = BASE["pin"](CLAUDE["SOURCE"] / "TrialMasteryFixture.java", FIXTURE_SOURCE_SHA)
    libs = (*native_libs, mixinextras, assets, *[p for n, p in paths.items() if n != OLD], parent)
    classes = BASE["compile_sources"](work, libs, (*sorted(SOURCE.glob("*.java")), old_fixture))
    production_names = ("AbyssalTrial", "DeepTrialLoot", "TrialEncounterJournal", "TrialParty")
    compiled = {PREFIX + name + ".class": (classes / (PREFIX + name + ".class")).read_bytes() for name in production_names}
    with ZipFile(parent) as archive:
        original = {n: archive.read(n) for n in archive.namelist()}
    require(original[META].count(b'version="0.1.2"') == 1, "Unexpected parent metadata")
    selected = original | compiled | {META: original[META].replace(b'version="0.1.2"', b'version="0.1.3"')}
    changed = {n: digest(b) for n, b in selected.items() if original.get(n) != b}
    require(set(changed) == compiled.keys() | {META}, "Unexpected member changes")
    archive = work / OUTPUT
    ARCANE["write_zip"](archive, selected)
    with ZipFile(archive) as output:
        require(output.testzip() is None and {n: output.read(n) for n in output.namelist()} == selected,
                "JAR reseal differs")
    return archive, classes, libs, changed


def verify(work, archive, classes, libs):
    state = work / "synthetic-world-data"
    state.mkdir()
    cp = os.pathsep.join(map(str, (archive, classes, *libs)))
    fixtures = (
        ("TrialMasteryFixture", (), CLAUDE["FIXTURE"]),
        ("DurableTrialFixture", ("seed", str(state)), "PASS durable encounter seeded and partial-write interruption prepared"),
        ("DurableTrialFixture", ("resume", str(state)), "PASS split-save replay, malformed hold, prior contribution, party migration and bounded raw output rules"),
    )
    for name, args, expected in fixtures:
        result = subprocess.run([BASE["JAVA"], "-Xmx256m", "-classpath", cp, PACKAGE + name, *args], cwd=work,
                                capture_output=True, text=True, timeout=75)
        require(result.returncode == 0 and expected in result.stdout, result.stdout + result.stderr)
        print(expected)
    return [expected for _, _, expected in fixtures]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="durable-trial-", dir=OUT) as stage:
        work = Path(stage)
        paths, profiles = exact_inputs(work)
        archive, classes, libs, changed = build(work, paths)
        native = native_contract(paths, archive)
        fixtures = verify(work, archive, classes, libs)
        binary = archive.read_bytes()
    receipt = {
        "requirements": ["BOSS-01", "T-SAVE-01"], "side": "server", "mod_id": "atmxleviathantrial",
        "version": "0.1.3", "artifact": OUTPUT, "artifact_sha256": digest(binary), "minecraft_launched": False,
        "packaged_predecessor": {"filename": OLD, "sha256": OLD_SHA,
            "component_sha256": "6ce22bf2e510ab0657fe12719170bf32e1a05ace3f37f3b7da7e68583bd0202b"},
        "exact_derivative_parent": {"filename": PARENT.name, "sha256": PARENT_SHA, "verification_sha256": PARENT_PROOF},
        "predecessor_profiles": profiles, "providers_sha256": CLAUDE["PROVIDERS"], "verification": fixtures,
        "native": native, "mod_members_changed_sha256": changed,
        "source_sha256": {p.name: digest(p.read_bytes()) for p in sorted(SOURCE.iterdir()) if p.is_file()},
    }
    proof = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    for name, data in ((OUTPUT, binary), ("verification.json", proof)):
        path = OUT / name
        if path.exists():
            require(path.read_bytes() == data, "Existing checkpoint differs " + str(path))
        else:
            path.write_bytes(data)
        print(digest(data), path.relative_to(ROOT).as_posix())


if __name__ == "__main__":
    main()
