"""Build and verify the data-only Wither Ward (GEAR-03 / ENCH-04 wither family) against all four Integrated.214 pairs.

Run from the workspace root: py -3.13 -B development/experiments/claude-lead216-gear03/build.py
The packaged candidates are opened read-only. Output goes only to testing/claude-lead216-gear03/wither-ward-build/.
Minecraft is never launched; the Java fixture decodes the pack with the real 1.21.1 codecs on a detached classpath.
"""

from collections import defaultdict
from hashlib import sha256 as hash_bytes
from io import BytesIO
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
PACK = SOURCE / "pack"
BUILD = ROOT / "testing/claude-lead216-gear03/wither-ward-build"
OUTPUT = "atmx-wither-ward-0.1.0.zip"
# Reuse the established ward helpers (pins of the original archives, detached classpath and javap readers).
IMPACT = run_path(str(SOURCE.parent / "elytra-impact-ward/build.py"))
ARCANE, BASE, FROST, NATIVE = (IMPACT[key] for key in ("ARCANE", "BASE", "FROST", "NATIVE"))
PROVIDERS = IMPACT["PROVIDERS"]  # OpenLoader, Apothic Attributes/Enchanting, Progressive Anvils, Placebo, CEI, IF
CEI_CONFIG = IMPACT["CEI_CONFIG"]
PAIRS = {  # release-lock.json, server ZIP, client ZIP
    "214": ("10d7b3158ab0116ea25573bc8f6a78b8ab351ebcabc399b69e18db7c84546d37",
            "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd",
            "e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b"),
    "214-mobility.1": ("4a1dd0999276b9d736da8640ba2b5a2e5f3ed5bc1348b133dcd71694f74f5dfb",
                       "6a0e7fa3f4f4b880b1f813ea9645446bb981f071eba6839390bca12f5f5e8d29",
                       "cb815c7bb2c61ea7815d59abd27d72d6505198b109270c371204d558b970ad17"),
    "214-skyfall.1": ("5bd2f5b305c19a77406105fb8f957632a091dff59e038b54d4f604242e415002",
                      "6838960e519c1e06c95d342bc8f9918abd1a01fc428d1088e052f1cee37e1963",
                      "8a6e569e46e525e77ad8e85ff84f96255cb33e384c9f445e78d7067f55f504ee"),
    "214-stellar.1": ("635a767fcaee4250da3535dcfb542daa0cc7413aac1327d860a9ea14178e337a",
                      "2c41b2946d1d5998ba23817869246a3caa534f86b5bb069036b2cf308a57dbdc",
                      "df4bd8dea9b81eaf537efcf19d4e8dfcb715df53c3d8e52e459e8ca6dbcdba41"),
}
NAMESPACE = "atmxwitherward"
PACK_FOLDER = "atmx_wither_ward"
DATA = "data/" + NAMESPACE + "/"
WARD = NAMESPACE + ":wither_ward"
WARD_TAG = NAMESPACE + ":warded_wither"
BYPASSES = {"minecraft:bypasses_enchantments", "minecraft:bypasses_effects", "minecraft:bypasses_invulnerability"}
# The exact resolved identity set on every Integrated.214 variant: Wither effect ticks and the Wither's skulls.
EXPECTED_WARDED = {"minecraft:wither", "minecraft:wither_skull"}
EXPECTED_GUARDED = set()
# Registered neighbours the fixture proves stay outside the ward (Arcane Ward owns magic; breath and sonic stay native).
GATE_RAINS = {"minecraft:dragon_breath", "minecraft:magic", "minecraft:indirect_magic"}
EXCLUDED = GATE_RAINS | {"minecraft:sonic_boom", "minecraft:out_of_world", "minecraft:generic_kill"}
# The chestplate is shared with the packaged Arcane Ward (magic family); both effect-damage wards fit one piece.
ARCANE_ENCH = "overlay/config/openloader/packs/atmx_arcane_ward/data/atmxarcaneward/enchantment/arcane_ward.json"
ARCANE_ENCH_SHA = "942bb0172c11158485fccf20bb50d23247022c435846234f3d85c5e4c60ea893"
ARCANE_TAG = "overlay/config/openloader/packs/atmx_arcane_ward/data/atmxarcaneward/tags/damage_type/warded_magic.json"
ARCANE_TAG_SHA = "0c7b93130f07ec9c7421edb4cb602ea6deb27c4f523dd1cee74214a2ed3684ad"
RECIPE_INPUTS = (b"minecraft:wither_skeleton_skull", b"minecraft:bone_block")


