"""Build the personal Abyssal Trial victory successor from the exact locally packaged module."""
from io import BytesIO
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
PARENT = SOURCE.parent / "leviathan-abyssal-trial"
ORIGINAL = run_path(str(PARENT / "build.py"))
ROOT, BASE, ARCANE, LEV, REFERENCE, require, digest = (
    ORIGINAL[name] for name in ("ROOT", "BASE", "ARCANE", "LEV", "REFERENCE", "require", "digest")
)
OUT = ROOT / "testing/leviathan-abyssal-victory-build"
NAME = "atmx-leviathan-abyssal-trial-0.1.1.jar"
OLD = ORIGINAL["ARTIFACT"]
OLD_SHA = "e9fe0579b9b801f52b2ad6b5390d1206aff9b48f8d36945e8bf98137740a7661"
OLD_SOURCE = "fb9f4fe7f5d1ba23013ae6bed553b9ce63186cf3bb71d1f253295f77067ef3ee"
CONFIG, META, PACKAGE = (ORIGINAL[name] for name in ("CONFIG", "META", "PACKAGE"))
CLASS = PACKAGE.replace(".", "/") + "AbyssalTrial.class"
FTB = "ftb-quests-neoforge-2101.1.38.jar"
PINS = ORIGINAL["PROVIDERS"] | {OLD: OLD_SHA, FTB: "3752657a82c69b0a80c034700df86f1a3d7c5f3e3aad814b5af748b9082a834b"}
CHAPTER = "config/ftbquests/quests/chapters/atmx_leviathan_abyssal_trial.snbt"
ENGLISH = "config/ftbquests/quests/lang/en_us/chapters/atmx_leviathan_abyssal_trial.snbt"
OLD_QUESTS = SOURCE.parent / "quest-navigation/abyssal-trial"
ADV = "data/atmxleviathantrial/advancement/abyssal_victory.json"
RESULT = "PASS native death transition policy, original boss NBT, real advancement codec, and exact FTB task migration"
VERSION = "0.1.0-dev.integrated.194"
PAIRS = {
    VERSION: ("3defa30cd4f52b9af4e2a4c3fd96fb1509dac21f83bc963ad672177930a264fe",
              "febfeb39810e371c3896c41b28dee2de46b105ddfd097857016e97b14fce72c7",
              "daf200051d8b5b8ce305eb680041a2bbe54e943f4b39fbfebd280ece3915bf59"),
    VERSION + "-mobility.1": ("b14589e56ffc68d8b7b36bea7aa1eefcd6206a3cc2807e698a80b83b65fc4b72",
                              "e8e4b463f4c372b924833df2705b2f385f3946c02f4b5b7c12ec1662bba56cee",
                              "4b619afff83732149e754492b69b4487606ac0bc26d30372dad7db7088e363ae"),
    VERSION + "-skyfall.1": ("5f3b245730417698ec0677177bf1f40a7a011fafaa66571c5bce0c284cb09c09",
                             "e0546f4c30d837a9ac961cb742dd63ec581fd000ea81f997303ae105bffb9c14",
                             "10fdd4bf54e31d7d4a60d38d4a220782d0e499c9155f391b098e854a5732e331"),
    VERSION + "-stellar.1": ("56099726654e3fb476b939c81f13f41aa6e0313073907c3f6511f50a300b761b",
                             "fee94cdeeee7c9dd45fa243bd50aee57f768bfc7be217e8757f0046c3ae53bdb",
                             "78b1f14ba9a6948ad012a50fcc6b719d1a7480b3af752ee2033ab99b5711bcaf"),
}


