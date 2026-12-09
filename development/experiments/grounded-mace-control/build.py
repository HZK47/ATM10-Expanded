"""Build the two native Mace Control witnesses against all exact Integrated.195 profiles."""
from io import BytesIO
import json
import os
from pathlib import Path
import re
from runpy import run_path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
TOOLS = run_path(str(SOURCE.parent / "leviathan-abyssal-victory/build.py"))
ROOT, BASE, ARCANE, REFERENCE, require, digest = (
    TOOLS[name] for name in ("ROOT", "BASE", "ARCANE", "REFERENCE", "require", "digest")
)
OUT = ROOT / "testing/grounded-mace-control-build"
OLD = "atmx-grounded-mace-0.1.0.jar"
OLD_PIN = "a2011045df06ef0b87964f9886cb137c6fedf56e441d0dd074fa3cdca32e1cab"
NAME = "atmx-grounded-mace-0.1.1.jar"
FTB = "ftb-quests-neoforge-2101.1.38.jar"
LIBRARY = "ftb-library-neoforge-2101.1.39.jar"
PLAGUE = "atmx-plague-hit-eligibility-0.1.3.jar"
DOWNBURST = "atmx-skyfall-claims-0.1.2.jar"
SKYFALL = "sky_fall-1.0.5.jar"
FTB_PINS = {
    FTB: "3752657a82c69b0a80c034700df86f1a3d7c5f3e3aad814b5af748b9082a834b",
    LIBRARY: "ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95",
}
PINS = FTB_PINS | {OLD: OLD_PIN, PLAGUE: "a3962389a99e4f412fb5b683f867c2a53ba502bbee38f7497dd8a171e7266fd4"}
OPTIONAL = {
    DOWNBURST: "5861dd15b8b96215c3365e1b155a87391aa16ca2d71c87ed738ca1601ef6dd27",
    SKYFALL: "82ff5981dea42d1262888e04ed63eddb7b2880e5f9539ffd50bc35f8798e2bf1",
}
META = "META-INF/neoforge.mods.toml"
CONFIG = "atmxgroundmace.mixins.json"
PACKAGE = "dev.atmx.groundmace."
BRACED = "data/atmxgroundmace/recipe/braced_impact_book.json"
GROUNDED = "data/atmxgroundmace/advancement/mace_control_grounded.json"
AERIAL = "data/atmxgroundmace/advancement/mace_control_aerial.json"
CHAPTER = "config/ftbquests/quests/chapters/atmx_mace_control.snbt"
ENGLISH = "config/ftbquests/quests/lang/en_us/chapters/atmx_mace_control.snbt"
RESULT = "PASS exact grounded and aerial eligibility, positive health debit, native advancement and FTB quest codecs"
NEW_IDS = set(re.findall(rb'\bid: "([0-9A-F]{16})"', (SOURCE / CHAPTER).read_bytes()))
VERSION = "0.1.0-dev.integrated.195"
PAIRS = {
    VERSION: ("fe5d3f0a9704a46c29fc438df88c9befc7c4099ab296682e12b5dbbc39aca410",
              "61e884b2f30abe09c6c29d05f4a8c70070cb5ab025c9d536e5749b5f161aad0a",
              "4c94ce0f65eab497c384ef069e9e95d17062ec432e8afa0c71a781c00ccf1867"),
    VERSION + "-mobility.1": ("2828114c2be2f05f25364da5a49a68f94a8577e67d3efc6a67052ac1460f5017",
                              "f5b4e1896bb5d79a1ef4cd38ebea7434f6f3b9d5a3e0479b9f5aa854028adef6",
                              "2858809493a0d8374f8af9dec07c8190a5d546f35c346dd25762cd44666be2b6"),
    VERSION + "-skyfall.1": ("147d720cee2a83733b34950da0ba9397c851919a7411db5d9b27298a962c6dcd",
                             "77940e964204f8042f5cd27290ab343c84b40358d3bf1e7503f272816f05e175",
                             "863b497fb541629cecf24d87b21ca9282275401cff75ee1a50bac804585d3a34"),
    VERSION + "-stellar.1": ("3be16ac95d90bda7325dc8686875b68a70994905b9b95000e31273ded9bd2651",
                             "d3c15cc29686309fdd7433c39636313d69308726e77c2f4c02642637e7516c24",
                             "7075290ef2d01426d62a4cc734dd9e027204409798275f114dccf26305846b1e"),
}


def verify_no_quest_collision(archive):
    for path in archive.namelist():
        if not ("ftbquests/quests/" in path and path.endswith(".snbt")):
            continue
        old = archive.read(path)
        require(not any(key in old for key in NEW_IDS), "A selected quest identity already exists")
        require(not path.endswith((CHAPTER, ENGLISH)), "Selected chapter resources already exist")
        if b'group: "7151F58F79E0DD2D"' in old:
            require(re.search(rb"\border_index:\s*52\b", old) is None, "Another workshop owns this display order")


