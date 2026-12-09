"""Build atmx-leviathan-abyssal-trial 0.1.2 from the exact 0.1.1 JAR packaged in Integrated.205.

Replaces three classes (AbyssalTrial, TrialPhase, TrialCompletion), adds two (TrialPhase$Variant, TrialParty) and three
advancements. Keeps the 0.1.1 mixins, TrialState, TrialArena and mixin config byte-for-byte. Writes only under
testing/claude-wave-bosses/abyssal-trial-mastery. No Minecraft launch.
"""
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[3]
VICTORY = run_path(str(ROOT / "development/experiments/leviathan-abyssal-victory/build.py"))
TRIAL = VICTORY["ORIGINAL"]
BASE, REFERENCE, ARCANE, LEV, require, digest = (TRIAL[k] for k in ("BASE", "REFERENCE", "ARCANE", "LEV", "require", "digest"))

PARENT = "0.1.0-dev.integrated.205"
PACKAGE_DIR = ROOT / "testing/packaged-candidates" / PARENT
ARCHIVES = {
    "ATM10-Expanded-Client.zip": "e4a7e19b1822c54b9524439bb92ec5a14a530c43e313f8428c9f2058e3e2cce5",
    "ATM10-Expanded-Server.zip": "ba953289d315d19d580bf2c5c9397b482a3c28959f65cdd8b42208312dadd4f4",
}
OUT = ROOT / "testing/claude-wave-bosses/abyssal-trial-mastery"
OLD = "atmx-leviathan-abyssal-trial-0.1.1.jar"
OLD_SHA = "0117883c2ecf0e844ff623cd716a7e7bd4d3a3fd471726d1512b18c55d04af43"
NAME = "atmx-leviathan-abyssal-trial-0.1.2.jar"
PROVIDERS = TRIAL["PROVIDERS"] | {OLD: OLD_SHA}
META, CONFIG = TRIAL["META"], TRIAL["CONFIG"]
PREFIX = TRIAL["PACKAGE"].replace(".", "/")
REPLACED = {PREFIX + n + ".class" for n in ("AbyssalTrial", "TrialPhase", "TrialCompletion")}
ADDED = {PREFIX + n + ".class" for n in ("TrialPhase$Variant", "TrialParty")}
ADVANCEMENTS = tuple("data/atmxleviathantrial/advancement/" + n + ".json"
                     for n in ("abyssal_return", "abyssal_mastery", "deep_victory"))
FIXTURE = "PASS trial variants, team contribution record, credit rule, ladder order and 0.1.1 state compatibility"
BOSS = LEV["NATIVE"] + "entity.AnimationMonster.BossMonsters.The_Leviathan.The_Leviathan_Entity"


def exact_inputs(work):
    """Every provider comes from the exact Integrated.205 lock: project JARs from its server ZIP, stock JARs from 8.6."""
    for name, expected in ARCHIVES.items():
        BASE["pin"](PACKAGE_DIR / name, expected)
    sums = dict(reversed(line.split("  ", 1)) for line in (PACKAGE_DIR / "SHA256SUMS.txt").read_text("ascii").splitlines())
    require(sums == ARCHIVES, "Integrated.205 checksum receipt differs")
    paths = {}
    with ZipFile(PACKAGE_DIR / "ATM10-Expanded-Server.zip") as server, ZipFile(PACKAGE_DIR / "ATM10-Expanded-Client.zip") as client:
        lock = json.loads(server.read("release-lock.json"))
        require(lock["version"] == PARENT, "Wrong parent lock")
        added = {row["filename"]: row for row in lock["additions"]}
        stock = {Path(row["path"]).name: row for row in lock["baseline_server_jars"]}
        require(not added[OLD]["client"] and added[OLD]["server"] and added[OLD]["release_version"] == "0.1.1",
                "Parent trial must be the dedicated 0.1.1 JAR")
        require(not any(name.endswith(NAME) for name in (*server.namelist(), *client.namelist())), "0.1.2 already packaged")
        for name, expected in PROVIDERS.items():
            if name in added:
                require(added[name]["sha256"] == expected, "Lock pin differs " + name)
                raw = server.read("overlay/mods/" + name)
            else:
                require(stock[name]["sha256"] == expected, "Lock pin differs " + name)
                raw = BASE["pin"](ROOT / "downloads/ServerFiles-8.6/mods" / name, expected).read_bytes()
            require(digest(raw) == expected, "Provider bytes differ " + name)
            paths[name] = work / name
            paths[name].write_bytes(raw)
        # No other selected companion may target the Leviathan phase constant or its death drops.
        for name, row in added.items():
            if not name.startswith("atmx-") or name == OLD or not row["server"]:
                continue
            with ZipFile(server.open("overlay/mods/" + name)) as jar:
                for member in jar.namelist():
                    if member.endswith("Mixin.class"):
                        code = jar.read(member)
                        require(not (BOSS.replace(".", "/").encode() in code and b"isMeltDown" in code),
                                "Another companion hooks the Leviathan phase: " + name)
    return paths, lock