def exact_inputs(work):
    inputs = {}
    original_quests = {p: (OLD_QUESTS / p).read_bytes() for p in (CHAPTER, ENGLISH)}
    upstream = BASE["pin"](ARCANE["SERVER"], ARCANE["EXPECTED_SERVER"])
    with ZipFile(upstream) as original:
        require(not any(b"C7919DC6D15A6AE7" in original.read(name)
                        for name in original.namelist() if "ftbquests/quests/" in name and name.endswith(".snbt")),
                "Proposed task ID already exists in original data")
        for version, pins in PAIRS.items():
            pair = ARCANE["read_package"](ROOT / "testing/packaged-candidates" / version)
            lock_pin, client_pin, server_pin = pins
            ARCANE["verify_lock"](version, pair, (lock_pin, server_pin, client_pin))
            require(PINS.items() <= ARCANE["locked_jars"](pair.lock).items(), "Exact dependencies drifted")
            mapped = {Path(row["path"]).name: row["path"] for row in pair.lock["baseline_server_jars"]}
            added = {row["filename"]: row for row in pair.lock["additions"] if row["server"]}
            require(not added[OLD]["client"] and added[OLD]["release_version"] == "0.1.0", "Wrong exact dedicated trial")
            with ZipFile(pair.directory / "ATM10-Expanded-Client.zip") as client, ZipFile(
                    pair.directory / "ATM10-Expanded-Server.zip") as server:
                for path, old in original_quests.items():
                    require(server.read("overlay/" + path) == old
                            and client.read("overrides/atm10-expanded/overlay/" + path) == old,
                            "Original quest overlay drifted")
                require(not any(b"C7919DC6D15A6AE7" in server.read(name)
                                for name in server.namelist() if "ftbquests/quests/" in name and name.endswith(".snbt")),
                        "Proposed final task already exists in selected overlay")
                for name, pin in PINS.items():
                    raw = ARCANE["payload"](added[name], client, server)[0] if name in added else original.read(mapped[name])
                    require(digest(raw) == pin, "Verified provider bytes differ: " + name)
                    if name not in inputs:
                        target = work / name
                        target.write_bytes(raw)
                        inputs[name] = target
    return inputs, original_quests


def native_contract(inputs):
    javap, body, ordered = (REFERENCE[k] for k in ("javap", "body", "ordered"))
    parent = javap(str(inputs[OLD]), PACKAGE + "AbyssalTrial")
    reward = body(parent, "void reward(")
    ordered(reward, "LivingDropsEvent.isCanceled:", "getMeltDown:", "Stage.PHASE_STARTED:", "Method directCombat:",
            "Method matchingPaidOrigin:", "Method eligibleSite:", "Stage.SPENT:", "TrialState.write:", "Collection.add:")
    stock = javap(str(inputs[LEV["CATACLYSM"]]), LEV["NATIVE"] + "entity.etc.Animation_Monsters")
    death = body(stock, "void die(")
    ordered(death, "CommonHooks.onLivingDeath:", "Field dead:Z", "Field dead:Z",
            "Method dropAllDeathLoot:", "Method AfterDefeatBoss:", "Method setPose:")
    task = javap(str(inputs[FTB]), "dev.ftb.mods.ftbquests.quest.task.AdvancementTask")
    ordered(body(task, "boolean canSubmit("), "MinecraftServer.getAdvancements:", "ServerPlayer.getAdvancements:",
            "PlayerAdvancements.getOrStartProgress:", "AdvancementProgress.getCriterion:", "CriterionProgress.isDone:")
    return {"native_death": "Cataclysm Animation_Monsters.die retains cancellation, native capture, payout and DYING pose",
            "normal_trial": "Inherited same payer, origin, native arena, phase, and one Heart of the Sea",
            "ftb": "AdvancementTask checks the actual ServerPlayer criterion before supplying team progress"}


