"""Build and verify the data-only Corrosion Ward (ENCH-04 corrosion family) against all four Integrated.211 pairs.

Run from the workspace root: py -3.13 -B development/experiments/claude-lead211-enchanting-corrosion-ward/build.py
The packaged candidates are opened read-only. Output goes only to testing/claude-lead211-enchanting/corrosion-ward-build/.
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
BUILD = ROOT / "testing/claude-lead211-enchanting/corrosion-ward-build"
OUTPUT = "atmx-corrosion-ward-0.1.0.zip"
# Reuse the established ward helpers (pins of the original archives, detached classpath and javap readers).
IMPACT = run_path(str(SOURCE.parent / "elytra-impact-ward/build.py"))
ARCANE, BASE, FROST, NATIVE = (IMPACT[key] for key in ("ARCANE", "BASE", "FROST", "NATIVE"))
PROVIDERS = IMPACT["PROVIDERS"]  # OpenLoader, Apothic Attributes/Enchanting, Progressive Anvils, Placebo, CEI, IF
CEI_CONFIG = IMPACT["CEI_CONFIG"]
PAIRS = {  # release-lock.json, server ZIP, client ZIP
    "211": ("36bd9e7ea135bc1794ad3da06f30a75676f746bef78442060726a830c2415b03",
            "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb",
            "34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba"),
    "211-mobility.1": ("337a5af1d7a9b56e51775fca0a9efe29e8471c3c75a114feae69f0ba26eb875c",
                       "563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138",
                       "1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d"),
    "211-skyfall.1": ("7fa884cfd47dc989f38a621ae28f271135293eed6f02766f8c9dcd0eb16f57aa",
                      "0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5",
                      "75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b"),
    "211-stellar.1": ("3dc382d8910c96741c3279bcc1f17a6726eceab34fab666a4f01705919ab997c",
                      "c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43",
                      "d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab"),
}
NAMESPACE = "atmxcorrosionward"
PACK_FOLDER = "atmx_corrosion_ward"
DATA = "data/" + NAMESPACE + "/"
WARD = NAMESPACE + ":corrosion_ward"
WARD_TAG = NAMESPACE + ":warded_corrosion"
BYPASSES = {"minecraft:bypasses_enchantments", "minecraft:bypasses_effects", "minecraft:bypasses_invulnerability"}
# The exact resolved identity set on every Integrated.211 variant: named acid damage from five providers.
EXPECTED_WARDED = {"goety:acid", "immersiveengineering:acid", "nuclearcraft:acid", "pneumaticcraft:etching_acid", "tfmg:acid"}
EXPECTED_GUARDED = set()
# Acid rain is a Twilight Forest progression barrier and an Ad Astra planet hazard; poisons and venom are not corrosion.
GATE_RAINS = {"twilightforest:acid_rain", "ad_astra:acid_rain"}
EXCLUDED = GATE_RAINS | {"goety:venom", "ars_elemental:poison", "eternal_starlight:poison", "irons_spellbooks:poison_cloud",
                         "everythingcopper:copper_poisoning", "minecraft:magic", "minecraft:sonic_boom"}
# The helmet is shared with the packaged Radiation Attenuation; the sibling legs ward is the accepted Shock Ward.
ATTENUATION = "atmx-radiation-attenuation-0.1.0.jar"
ATTENUATION_SHA = "7136e9e695685c2b09edada0f52efe82b0aefc60bf819589f73574f121d089c2"
ATTENUATION_MEMBER = "data/atmxradiationattenuation/enchantment/attenuation.json"
SHOCK = SOURCE.parent / "claude-lead211-enchanting-shock-ward/pack/data/atmxshockward/enchantment/shock_ward.json"
SHOCK_SHA = "a63303615a80954e693ac910f526b2e7578c9dfe7f1a41dbe12d42853e39a1a7"
PROVIDERS = PROVIDERS | {ATTENUATION: ATTENUATION_SHA}
RECIPE_INPUTS = (b"minecraft:honeycomb", b"minecraft:turtle_scute")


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
                "The Corrosion Ward namespace or pack folder already exists in a selected payload: " + entry)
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
    raw = (PACK / DATA / "tags/damage_type/warded_corrosion.json").read_bytes()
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
        print("PASS resolved acid identities, excluded gate rains and selectors " + version)
    return profiles, providers, resolved


def verify_stock(assets, libraries, providers):
    javap, body, ordered = (NATIVE[key] for key in ("javap", "body", "ordered"))
    mappings = next(path for path in libraries if path.name.endswith("-srg.jar"))
    damage = javap(mappings, "net.minecraft.world.damagesource.DamageSources")
    require("DamageSources" in damage, "Native damage sources missing")
    living = javap(mappings, "net.minecraft.world.entity.LivingEntity")
    ordered(body(living, "float getDamageAfterMagicAbsorb("), "DamageTypeTags.BYPASSES_EFFECTS",
            "DamageTypeTags.BYPASSES_ENCHANTMENTS", "EnchantmentHelper.getDamageProtection")
    turtle = javap(mappings, "net.minecraft.world.entity.animal.Turtle")
    require("Items.TURTLE_SCUTE:" in body(turtle, "void ageBoundaryReached("), "The Turtle Scute growth source changed")
    hive = javap(mappings, "net.minecraft.world.level.block.BeehiveBlock")
    require("Items.HONEYCOMB:" in body(hive, "void dropHoneycomb("), "The Honeycomb harvest source changed")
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
                            ("data/minecraft/enchantment/respiration.json",
                             lambda data: "exclusive_set" not in data),
                            ("data/minecraft/enchantment/aqua_affinity.json",
                             lambda data: "exclusive_set" not in data)):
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
    allowed = {"pack.mcmeta", *(DATA + name for name in ("enchantment/corrosion_ward.json", "recipe/corrosion_ward_book.json",
               "tags/damage_type/warded_corrosion.json", "advancement/recipes/equipment/corrosion_ward_book.json"))}
    require(files.keys() == allowed and json.loads(files["pack.mcmeta"])["pack"]["pack_format"] == 48, "Data scope differs")
    BUILD.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="corrosion-ward-", dir=BUILD) as folder, ZipFile(original) as native, ZipFile(original_client) as client:
        work = Path(folder)
        profiles, providers, modded = exact_pairs(work, native, client, assets)
        libraries = BASE["classpath"](work)
        stock = verify_stock(assets, libraries, providers)
        archive = work / OUTPUT
        ARCANE["write_zip"](archive, files)
        damage_input = work / "warded-damage-types.json"
        damage_input.write_text(json.dumps({"warded": {name: modded[name] for name in sorted(EXPECTED_WARDED)},
                                            "excluded": {name: modded[name] for name in sorted(GATE_RAINS)}}, sort_keys=True))
        shock = SHOCK.read_bytes()
        require(digest(shock) == SHOCK_SHA, "The accepted Shock Ward enchantment changed")
        with ZipFile(providers[ATTENUATION]) as jar:
            attenuation = work / "attenuation.json"
            attenuation.write_bytes(jar.read(ATTENUATION_MEMBER))
        entries = (*providers.values(), *libraries, assets)
        classes = BASE["compile_sources"](work, entries, [SOURCE / "NativeCorrosionReadback.java"])
        cp = os.pathsep.join(str(entry) for entry in (classes, *entries))
        fixture = subprocess.run([BASE["JAVA"], "-classpath", cp, "NativeCorrosionReadback", str(archive), str(assets),
                                  str(damage_input), str(attenuation), str(SHOCK)], cwd=work, capture_output=True, text=True, timeout=60)
        passed = [line for line in fixture.stdout.splitlines() if line.startswith("PASS ")]
        require(fixture.returncode == 0 and len(passed) == 1, fixture.stdout + fixture.stderr)
        result = archive.read_bytes()
    report = {"requirements": ["ENCH-04"], "artifact": OUTPUT, "artifact_sha256": digest(result),
              "version": "0.1.0", "side": "client-and-server", "paired_profiles": profiles,
              "providers_sha256": PROVIDERS, "vanilla_assets_sha256": FROST["ASSETS_SHA"],
              "native_stock_sha256": stock, "enchantment": WARD, "eligible_item": "minecraft:netherite_helmet",
              "slot": "head", "shares_item_with": ["atmxradiationattenuation:attenuation"], "sibling_ward_sha256": SHOCK_SHA, "warded_damage_tag": WARD_TAG, "excluded_by_design": sorted(EXCLUDED),
              "enchantment_protection_points": 6, "native_printing_xp": 37, "native_rank_one_min_cost": 15,
              "mixin_targets": [], "new_registry_ids": [WARD], "new_recipe_ids": [NAMESPACE + ":corrosion_ward_book"],
              "fixture": passed[0], "minecraft_launched": False,
              "sources_sha256": {name: digest((SOURCE / name).read_bytes()) for name in ("build.py", "NativeCorrosionReadback.java")},
              "members_sha256": {member: digest(raw) for member, raw in sorted(files.items())}}
    ARCANE["freeze"](BUILD / OUTPUT, result)
    ARCANE["freeze"](BUILD / "verification.json", (json.dumps(report, sort_keys=True, indent=2) + "\n").encode())
    print(passed[0])
    print("PASS exact Corrosion Ward " + report["artifact_sha256"])


if __name__ == "__main__":
    main()