def native_contract(paths):
    javap, body, ordered = (REFERENCE[k] for k in ("javap", "body", "ordered"))
    TRIAL["verify_native"](paths)  # 0.1.0 native phase, altar, death and drop ordering checks, unchanged
    loot = json.loads(ZipFile(paths[LEV["CATACLYSM"]]).read(LEV["LOOT"]))
    require([pool["entries"][0]["name"] for pool in loot["pools"]]
            == ["cataclysm:tidal_claws", "cataclysm:abyssal_egg", "cataclysm:music_disc_the_leviathan"],
            "Native Leviathan loot table differs")
    game = next(p for p in TRIAL["MATRIX"]["LIBRARIES"] if p.name == "neoforge-21.1.266-server.jar")
    living = javap(str(game), "net.minecraft.world.entity.LivingEntity")
    ordered(body(living, "public boolean hurt("), "Method actuallyHurt:", "Method die:")
    require("CommonHooks.onLivingDamagePost:" in body(living, "void actuallyHurt("),
            "Damage Post event must fire inside actuallyHurt, before the death check")
    return {"phase_percent": {"native": 50, "standard_trial": 60, "deep_trial": 75},
            "contribution": "LivingDamageEvent.Post after native damage, direct melee/arrow/trident, same FTB team, phase two only",
            "deep_payout": "one extra roll of the boss's own native loot table in the same LivingDropsEvent",
            "native_loot_sha256": digest(ZipFile(paths[LEV["CATACLYSM"]]).read(LEV["LOOT"]))}


def build(work, paths):
    native_libs = BASE["classpath"](work)
    neo = next(jar for jar in native_libs if jar.name == "neoforge-21.1.266-universal.jar")
    mixinextras = work / "mixinextras-neoforge-0.5.5.jar"
    with ZipFile(neo) as loader:
        mixinextras.write_bytes(loader.read("META-INF/jarjar/" + mixinextras.name))
    require(digest(mixinextras.read_bytes()) == "f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf",
            "Embedded MixinExtras differs")
    game = next(jar for jar in native_libs if jar.name.endswith("-srg.jar"))
    assets = BASE["pin"](game.with_name("server-1.21.1-20240808.144430-extra.jar"),
                          "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd")
    libs = (*native_libs, mixinextras, assets, *paths.values())
    classes = BASE["compile_sources"](work, libs, sorted(SOURCE.glob("*.java")))
    compiled = {p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob("*.class")
                if not p.name.startswith("TrialMasteryFixture")}
    require(set(compiled) == REPLACED | ADDED, "Unexpected compiled production delta: " + ", ".join(sorted(compiled)))
    with ZipFile(paths[OLD]) as parent:
        original = {member: parent.read(member) for member in parent.namelist()}
    require(REPLACED <= original.keys() and not ADDED & original.keys(), "Parent class layout differs")
    require(original[META].count(b'version="0.1.1"') == 1, "Parent metadata differs")
    require(json.loads(original[CONFIG])["server"] == ["TrialPhaseMixin", "TrialCommittedDeathMixin"], "Parent mixins differ")
    resources = {name: (SOURCE / "resources" / name).read_bytes() for name in ADVANCEMENTS}
    require(not resources.keys() & original.keys(), "Advancement already shipped")
    selected = original | compiled | resources | {META: original[META].replace(b'version="0.1.1"', b'version="0.1.2"')}
    archive = work / NAME
    ARCANE["write_zip"](archive, selected)
    with ZipFile(archive) as output:
        require(output.testzip() is None and {i: output.read(i) for i in output.namelist()} == selected, "Resealed JAR differs")
    readback(archive, original)
    runtime = os.pathsep.join(map(str, (archive, classes, *libs)))
    proof = subprocess.run([BASE["JAVA"], "-Xmx256m", "-classpath", runtime, TRIAL["PACKAGE"] + "TrialMasteryFixture"],
                           cwd=work, capture_output=True, text=True, timeout=60)
    require(proof.returncode == 0 and FIXTURE in proof.stdout, proof.stdout + proof.stderr)
    changed = {name: digest(data) for name, data in selected.items() if original.get(name) != data}
    return archive.read_bytes(), changed