def build(work, inputs):
    inherited = BASE["pin"](PARENT / "AbyssalTrial.java", OLD_SOURCE)
    patched = work / "AbyssalTrial.java"
    edit = run_path(str(SOURCE / "source_edits.py"))["status_only"]
    patched.write_text(edit(inherited.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    native_libs = BASE["classpath"](work)
    neo = next(jar for jar in native_libs if jar.name == "neoforge-21.1.266-universal.jar")
    mixinextras = work / "mixinextras-neoforge-0.5.5.jar"
    with ZipFile(neo) as loader:
        native_mixinextras = loader.read("META-INF/jarjar/" + mixinextras.name)
    require(digest(native_mixinextras) == "f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf",
            "The exact selected embedded MixinExtras differs")
    mixinextras.write_bytes(native_mixinextras)
    game = next(jar for jar in native_libs if jar.name.endswith("-srg.jar"))
    assets = BASE["pin"](game.with_name("server-1.21.1-20240808.144430-extra.jar"),
                          "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd")
    libs = (*native_libs, mixinextras, assets, *inputs.values())
    classes = BASE["compile_sources"](work, libs, [patched, *sorted(SOURCE.glob("*.java"))])
    with ZipFile(inputs[OLD]) as parent:
        original = {member: parent.read(member) for member in parent.namelist()}
    candidates = {p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob("*.class")
                  if not p.name.startswith("TrialCompletionFixture")}
    prefix = PACKAGE.replace(".", "/")
    require(set(candidates) == {CLASS, prefix + "TrialCompletion.class", prefix + "mixin/TrialCommittedDeathMixin.class"},
            "Unexpected compiled production delta")
    require(original[META].count(b'version="0.1.0"') == 1, "Exact mod metadata differs")
    metadata = original[META].replace(b'version="0.1.0"', b'version="0.1.1"')
    mixins = json.loads(original[CONFIG])
    require(mixins["server"] == ["TrialPhaseMixin"], "Exact inherited scope changed")
    mixins["server"].append("TrialCommittedDeathMixin")
    resources = {META: metadata, CONFIG: (json.dumps(mixins, indent=2) + "\n").encode(),
                 ADV: (SOURCE / "resources" / ADV).read_bytes()}
    require(set(candidates) & original.keys() == {CLASS}, "Only original command class is replaced")
    archive = work / NAME
    selected = original | candidates | resources
    ARCANE["write_zip"](archive, selected)
    with ZipFile(archive) as output:
        require(output.testzip() is None and {item: output.read(item) for item in output.namelist()} == selected,
                "Deterministic resealed closure differs")
    javap, body, ordered = (REFERENCE[k] for k in ("javap", "body", "ordered"))
    hook = javap(str(archive), PACKAGE + "mixin.TrialCommittedDeathMixin", flags=("-p", "-v"))
    require("die(Lnet/minecraft/world/damagesource/DamageSource;)V" in hook and "WrapMethod" in hook
            and "require=1" in hook and "allow=1" in hook and "TrialCompletion.aroundDeath:" in hook,
            "Exact selected native death callback is missing")
    implementation = javap(str(archive), PACKAGE + "TrialCompletion")
    before, after = body(implementation, "void aroundDeath(").split("Operation.call:", 1)
    require("TrialState.read:" in before, "Native death must start with the authentic prior trial state")
    ordered(after, "Pose.DYING:", "TrialState.read:", "Method confirmed:", "DiscoveryRecords.recordPlayerWitness:")
    ORIGINAL["check_readback"](archive)
    runtime = os.pathsep.join(map(str, (archive, classes, *libs)))
    args = [BASE["JAVA"], "-Xmx256m", "-classpath", runtime, PACKAGE + "TrialCompletionFixture",
            SOURCE / "resources" / ADV, OLD_QUESTS / CHAPTER, SOURCE / CHAPTER, SOURCE / ENGLISH]
    proof = subprocess.run(args, cwd=work, capture_output=True, text=True, timeout=45)
    require(proof.returncode == 0 and RESULT in proof.stdout, proof.stdout + proof.stderr)
    changed = {name: digest(data) for name, data in selected.items() if original.get(name) != data}
    return archive.read_bytes(), changed


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Expected isolated proof path")
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="abyssal-win-", dir=OUT) as directory:
        work = Path(directory)
        inputs, old_quests = exact_inputs(work)
        native = native_contract(inputs)
        artifact, changes = build(work, inputs)
    receipt = {
        "requirements": ["BOSS-01", "QUEST-03"], "artifact": NAME, "artifact_sha256": digest(artifact),
        "mod_id": "atmxleviathantrial", "side": "server", "minecraft_launched": False, "fixture": RESULT,
        "parents": {name: dict(zip(("lock", "client", "server"), pins, strict=True)) for name, pins in PAIRS.items()},
        "providers_sha256": PINS, "native": native, "mod_members_changed_sha256": changes,
        "previous_shared_quest_sha256": {name: digest(raw) for name, raw in old_quests.items()},
        "optional_shared_quest_sha256": {name: digest((SOURCE / name).read_bytes()) for name in old_quests},
        "source_sha256": {path.relative_to(SOURCE).as_posix(): digest(path.read_bytes())
                          for path in sorted(SOURCE.rglob("*")) if path.is_file()},
    }
    for name, raw in ((NAME, artifact), ("verification.json", (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())):
        target = OUT / name
        if target.exists():
            require(target.read_bytes() == raw, "Frozen receipt or artifact differs")
        else:
            with target.open("xb") as output:
                output.write(raw)
        print(digest(raw), target.relative_to(ROOT))
    print(RESULT)


if __name__ == "__main__":
    main()