def digest(raw):
    return hash_bytes(raw).hexdigest()


def require(condition, note):
    if not condition:
        raise ValueError(note)


def scan(archive, rows, nested=False):
    """Collect damage types, damage/enchantment tags and recipe-collision witnesses from one payload."""
    for entry in archive.namelist():
        lowered = entry.lower()
        require(DATA not in "/" + lowered and "/" + PACK_FOLDER + "/" not in "/" + lowered,
                "The Wither Ward namespace or pack folder already exists in a selected payload: " + entry)
        if entry.endswith(".js") and "/server_scripts/" in entry:
            raw = archive.read(entry)
            require(NAMESPACE.encode() not in raw, "A server script changes the ward: " + entry)
        if not entry.endswith(".json") or "data/" not in entry:
            continue
        key = entry.split("data/", 1)[1]
        for kind in ("damage_type", "enchantment"):
            marker = "/tags/" + kind + "/"
            if marker in key:
                namespace, name = key.split(marker, 1)
                rows["tags_" + kind].append((namespace + ":" + name.removesuffix(".json"), entry,
                                             json.loads(archive.read(entry)), ""))
        if "/damage_type/" in key and "/tags/" not in key:
            namespace, name = key.split("/damage_type/", 1)
            rows["damage_types"][namespace + ":" + name.removesuffix(".json")] = json.loads(archive.read(entry))
        if "/recipe/" in key or "/recipes/" in key:
            raw = archive.read(entry)
            if all(item in raw for item in RECIPE_INPUTS):
                rows["recipe_collisions"].append(entry)
        if key.endswith("/printing/enchanted_book/custom_cost.json"):
            require(WARD not in json.dumps(json.loads(archive.read(entry))), "A provider overrides the ward's printing price")
    if nested and "META-INF/jarjar/metadata.json" in archive.namelist():
        for row in json.loads(archive.read("META-INF/jarjar/metadata.json"))["jars"]:
            with ZipFile(BytesIO(archive.read(row["path"]))) as child:
                scan(child, rows, True)


def empty_rows():
    return {"tags_damage_type": [], "tags_enchantment": [], "damage_types": {}, "recipe_collisions": []}


def merge(target, extra):
    for key, value in extra.items():
        if isinstance(value, dict):
            target[key].update(value)
        else:
            target[key].extend(value)


def own_tag_rows():
    raw = (PACK / DATA / "tags/damage_type/warded_wither.json").read_bytes()
    return [(WARD_TAG, "pack", json.loads(raw), digest(raw))]