def readback(archive, original):
    javap, body, ordered = (REFERENCE[k] for k in ("javap", "body", "ordered"))
    trial = javap(str(archive), TRIAL["PACKAGE"] + "AbyssalTrial")
    ordered(body(trial, "void reward("), "LivingDropsEvent.isCanceled:", "getMeltDown:", "TrialState.read:",
            "Stage.PHASE_STARTED:", "Method directCombat:", "Method qualifiedFinisher:", "Method matchingPaidOrigin:",
            "Method eligibleSite:", "Stream.noneMatch:", "Stage.SPENT:", "TrialState.write:", "Items.HEART_OF_THE_SEA:",
            "Collection.add:", "Method addNativeRoll:")
    ordered(body(trial, "void contribute("), "getNewDamage:", "TrialState.read:", "Stage.PHASE_STARTED:",
            "Method realSurvival:", "Method directCombat:", "Method sameTeam:", "TrialParty.add:", "TrialParty.write:")
    ordered(body(trial, "int arm("), "Method direct:", "LeviathanPersonalVictory.hasPersonalVictory:",
            "FirstStarFabrication.hasFabricated:", "TrialCompletion.recorded:", "Method hasAltar:", "TrialArena.inspect:",
            "TrialState.write:", "TrialParty.write:")
    require(all(part not in trial for part in ("addFreshEntity:", "setHealth:", "getAttribute:", "addRegionTicket:")),
            "Trial must not spawn, heal, rescale or force-load")
    completion = javap(str(archive), TRIAL["PACKAGE"] + "TrialCompletion")
    before, after = body(completion, "void aroundDeath(").split("Operation.call:", 1)
    require("TrialState.read:" in before and "TrialParty.read:" in before, "Prior trial and party must be read before death")
    ordered(after, "Pose.DYING:", "TrialState.read:", "Method confirmed:", "TrialParty.credited:", "AbyssalTrial.creditable:")
    # Unreplaced parent classes must not call a method whose signature 0.1.2 changed.
    for member in original:
        if member.endswith(".class") and member not in REPLACED and member.startswith(PREFIX):
            code = javap(str(archive), member[:-6].replace("/", "."), flags=("-p", "-c"))
            require("TrialPhase.divisor:(FZ)F" not in code and "TrialPhase.earlyTransition:(FF)Z" not in code
                    and "TrialCompletion.confirmed:" not in code, "Stale call in " + member)
    hook = javap(str(archive), TRIAL["PACKAGE"] + "mixin.TrialCommittedDeathMixin", flags=("-p", "-v"))
    require("TrialCompletion.aroundDeath:" in hook, "Death hook target missing")


def main():
    require(OUT.is_relative_to(ROOT / "testing/claude-wave-bosses"), "Expected the lane's disposable output")
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="trial-mastery-", dir=OUT) as directory:
        work = Path(directory)
        paths, lock = exact_inputs(work)
        native = native_contract(paths)
        artifact, changed = build(work, paths)
    receipt = {
        "requirements": ["BOSS-01"], "artifact": NAME, "artifact_sha256": digest(artifact), "replaces": {OLD: OLD_SHA},
        "mod_id": "atmxleviathantrial", "side": "server", "minecraft_launched": False, "fixture": FIXTURE,
        "parent_candidate": PARENT, "parent_archives_sha256": ARCHIVES, "providers_sha256": PROVIDERS, "native": native,
        "mod_members_changed_sha256": changed,
        "source_sha256": {p.relative_to(SOURCE).as_posix(): digest(p.read_bytes())
                          for p in sorted(SOURCE.rglob("*")) if p.is_file() and "__pycache__" not in p.parts},
    }
    evidence = (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode()
    for name, raw in ((NAME, artifact), ("verification.json", evidence)):
        (OUT / name).write_bytes(raw)
        print(digest(raw), (OUT / name).relative_to(ROOT))
    print(FIXTURE)


if __name__ == "__main__":
    main()