def inputs_for(work):
    inputs = {}
    upstream = BASE["pin"](ARCANE["SERVER"], ARCANE["EXPECTED_SERVER"])
    with ZipFile(upstream) as original:
        verify_no_quest_collision(original)
        for version, pins in PAIRS.items():
            pair = ARCANE["read_package"](ROOT / "testing/packaged-candidates" / version)
            ARCANE["verify_lock"](version, pair, pins)
            selected = PINS | (OPTIONAL if "-skyfall." in version else {})
            require(selected.items() <= ARCANE["locked_jars"](pair.lock).items(), "Selected native relationship differs")
            mapped = {Path(row["path"]).name: row["path"] for row in pair.lock["baseline_server_jars"]}
            additions = {row["filename"]: row for row in pair.lock["additions"] if row["server"]}
            require(additions[OLD]["client"], "Grounded Mace must remain on both sides for local worlds")
            with ZipFile(pair.directory / "ATM10-Expanded-Client.zip") as client, ZipFile(
                    pair.directory / "ATM10-Expanded-Server.zip") as server:
                verify_no_quest_collision(server)
                verify_no_quest_collision(client)
                for name, pin in selected.items():
                    raw = ARCANE["payload"](additions[name], client, server)[0] if name in additions else original.read(mapped[name])
                    require(digest(raw) == pin, name + " differs from its selected bytes")
                    if name not in inputs:
                        target = work / name
                        target.write_bytes(raw)
                        inputs[name] = target
    return inputs


def native_contract(libraries, inputs):
    javap, method, order = (REFERENCE[name] for name in ("javap", "body", "ordered"))
    classpath = os.pathsep.join(map(str, libraries))
    player = javap(classpath, "net.minecraft.world.entity.player.Player")
    primary = method(player, "void attack(")
    native_hurt = "world/entity/Entity.hurt:"
    native_item = "world/item/ItemStack.hurtEnemy:"
    require(primary.count(native_hurt) == primary.count(native_item) == 1, "The exact original primary or item use differs")
    order(primary, "getAttackStrengthScale:", "getAttackDamageBonus:", native_hurt, native_item)
    require("ifne" in primary.split(native_hurt, 1)[1].split(native_item, 1)[0]
            or "ifeq" in primary.split(native_hurt, 1)[1].split(native_item, 1)[0],
            "Mace post-hit behavior is no longer on the accepted native branch")
    mace = javap(classpath, "net.minecraft.world.item.MaceItem")
    order(method(mace, "boolean canSmashAttack("), "fallDistance:", "float 1.5f", "isFallFlying:")
    order(method(mace, "float getAttackDamageBonus("), "getDirectEntity:", "canSmashAttack:", "fallDistance:")
    order(method(mace, "boolean hurtEnemy("), "canSmashAttack:", "isIgnoringFallDamageFromCurrentImpulse:", "MACE_SMASH")
    order(method(mace, "void postHurtEnemy("), "hurtAndBreak:", "canSmashAttack:", "resetFallDistance:")
    downburst = javap(str(inputs[DOWNBURST]), "dev.atmx.skyfallclaims.mixin.DownburstAttackMixin")
    downstream = method(downburst, "boolean atmx$bindRealSmash(")
    require(downstream.count("Operation.call:") == 2 and downstream.count("Boolean.booleanValue:") == 2
            and "Exception table:" in downstream and "SkyfallDownburst.setPrimary:" in downstream,
            "Exact Skyfall primary wrapper no longer preserves the accepted native return")
    with ZipFile(inputs[SKYFALL]) as sky:
        require(json.loads(sky.read("sky_fall.mixins.json"))["mixins"] == ["MixinEntityDeflection"],
                "Skyfall mod added another native mace method transform")
    advancement = javap(str(inputs[FTB]), "dev.ftb.mods.ftbquests.quest.task.AdvancementTask")
    order(method(advancement, "boolean canSubmit("), "ServerPlayer.getAdvancements:", "AdvancementProgress.getCriterion:", "CriterionProgress.isDone:")
    return "One authentic positive primary hit, one native returned item callback, and unchanged Skyfall Boolean chaining"


