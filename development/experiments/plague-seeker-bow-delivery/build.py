"""Build and verify the exact Integrated.209 Seeker Bow Plague companion."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from runpy import run_path
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOOLS = run_path(str(HERE.parent / "paid-water-separator/build.py"))
require, file_hash, invoke, classpath, locked_jars, write_zip, split = (
    TOOLS[name] for name in ("require", "file_hash", "invoke", "classpath", "locked_jars", "write_zip", "split")
)
OUT = ROOT / "testing/plague-seeker-bow-delivery-build"
ARTIFACT = "atmx-seeker-bow-plague-delivery-0.1.0.jar"
MOD = "atmxseekerplague"
PKG = "dev.atmx.seekerplague"
META = "META-INF/neoforge.mods.toml"
CONFIG = MOD + ".mixins.json"
TWILIGHT = "twilightforest-1.21.1-4.8.3345-universal.jar"
TOMBSTONE = "tombstone-neoforge-1.21.1-9.5.6.jar"
PLAGUE = "atmx-plague-hit-eligibility-0.1.3.jar"
PROVIDERS = {
    TWILIGHT: "493da16d10210f9f53a3c33b3d8fcb4ae9b14016ee420d753c894562bd9aba35",
    TOMBSTONE: "520e2a3cb5fb8001da20a23aaf39a7fd8fd937af962c2b43c55460099e30b23b",
    PLAGUE: "a3962389a99e4f412fb5b683f867c2a53ba502bbee38f7497dd8a171e7266fd4",
}
PAIRS = {
    "209": ("6856eb355909340e2235cacb6f2023bf05da46acf478018123c53e92f4dcea6f",
            "ede209c78f0ce974bed27c058dc1469f8c26e72b4b5d91ac4267ca2265b53f9b",
            "17cc585751e62998ad68ac5886ea1a647e28260fc36c270932918a105706d7ef"),
    "209-mobility.1": ("432ebc39b461edb449a40542d32d2999f6dc93d3c2232a56de6d1d113ca90e87",
                       "d921589772f7b5bf93b8d4d47a0aee82a20a1bea48173d9752f86ea8dd366aa1",
                       "832ec2bb1dc94b04943831d65c93cc1b9d8b5ec0774718977c2c64216bef9e60"),
    "209-skyfall.1": ("1d52df65cba22abf283308ccdd0bfbcf83ceef566165678d89a04443fb897397",
                     "35034592ddc99a9c3e5437baaae075c1b4bf4ade2c956c0c2146c59a9d7fcb62",
                     "512463e59dc3677ce8fcbfaf1a06a52956f9de09addc63ca6df26a0fc731d49c"),
    "209-stellar.1": ("df13d512b7d24f260c86999886825783aa257a5c5e5230eba0b77c5a6e428a74",
                     "f9e5cd6510f021be196f5d1894dad13d2e01957253b79fbbd44f4262d0a01ed8",
                     "0816aaa4ad3b5e5bc15407d0d7694236cd7377fd6f1f8e9a9744f4a45ba5bd01"),
}
REFIT = ("config/openloader/packs/atmx_aurora_bow_refitting/"
         "data/atmx_aurora_bows/recipe/refit_seeker_bow.json")
REFIT_PIN = "4316a0e490ea42f915bd9b9642dd1c5f2c5f8098a5a8e6c9a1fe4664fe27f76d"
SEEKER = "twilightforest:seeker_bow"
BOW_TAG = "data/minecraft/tags/item/enchantable/bow.json"
QUEEN_LOOT = "data/twilightforest/loot_table/entities/snow_queen.json"
PLAGUE_ENCHANTMENT = "data/tombstone/enchantment/plague_bringer.json"
PLAGUE_TAG = "data/tombstone/tags/item/enchantable/any_weapon.json"


def digest(payload):
    return sha256(payload).hexdigest()


def exact_profiles():
    records = {}
    for label, (client_pin, server_pin, lock_pin) in PAIRS.items():
        version = "0.1.0-dev.integrated." + label
        folder = ROOT / "testing/packaged-candidates" / version
        client = folder / "ATM10-Expanded-Client.zip"
        server = folder / "ATM10-Expanded-Server.zip"
        require((file_hash(client), file_hash(server)) == (client_pin, server_pin), f"Exact archive pair {version}")
        with ZipFile(client) as c, ZipFile(server) as s:
            prefix = "overrides/atm10-expanded/"
            raw = s.read("release-lock.json")
            require(digest(raw) == lock_pin and c.read(prefix + "release-lock.json") == raw, f"Exact lock {version}")
            lock = json.loads(raw)
            require((lock["version"], lock["minecraft"], lock["neoforge"])
                    == (version, "1.21.1", "21.1.266"), f"Selected baseline {version}")
            jars = locked_jars(lock)
            require(all(jars.get(name) == pin for name, pin in PROVIDERS.items()), f"Exact providers {version}")
            require(ARTIFACT not in jars, f"Separate addition {version}")
            for member, pin in ((REFIT, REFIT_PIN), ("mods/" + PLAGUE, PROVIDERS[PLAGUE])):
                evidence = s.read("overlay/" + member)
                require(digest(evidence) == pin and c.read(prefix + "overlay/" + member) == evidence,
                        f"Exact shared {member}")
                if member == REFIT:
                    recipe = json.loads(evidence)
                    require(recipe["result"] == {"id": SEEKER, "count": 1}
                            and recipe["template"]["item"] == "twilightforest:ice_bomb"
                            and recipe["base"]["item"] == "twilightforest:triple_bow"
                            and recipe["addition"]["item"] == "twilightforest:alpha_yeti_fur", "Exact smithing costs")
                else:
                    base = evidence
        records[version] = {"client_sha256": client_pin, "server_sha256": server_pin, "lock_sha256": lock_pin}
    return records, base


def verify_data(pubs):
    raw = {}
    for name, mod, version, resources in (
        (TWILIGHT, "twilightforest", "4.8.3345", (BOW_TAG, QUEEN_LOOT)),
        (TOMBSTONE, "tombstone", "9.5.6", (PLAGUE_ENCHANTMENT, PLAGUE_TAG)),
    ):
        with ZipFile(pubs[name]) as jar:
            metadata = tomllib.loads(jar.read(META).decode())
            require(any(row["modId"] == mod and row["version"] == version for row in metadata["mods"]),
                    "Exact local publisher metadata")
            raw.update({path: jar.read(path) for path in resources})
    resources = {path: json.loads(payload) for path, payload in raw.items()}
    require(SEEKER in resources[BOW_TAG]["values"]
            and "#minecraft:enchantable/bow" in {row["id"] for row in resources[PLAGUE_TAG]["values"]},
            "Stock enchantment item eligibility")
    enchantment = resources[PLAGUE_ENCHANTMENT]
    require(enchantment["slots"] == ["mainhand"]
            and enchantment["supported_items"] == "#tombstone:enchantable/any_weapon"
            and len(enchantment["effects"]["minecraft:post_attack"]) == 1, "Existing native effect identity")
    loot = next(pool for pool in resources[QUEEN_LOOT]["pools"] if pool["name"] == "snow_queen_bows")
    require({row["name"] for row in loot["entries"]} == {SEEKER, "twilightforest:triple_bow"},
            "Original Snow Queen bow choices")
    return {path: digest(payload) for path, payload in raw.items()} | {REFIT: REFIT_PIN}


def ordered(body, *strings):
    index = 0
    for token in strings:
        found = body.find(token, index)
        require(found >= index, f"Missing or out-of-order native clue {token}")
        index = found + len(token)


def inspect(target, path, work, *flags):
    return invoke("javap", "-p", *flags, "-classpath", path, target, cwd=work)


def verify_native(cp, pubs, work):
    bow = inspect("net.minecraft.world.item.BowItem", cp, work, "-c", "-v")
    release = split(bow, "public void releaseUsing(")
    ordered(release, "Player.getProjectile:", "getUseDuration:", "EventHooks.onArrowLoose:", "getPowerForTime:",
            "Method draw:", "Method shoot:")
    require("net/minecraft/world/item/BowItem.draw:" in bow, "Exact BowItem INVOKESTATIC constant-pool owner")
    projectile = inspect("net.minecraft.world.item.ProjectileWeaponItem", cp, work, "-c", "-l")
    shoot = split(projectile, "protected void shoot(")
    ordered(shoot, "createProjectile:", "shootProjectile:", "ServerLevel.addFreshEntity:", "ItemStack.hurtAndBreak:")
    require(shoot.count("ServerLevel.addFreshEntity:") == 1 and re.search(r"(?m)^\s*\d+\s+\d+\s+14\s+\S+\s+I$", shoot),
            "Single native spawn and exact local slot 14")
    require(re.search(r"(?m)^\s*0\s+\d+\s+8\s+\S+\s+Z$", shoot), "Exact boolean full draw parameter index")
    use = split(projectile, "protected static net.minecraft.world.item.ItemStack useAmmo(")
    ordered(use, "EnchantmentHelper.processAmmoUse:", "INTANGIBLE_PROJECTILE:", "ItemStack.split:")
    draw = split(projectile, "protected static java.util.List<net.minecraft.world.item.ItemStack> draw(")
    ordered(draw, "processProjectileCount:", "ItemStack.copy:", "ifne", "ifle", "Method useAmmo:")
    require(draw.count("Method useAmmo:") == 1, "First paid projectile and free secondary branches")
    arrow = inspect("net.minecraft.world.entity.projectile.AbstractArrow", cp, work, "-c")
    impact = split(arrow, "protected void onHitEntity(")
    ordered(impact, "DamageSources.arrow:", "Entity.hurt:", "ifeq", "doPostAttackEffectsWithItemSource:")
    require("firedFromWeapon:" in split(arrow, "public net.minecraft.world.item.ItemStack getWeaponItem(")
            and "pickupItemStack:" in split(arrow, "public net.minecraft.world.item.ItemStack getPickupItemStackOrigin("),
            "Native fired bow and carried ammunition")
    seeker = inspect("twilightforest.item.SeekerBowItem", pubs[TWILIGHT], work, "-c")
    require("extends net.minecraft.world.item.BowItem" in seeker and "void releaseUsing(" not in seeker,
            "Seeker uses real inherited BowItem release")
    ordered(split(seeker, "public net.minecraft.world.entity.projectile.AbstractArrow customArrow("),
            "class twilightforest/entity/projectile/SeekerArrow", "ItemStack.copyWithCount:",
            'SeekerArrow."<init>":')
    flight = inspect("twilightforest.entity.projectile.SeekerArrow", pubs[TWILIGHT], work, "-c")
    ordered(split(flight, "protected void onHitEntity("), "iconst_0", "setCritArrow:", "TFArrow.onHitEntity:")
    parent = inspect("twilightforest.entity.projectile.TFArrow", pubs[TWILIGHT], work, "-c")
    require("extends net.minecraft.world.entity.projectile.AbstractArrow" in parent and "void onHitEntity(" not in parent,
            "Seeker delegates directly to the native accepted-hit scope")
    triple = inspect("twilightforest.item.TripleBowItem", pubs[TWILIGHT], work, "-c")
    require("void releaseUsing(" in triple and "INTANGIBLE_PROJECTILE:" in triple, "Native Triple Bow stays separate")
    listener = inspect("net.minecraft.server.network.ServerGamePacketListenerImpl", cp, work, "-c")
    ordered(split(listener, "public void handlePlayerAction("),
            "PacketUtils.ensureRunningOnSameThread:", "getAction:", "ServerPlayer.releaseUsingItem:")
    living = inspect("net.minecraft.world.entity.LivingEntity", cp, work, "-c")
    ordered(split(living, "public void releaseUsingItem("),
            "EventHooks.onUseItemStop:", "ItemStack.releaseUsing:", "stopUsingItem:")
    original = inspect("atm10expanded.combat.mixin.ArrowPlagueImpactMixin", pubs[PLAGUE], work, "-p", "-c", "-v")
    ordered(split(original, "private boolean atmx$captureArrowDamage("), "Operation.call:", "Float.isFinite:", "LocalBooleanRef.set:")
    ordered(split(original, "private void atmx$approveArrowEffect("), "LocalBooleanRef.get:", "PlagueProjectile.impact:")
    gate = inspect("atm10expanded.combat.PlagueProjectile", pubs[PLAGUE], work, "-c")
    require("PlagueHitEligibility.duringAttack:" in split(gate, "public static void impact("), "Selected live gate owner")


def verify_candidate(candidate, files, work):
    with ZipFile(candidate) as jar:
        require(jar.testzip() is None and {name: jar.read(name) for name in jar.namelist()} == files,
                "Deterministic private output")
    metadata = tomllib.loads(files[META].decode())
    dependencies = {row["modId"]: row["versionRange"] for row in metadata["dependencies"][MOD] if row["side"] == "BOTH"}
    require(metadata["mods"][0]["modId"] == MOD and metadata["mods"][0]["version"] == "0.1.0"
            and dependencies == {"minecraft": "[1.21.1]", "neoforge": "[21.1.266]", "twilightforest": "[4.8.3345]",
                                 "tombstone": "[9.5.6]", "atmxplaguehit": "[0.1.3]"}, "Exact shared metadata")
    config = json.loads(files[CONFIG])
    reserved = config["package"].replace(".", "/") + "/"
    require({name for name in files if name.startswith(reserved)}
            == {reserved + mixin + ".class" for mixin in config["mixins"]},
            "Mixin namespace contains only declared mixins")
    for mixin in config["mixins"]:
        if mixin == "SeekerArrowCarrierMixin":
            continue
        compiled = inspect(config["package"] + "." + mixin, candidate, work, "-v")
        require(compiled.count("require=1") == compiled.count("allow=1") == 1, "Exact one required hook for " + mixin)
    bridge = inspect(PKG + ".SeekerDelivery", candidate, work, "-c")
    ordered(split(bridge, "public static boolean approve("),
            "atmx$takeSeekerShot:", "DamageTypes.ARROW:", "getDirectEntity:", "getOwner:", "WeakReference.get:",
            "playingSurvival:", "getWeaponItem:", "plagueRank:", "PlagueHitEligibility.duringAttack:")


def argsfile(filename, entries):
    values = (entry.as_posix() if isinstance(entry, Path) else entry for entry in entries)
    filename.write_text("\n".join(f'"{value}"' for value in values) + "\n", encoding="utf-8")
    return "@" + str(filename)


def main():
    profiles, base_gate = exact_profiles()
    original = ROOT / "downloads/ServerFiles-8.6/mods"
    providers = {name: original / name for name in (TWILIGHT, TOMBSTONE)}
    for name, path in providers.items():
        require(file_hash(path) == PROVIDERS[name], f"Exact source JAR {name}")
    resources = verify_data(providers)
    require(OUT.resolve() == OUT, "Use the isolated owned output path")
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUT) as scratch:
        work = Path(scratch)
        providers[PLAGUE] = work / PLAGUE
        providers[PLAGUE].write_bytes(base_gate)
        cp = os.pathsep.join([*(path.as_posix() for path in providers.values()), classpath(work)])
        verify_native(cp, providers, work)

        production, fixture = work / "production", work / "fixture"
        production.mkdir()
        fixture.mkdir()
        flags = ("--release", 21, "-proc:none", "-encoding", "UTF-8")
        sources = (*sorted((HERE / "mixin").glob("*.java")), HERE / "SeekerDelivery.java")
        invoke("javac", argsfile(work / "compile.args", (*flags, "-classpath", cp, "-d", production, *sources)), cwd=work)
        files = {path.relative_to(production).as_posix(): path.read_bytes() for path in production.rglob("*.class")}
        files.update({META: (HERE / "neoforge.mods.toml").read_text(encoding="utf-8").encode(),
                      CONFIG: (HERE / CONFIG).read_text(encoding="utf-8").encode()})
        candidate = work / ARTIFACT
        write_zip(candidate, files)
        validate_cp = os.pathsep.join((candidate.as_posix(), cp))
        verify_candidate(candidate, files, work)
        invoke("javac", argsfile(work / "fixture.args",
            (*flags, "-classpath", validate_cp, "-d", fixture, HERE / "NativeFixture.java")), cwd=work)
        result = invoke("java", argsfile(work / "run.args",
            ("-Xmx256m", "-classpath", os.pathsep.join((fixture.as_posix(), validate_cp)), PKG + ".NativeFixture")), cwd=work)
        proof, = [line for line in result.splitlines() if line.startswith("PASS ")]
        payload = candidate.read_bytes()

    evidence = {"requirement": "COMBAT-05", "mod_id": MOD, "version": "0.1.0", "side": "BOTH",
                "artifact": ARTIFACT, "artifact_sha256": digest(payload), "exact_profiles": profiles,
                "providers_sha256": PROVIDERS, "native_resources_sha256": resources,
                "source_sha256": {path.relative_to(HERE).as_posix(): digest(path.read_bytes())
                                  for path in sorted(path for path in HERE.rglob("*") if path.is_file())},
                "fixture": proof, "minecraft_launched": False, "live_mixin_application_verified": False}
    receipt = (json.dumps(evidence, indent=2, sort_keys=True) + "\n").encode()
    for name, data in ((ARTIFACT, payload), ("verification.json", receipt)):
        target = OUT / name
        require(target.resolve() == target, f"Expected local artifact for {name}")
        if target.exists():
            require(target.read_bytes() == data, f"Frozen artifact or evidence differs for {name}")
        else:
            with target.open("xb") as stream:
                stream.write(data)
        print(name, digest(data))
    print(proof)


if __name__ == "__main__":
    main()