def verify_selection(rows):
    graph = ARCANE["tag_links"](rows["tags_damage_type"] + own_tag_rows())
    warded = ARCANE["resolve_upper_bound"](graph, WARD_TAG)
    require(warded == EXPECTED_WARDED, "The resolved warded identities changed: " + repr(sorted(warded ^ EXPECTED_WARDED)))
    missing = sorted(name for name in warded | GATE_RAINS if name not in rows["damage_types"])
    require(not missing, "A warded identity has no registered damage type: " + repr(missing))
    bypassing = set().union(*(ARCANE["resolve_upper_bound"](graph, key) for key in BYPASSES))
    require(warded & bypassing == EXPECTED_GUARDED, "Bypass overlap changed: " + repr(sorted(warded & bypassing)))
    require(not warded & EXCLUDED, "A deliberately excluded damage source is warded")
    enchantments = ARCANE["tag_links"](rows["tags_enchantment"])
    reaching = sorted(key for key in enchantments if WARD in ARCANE["resolve_upper_bound"](enchantments, key))
    require(not reaching, "A selected enchantment tag (table, trade, loot, exclusive set) reaches the ward: " + repr(reaching))
    require(not rows["recipe_collisions"], "Another recipe uses the same distinctive inputs: " + repr(rows["recipe_collisions"]))
    return {"damage_tags_bound": len(graph), "enchantment_tags_bound": len(enchantments),
            "damage_types_registered": len(rows["damage_types"]), "warded": sorted(warded),
            "guarded_by_bypass_predicate": sorted(warded & bypassing)}


def exact_pairs(work, original_server, original_client, assets):
    profiles, providers, cache = {}, {}, {}
    base = empty_rows()
    for native in (original_server, original_client):
        raw = native.read(("overrides/" if native == original_client else "") + CEI_CONFIG)
        require(digest(raw) == "4729ab25e29a25514f8e00c3be6fd4a4712e956a6388d0a1d4a9f8659f205ae7"
                and tomllib.loads(raw.decode())["kinetics"]["fluids"]["printingEnchantedBookCostMultiplier"] == 1.0,
                "The original CEI printing multiplier changed")
        scan(native, base)
    with ZipFile(assets) as stock:
        scan(stock, base)
    resolved = {}
    for suffix, pin in PAIRS.items():
        version = "0.1.0-dev.integrated." + suffix
        pack = ARCANE["read_package"](ROOT / "testing/packaged-candidates" / version)
        ARCANE["verify_lock"](version, pack, pin)
        hashes = ARCANE["locked_jars"](pack.lock)
        require(all(hashes.get(name) == expected for name, expected in PROVIDERS.items()), "A required native provider changed")
        originals = {Path(row["path"]).name: row["path"] for row in pack.lock["baseline_server_jars"]}
        additions = {row["filename"]: row for row in (*pack.lock["additions"], *pack.lock["replacements"]) if row["server"]}
        selected = empty_rows()
        merge(selected, base)
        with ZipFile(pack.directory / "ATM10-Expanded-Server.zip") as server, ZipFile(
                pack.directory / "ATM10-Expanded-Client.zip") as client:
            for archive in (server, client):
                require(not any(member.endswith((CEI_CONFIG, ARCANE["SAVED_CONFIG"])) for member in archive.namelist()),
                        "An effective CEI or Apothic Attributes config overrides the bound default")
                scan(archive, selected)
            for name, expected in sorted(hashes.items()):
                key = (name, expected)
                if key not in cache:
                    raw = (ARCANE["payload"](additions[name], client, server)[0] if name in additions
                           else original_server.read(originals[name]))
                    require(digest(raw) == expected, "Different selected provider bytes " + name)
                    rows = empty_rows()
                    with ZipFile(BytesIO(raw)) as jar:
                        scan(jar, rows, True)
                    cache[key] = rows
                    if name in PROVIDERS:
                        path = work / name
                        path.write_bytes(raw)
                        providers[name] = path
                merge(selected, cache[key])
        report = verify_selection(selected)
        for name in EXPECTED_WARDED | GATE_RAINS:
            body = selected["damage_types"][name]
            require(resolved.setdefault(name, body) == body, "A warded damage type differs between variants: " + name)
        profiles[version] = {"archives_sha256": pack.sums, "lock_sha256": pin[0], "server_jars": len(hashes), **report}
        print("PASS resolved wither identities, excluded neighbours and selectors " + version)
    return profiles, providers, resolved