def build(work, inputs):
    libraries = BASE["classpath"](work)
    neo = next(jar for jar in libraries if jar.name == "neoforge-21.1.266-universal.jar")
    extras = work / "mixinextras-neoforge-0.5.5.jar"
    with ZipFile(neo) as loaded:
        raw = loaded.read("META-INF/jarjar/" + extras.name)
    require(digest(raw) == "f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf", "Exact MixinExtras differs")
    extras.write_bytes(raw)
    game = next(jar for jar in libraries if jar.name.endswith("-srg.jar"))
    assets = BASE["pin"](game.with_name("server-1.21.1-20240808.144430-extra.jar"),
                          "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd")
    native = native_contract(libraries, inputs)
    dependencies = (*libraries, extras, assets, *inputs.values())
    classes = BASE["compile_sources"](work, dependencies, sorted(SOURCE.glob("*.java")))
    with ZipFile(inputs[OLD]) as jar:
        original = {name: jar.read(name) for name in jar.namelist()}
    braced = json.loads(original[BRACED])
    require({row["item"] for row in braced["ingredients"]} == {"minecraft:book", "minecraft:breeze_rod", "minecraft:echo_shard"}
            and braced["result"]["components"]["minecraft:stored_enchantments"]["levels"] == {"atmxgroundmace:braced_impact": 1},
            "Original Braced Impact purchase changed")
    delta = {p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob("*.class")
             if not p.name.startswith("ControlFixture")}
    prefix = PACKAGE.replace(".", "/")
    mixin = prefix + "mixin/GroundedMacePrimaryHitMixin.class"
    require(set(delta) == {mixin, prefix + "MaceControl.class", prefix + "MaceControl$Contact.class",
                          prefix + "MaceControl$Mode.class"}
            and delta.keys() & original.keys() == {mixin}, "Unexpected original JAR replacement")
    metadata = original[META]
    require(metadata.count(b'version="0.1.0"') == 1, "Expected the exact original mod version")
    additions = {name: (SOURCE / name).read_bytes() for name in (GROUNDED, AERIAL)}
    selected = original | delta | additions | {META: metadata.replace(b'version="0.1.0"', b'version="0.1.1"')}
    archive = work / NAME
    ARCANE["write_zip"](archive, selected)
    with ZipFile(archive) as package:
        require(package.testzip() is None and {n: package.read(n) for n in package.namelist()} == selected,
                "Exact successor JAR readback differs")
    javap, method, order = (REFERENCE[name] for name in ("javap", "body", "ordered"))
    mixin_code = javap(str(archive), PACKAGE + "mixin.GroundedMacePrimaryHitMixin", flags=("-p", "-c", "-v"))
    first = method(mixin_code, "boolean atmx$applyBracedImpact(")
    second = method(mixin_code, "boolean atmx$observeDeliveredSmash(")
    order(first, "GroundedMace.primaryDamage:", "MaceControl.capture:", "Operation.call:", "MaceControl.afterPrimary:")
    order(second, "MaceControl.isNativeSmash:", "Operation.call:", "MaceControl.completeSmash:")
    require(first.count("Operation.call:") == second.count("Operation.call:") == 1
            and "atmxMaceMastery" in first and "atmxMaceMastery" in second
            and "require=1" in first and "require=1" in second, "Native one-call scope and per-original-attack locals changed")
    runtime = os.pathsep.join(map(str, (archive, classes, *dependencies)))
    args = [BASE["JAVA"], "-Xmx256m", "-classpath", runtime, PACKAGE + "ControlFixture",
            *(SOURCE / name for name in (CHAPTER, ENGLISH, GROUNDED, AERIAL))]
    result = subprocess.run(args, cwd=work, capture_output=True, text=True, timeout=45)
    require(result.returncode == 0 and RESULT in result.stdout, result.stdout + result.stderr)
    overlay = {name: (SOURCE / name).read_bytes() for name in (CHAPTER, ENGLISH)}
    quest_zip = work / "atmx-mace-control-quests-0.1.0.zip"
    ARCANE["write_zip"](quest_zip, overlay)
    members = {name: digest(raw) for name, raw in selected.items() if original.get(name) != raw}
    return {NAME: archive.read_bytes(), quest_zip.name: quest_zip.read_bytes()}, overlay, members, native


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Unexpected experimental output path")
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="mace-control-", dir=OUT) as directory:
        work = Path(directory)
        artifacts, overlays, changed, native = build(work, inputs_for(work))
    report = {
        "requirements": ["COMBAT-02", "QUEST-03"],
        "profiles": {name: dict(zip(("lock", "server", "client"), pins, strict=True)) for name, pins in PAIRS.items()},
        "exact_provider_sha256": PINS | OPTIONAL,
        "minecraft_launched": False,
        "fixture": RESULT,
        "native_contract": native,
        "artifact_sha256": {name: digest(raw) for name, raw in artifacts.items()},
        "scope": {"atmxgroundmace": "both sides", "optional_quests": "both sides", "quest_rewards": 0},
        "mod_members_sha256": changed,
        "quest_overlays_sha256": {key: digest(data) for key, data in overlays.items()},
        "source_sha256": {p.relative_to(SOURCE).as_posix(): digest(p.read_bytes())
                          for p in sorted(SOURCE.rglob("*")) if p.is_file()},
    }
    artifacts["verification.json"] = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    for name, raw in artifacts.items():
        target = OUT / name
        if target.exists():
            require(target.read_bytes() == raw, "Immutable artifact differs: " + name)
        else:
            with target.open("xb") as output:
                output.write(raw)
        print(digest(raw), target.relative_to(ROOT))
    print(RESULT)


if __name__ == "__main__":
    main()