def verify_stock(assets, libraries, providers):
    javap, body, ordered = (NATIVE[key] for key in ("javap", "body", "ordered"))
    mappings = next(path for path in libraries if path.name.endswith("-srg.jar"))
    damage = javap(mappings, "net.minecraft.world.damagesource.DamageSources")
    require("DamageSources" in damage, "Native damage sources missing")
    living = javap(mappings, "net.minecraft.world.entity.LivingEntity")
    ordered(body(living, "float getDamageAfterMagicAbsorb("), "DamageTypeTags.BYPASSES_EFFECTS",
            "DamageTypeTags.BYPASSES_ENCHANTMENTS", "EnchantmentHelper.getDamageProtection")
    effect = javap(mappings, "net.minecraft.world.effect.WitherMobEffect")
    require("DamageSources.wither:" in body(effect, "boolean applyEffectTick("), "Wither effect ticks no longer use minecraft:wither")
    skull = javap(mappings, "net.minecraft.world.entity.projectile.WitherSkull")
    require("DamageSources.witherSkull:" in body(skull, "void onHitEntity("), "Wither skulls no longer use minecraft:wither_skull")
    attrs = javap(providers[FROST["ATTRIBUTES"]], "dev.shadowsoffire.apothic_attributes.ALConfig")
    require("1 - min(0.025 * protPoints, 0.85)" in attrs, "Apothic protection formula changed")
    anvils = javap(providers[FROST["ANVIL"]], "org.atm10expanded.anvils.ProgressiveAnvils")
    require("originalMaximum" in anvils and "permitsExceptionalPair" in anvils, "Progressive Anvils authority missing")
    apothic = javap(providers[FROST["APOTHIC"]], "dev.shadowsoffire.apothic_enchanting.table.ApothEnchantmentHelper")
    ordered(body(apothic, "boolean lambda$getPossibleEnchantments$0("), "IN_ENCHANTING_TABLE", "treasure:", "TREASURE")
    loader = javap(providers[FROST["OPENLOADER"]], "net.darkhax.openloader.common.impl.OpenLoader")
    require("PackType.SERVER_DATA" in loader, "Native data loader missing")
    sources = {}
    with ZipFile(assets) as stock:
        for name, check in (("data/minecraft/recipe/netherite_scrap.json",
                             lambda data: data["ingredient"] == {"item": "minecraft:ancient_debris"}),
                            ("data/minecraft/recipe/bone_block.json",
                             lambda data: data["key"]["#"] == {"item": "minecraft:bone_meal"}),
                            ("data/minecraft/loot_table/entities/wither_skeleton.json",
                             lambda data: "minecraft:wither_skeleton_skull" in json.dumps(data)),
                            ("data/minecraft/damage_type/wither.json",
                             lambda data: data["message_id"] == "wither"),
                            ("data/minecraft/damage_type/wither_skull.json",
                             lambda data: data["message_id"] == "witherSkull")):
            raw = stock.read(name)
            require(check(json.loads(raw)), "Native source changed: " + name)
            sources[name] = digest(raw)
    return sources


def main():
    require(BUILD.resolve() == BUILD, "Expected isolated output")
    original = ARCANE["SERVER"]
    original_client = ROOT / "downloads/All-the-Mods-10-8.6.zip"
    require(ARCANE["sha256"](original) == ARCANE["EXPECTED_SERVER"]
            and ARCANE["sha256"](original_client) == "752d966cbf3b0f73e76bff21eb79723a7fca71671ceca308f537d6dc41501c1d",
            "Wrong original archive pair")
    profile = BASE["OLD"]["PROFILE"]
    assets = BASE["pin"](profile / "libraries/net/minecraft/server/1.21.1-20240808.144430" / FROST["ASSETS"], FROST["ASSETS_SHA"])
    files = {p.relative_to(PACK).as_posix(): p.read_bytes() for p in PACK.rglob("*") if p.is_file()}
    allowed = {"pack.mcmeta", *(DATA + name for name in ("enchantment/wither_ward.json", "recipe/wither_ward_book.json",
               "tags/damage_type/warded_wither.json", "advancement/recipes/equipment/wither_ward_book.json"))}
    require(files.keys() == allowed and json.loads(files["pack.mcmeta"])["pack"]["pack_format"] == 48, "Data scope differs")
    BUILD.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="wither-ward-", dir=BUILD) as folder, ZipFile(original) as native, ZipFile(original_client) as client:
        work = Path(folder)
        profiles, providers, modded = exact_pairs(work, native, client, assets)
        libraries = BASE["classpath"](work)
        stock = verify_stock(assets, libraries, providers)
        archive = work / OUTPUT
        ARCANE["write_zip"](archive, files)
        damage_input = work / "warded-damage-types.json"
        damage_input.write_text(json.dumps({"warded": {name: modded[name] for name in sorted(EXPECTED_WARDED)},
                                            "excluded": {name: modded[name] for name in sorted(GATE_RAINS)}}, sort_keys=True))
        with ZipFile(ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.214/ATM10-Expanded-Server.zip") as server:
            arcane_raw, arcane_tag_raw = server.read(ARCANE_ENCH), server.read(ARCANE_TAG)
        require(digest(arcane_raw) == ARCANE_ENCH_SHA and digest(arcane_tag_raw) == ARCANE_TAG_SHA,
                "The packaged Arcane Ward changed")
        require(set(json.loads(arcane_tag_raw)["values"]) == {"minecraft:magic", "minecraft:indirect_magic"},
                "Arcane Ward no longer owns exactly the magic types")
        arcane = work / "arcane_ward.json"
        arcane.write_bytes(arcane_raw)
        entries = (*providers.values(), *libraries, assets)
        classes = BASE["compile_sources"](work, entries, [SOURCE / "NativeWitherReadback.java"])
        cp = os.pathsep.join(str(entry) for entry in (classes, *entries))
        fixture = subprocess.run([BASE["JAVA"], "-classpath", cp, "NativeWitherReadback", str(archive), str(assets),
                                  str(damage_input), str(arcane)], cwd=work, capture_output=True, text=True, timeout=60)
        passed = [line for line in fixture.stdout.splitlines() if line.startswith("PASS ")]
        require(fixture.returncode == 0 and len(passed) == 1, fixture.stdout + fixture.stderr)
        result = archive.read_bytes()
    report = {"requirements": ["GEAR-03", "ENCH-04", "COMBAT-03"], "artifact": OUTPUT, "artifact_sha256": digest(result),
              "version": "0.1.0", "side": "client-and-server", "paired_profiles": profiles,
              "providers_sha256": PROVIDERS, "vanilla_assets_sha256": FROST["ASSETS_SHA"],
              "native_stock_sha256": stock, "enchantment": WARD, "eligible_item": "minecraft:netherite_chestplate",
              "slot": "chest", "shares_item_with": ["atmxarcaneward:arcane_ward"], "sibling_ward_sha256": ARCANE_ENCH_SHA, "warded_damage_tag": WARD_TAG, "excluded_by_design": sorted(EXCLUDED),
              "enchantment_protection_points": 6, "native_printing_xp": 37, "native_rank_one_min_cost": 15,
              "mixin_targets": [], "new_registry_ids": [WARD], "new_recipe_ids": [NAMESPACE + ":wither_ward_book"],
              "fixture": passed[0], "minecraft_launched": False,
              "sources_sha256": {name: digest((SOURCE / name).read_bytes()) for name in ("build.py", "NativeWitherReadback.java")},
              "members_sha256": {member: digest(raw) for member, raw in sorted(files.items())}}
    ARCANE["freeze"](BUILD / OUTPUT, result)
    ARCANE["freeze"](BUILD / "verification.json", (json.dumps(report, sort_keys=True, indent=2) + "\n").encode())
    print(passed[0])
    print("PASS exact Wither Ward " + report["artifact_sha256"])


if __name__ == "__main__":
    main()
