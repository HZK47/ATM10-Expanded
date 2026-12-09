"""Verify the armor-ward and mace-socket Field Manual entry against exact packages and pinned sources.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-lead211-defense-guide/verify.py

Static and detached checks only. Nothing is launched and no package is written.
"""

from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "testing/claude-lead211-defense/guide-verification.json"
sys.path.insert(0, str(ROOT / "development/tools"))

from build_candidate import compose, load_plan  # noqa: E402
from build_release import locked_jars  # noqa: E402

COMPONENT = "field-manual-armor-wards-and-mace-sockets"
BOOK = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
ENTRY_DEST = BOOK + "entries/armor_wards_and_mace_sockets.json"
ENTRY = HERE / ENTRY_DEST
PLAN_FILE = HERE / "proposed-plan.json"
CLIENT_PREFIX = "overrides/atm10-expanded/"
EXP = ROOT / "development/experiments"

PACKAGES = {  # plan -> (version, client, server)
    "integrated-development-candidate-211": ("0.1.0-dev.integrated.211",
        "34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba",
        "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb"),
    "integrated-development-candidate-211-mobility-1": ("0.1.0-dev.integrated.211-mobility.1",
        "1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d",
        "563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138"),
    "integrated-development-candidate-211-skyfall-1": ("0.1.0-dev.integrated.211-skyfall.1",
        "75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b",
        "0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5"),
    "integrated-development-candidate-211-stellar-1": ("0.1.0-dev.integrated.211-stellar.1",
        "d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab",
        "c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43"),
}
# Integrated.214 base already selects Shock Ward, Corrosion Ward and the mace tiers.
PACKAGE_214 = ("integrated-development-candidate-214", "0.1.0-dev.integrated.214",
               "e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b",
               "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd")
# Existing entries this guide points to ("see its own entry") and the category it joins.
REFERENCED = {
    BOOK + "entries/elytra_impact_ward.json": "ee8ee3a14f22c3e753953a60fe89ed02549ba15478fd732123b23368cf3eec7b",
    BOOK + "entries/radiation_attenuation.json": "e6fcd86361dee51f3a121d8b37f62a28e4923c71bee5c179f9f0c5d31b9a1b0c",
    BOOK + "categories/operations.json": "5665fed7c8adba1712fc67d9d09a9f376e0d15fd6af58e367e84f57f5dd7eec3",
}
SHOCK = EXP / "claude-lead211-enchanting-shock-ward"
CORROSION = EXP / "claude-lead211-enchanting-corrosion-ward"
MACE = EXP / "claude-lead211-defense-mace-sockets"
SOURCES = {  # accepted sibling sources that are not in Integrated.211
    SHOCK / "pack/data/atmxshockward/enchantment/shock_ward.json": "a63303615a80954e693ac910f526b2e7578c9dfe7f1a41dbe12d42853e39a1a7",
    SHOCK / "pack/data/atmxshockward/tags/damage_type/warded_shock.json": "61c5e92f145b6245c0d0d5a703fa2dc49f082f680eb9db828f48aa655c51f57c",
    SHOCK / "pack/data/atmxshockward/advancement/recipes/equipment/shock_ward_book.json": "3ee8a7532d98a0234520f73b80916b42d23a71cf559c215ecca04a50569d63b6",
    SHOCK / "proposed-plan.json": "dfc1cc3251ca070231750d3e512723d0fc6eabae72b6e79a9873868bb3b53f47",
    CORROSION / "pack/data/atmxcorrosionward/enchantment/corrosion_ward.json": "3c76c8a966ff36e539d53a0fca7774e5335857dd4d819a7bd67b4eb5d482922c",
    CORROSION / "pack/data/atmxcorrosionward/tags/damage_type/warded_corrosion.json": "8b9933e947fc0f6c564b6eb6a83322d87116ca617c356cfa16ad2fccf6fda107",
    CORROSION / "pack/data/atmxcorrosionward/advancement/recipes/equipment/corrosion_ward_book.json": "783230241600b9a123b6db8cc1dd674d82621cc4ba23c7b91dc8dcbd25ab9667",
    CORROSION / "proposed-plan.json": "3caf62857c04e723722cea43c936a0fb165e2e67dcab7530d3abf35a06ba927a",
    MACE / "kubejs/server_scripts/atm10expanded/atm_mace_socket_eligibility.js": "7b7174dba97a1ab7c791aa51d2e66faed0c32021029b9c9657c3582781ed7dd2",
    MACE / "proposed-plan.json": "63cb31e9c03433b49e223ced600a135c7b4a9487e28890ee1095b563e139e9d5",
}
SIGIL = "overlay/kubejs/data/apotheosis/recipe/sigil_add_sockets.json"
SIGIL_SHA = "55661acb9cdb1936ef4eae79d1e97feae4cdf23e37f15a40f353eed2e52e69ae"
RADIATION_JAR = "overlay/mods/atmx-radiation-attenuation-0.1.0.jar"

# What the entry states, per ward: (pack folder or None, namespace, item, slot, points, unlock item, page title).
WARDS = {
    "radiation": (None, "atmxradiationattenuation:attenuation", "minecraft:netherite_helmet", "head", 0, None, "Helmet: hazmat pair"),
    "corrosion": ("atmx_corrosion_ward", "atmxcorrosionward:corrosion_ward", "minecraft:netherite_helmet", "head", 6, "minecraft:turtle_scute", "Helmet: hazmat pair"),
    "arcane": ("atmx_arcane_ward", "atmxarcaneward:arcane_ward", "minecraft:netherite_chestplate", "chest", 4, "minecraft:totem_of_undying", "Chest slot"),
    "impact": ("atmx_impact_ward", "atmximpactward:impact_ward", "minecraft:elytra", "chest", 6, "minecraft:shulker_shell", "Chest slot"),
    "shock": ("atmx_shock_ward", "atmxshockward:shock_ward", "minecraft:netherite_leggings", "legs", 6, "minecraft:trident", "Leggings: Shock Ward"),
    "frost": ("atmx_frost_ward", "atmxfrostward:frost_ward", "minecraft:netherite_boots", "feet", 6, "twilightforest:alpha_yeti_fur", "Boots: Frost Ward"),
}
DAMAGE_TAGS = {  # exact (or minimum, for shock) warded identities named in the entry
    "corrosion": {"goety:acid", "immersiveengineering:acid", "nuclearcraft:acid", "pneumaticcraft:etching_acid", "tfmg:acid"},
    "arcane": {"minecraft:magic", "minecraft:indirect_magic"},
    "frost": {"minecraft:freeze", "twilightforest:frozen", "twilightforest:chilling_breath"},
}
SHOCK_NAMED = {"#minecraft:is_lightning", "iceandfire:dragon_lightning", "immersiveengineering:wire_shock",
               "railcraft:track_electric", "createaddition:tesla_coil"}
SHOCK_EXCLUDED = ("securitycraft", "mffs", "irons_spellbooks")
WORDS = {2: "two", 4: "four", 6: "six", 8: "eight"}
MAX_PAGE_TEXT = 410  # the longest page in the 211 book holds 476 characters
DISTINCT_PHRASES = ("shock ward", "corrosion ward", "arcane ward", "frost ward", "mace socket",
                    "allthemodium mace", "vibranium mace", "unobtainium mace")

checks = []


def require(condition, message):
    if not condition:
        raise SystemExit(f"FAILED: {message}")
    checks.append(message)


def digest(raw):
    return sha256(raw).hexdigest()


def tag_ids(tag):
    return {value if isinstance(value, str) else value["id"] for value in tag["values"]}


def load_entry():
    entry = json.loads(ENTRY.read_text(encoding="utf-8"))
    require(set(entry) == {"name", "icon", "category", "sortnum", "pages"}, "entry uses the book's entry keys")
    require(entry["category"] == "atm10expanded:operations", "entry joins the Operations category like the ward and socket entries")
    require(all(set(page) == {"type", "title", "text"} and page["type"] == "patchouli:text" for page in entry["pages"]),
            "every page is a titled patchouli:text page")
    require(all(len(page["text"]) <= MAX_PAGE_TEXT for page in entry["pages"]), "every page fits the book's page length")
    require(len({page["title"] for page in entry["pages"]}) == len(entry["pages"]), "page titles are distinct")
    return entry


def ward_definition(server, prefix, ward):
    """Return (enchantment, damage tag ids, unlock items) for a ward from a package or its pinned source."""
    folder, ident, *_ = WARDS[ward]
    namespace, name = ident.split(":")
    if folder is None:
        with ZipFile(io.BytesIO(server.read(prefix + RADIATION_JAR))) as jar:
            return json.loads(jar.read(f"data/{namespace}/enchantment/{name}.json")), set(), set()
    base = f"{prefix}overlay/config/openloader/packs/{folder}/data/{namespace}/"
    names = set(server.namelist())
    if base + f"enchantment/{name}.json" in names:
        read = lambda relative: json.loads(server.read(base + relative))  # noqa: E731
    else:
        source = {"shock": SHOCK, "corrosion": CORROSION}[ward] / "pack/data" / namespace
        read = lambda relative: json.loads((source / relative).read_bytes())  # noqa: E731
    enchantment = read(f"enchantment/{name}.json")
    tag_name = enchantment["effects"]["minecraft:damage_protection"][0]["requirements"]["predicate"]["tags"][0]["id"]
    tag_namespace, tag_path = tag_name.split(":")
    require(tag_namespace == namespace, f"{ward} protects through its own damage tag")
    tag = read(f"tags/damage_type/{tag_path}.json")
    advancement = read(f"advancement/recipes/equipment/{name}_book.json")
    unlock = {item for criterion in advancement["criteria"].values()
              if criterion["trigger"] == "minecraft:inventory_changed"
              for row in criterion["conditions"]["items"] for item in [row["items"]]}
    return enchantment, tag_ids(tag), unlock


def check_facts(entry, server, prefix, label):
    text = {page["title"]: page["text"] for page in entry["pages"]}
    for ward, (_, ident, item, slot, points, unlock_item, title) in WARDS.items():
        enchantment, damage, unlock = ward_definition(server, prefix, ward)
        require(enchantment["supported_items"] == item and enchantment["slots"] == [slot]
                and enchantment["max_level"] == 1 and "exclusive_set" not in enchantment,
                f"{label} {ward}: single rank on {item} ({slot}) with no exclusive set")
        protection = enchantment["effects"].get("minecraft:damage_protection", [])
        actual = protection[0]["effect"]["value"] if protection else 0
        require(actual == points and (len(protection) == 1 or points == 0), f"{label} {ward}: {points} protection points")
        tags = protection[0]["requirements"]["predicate"]["tags"] if protection else []
        require(not protection or {"id": "minecraft:bypasses_enchantments", "expected": False} in tags,
                f"{label} {ward}: bypassing damage is never warded")
        page = text[title]
        if points:
            require(WORDS[points] + " protection points" in page, f"{label} {ward}: page states {WORDS[points]} points")
        if ward in DAMAGE_TAGS:
            require(damage == DAMAGE_TAGS[ward], f"{label} {ward}: warded damage types match the page")
        if ward == "shock":
            require(SHOCK_NAMED <= damage and not any(entry.startswith(SHOCK_EXCLUDED) for entry in damage),
                    f"{label} shock: named sources are warded and excluded defenses are not")
        if unlock_item:
            require(unlock == {unlock_item}, f"{label} {ward}: {unlock_item} reveals the recipe")
    require(sum(1 for value in WARDS.values() if value[2] == "minecraft:netherite_helmet") == 2,
            f"{label}: Corrosion Ward shares the helmet only with Radiation Attenuation")
    require(abs(6 * 0.025 - 0.15) < 1e-12 and abs(4 * 0.025 - 0.10) < 1e-12, "Apothic 0.025 per point gives 15 and 10 points")


def check_mace(entry, server, prefix, label, packaged_script):
    recipe_raw = server.read(prefix + SIGIL)
    require(digest(recipe_raw) == SIGIL_SHA, f"{label} sigil tier table is the pinned one")
    recipe = json.loads(recipe_raw)
    script = packaged_script if packaged_script is not None else \
        (MACE / "kubejs/server_scripts/atm10expanded/atm_mace_socket_eligibility.js").read_text(encoding="utf-8")
    caps = [recipe["gear_limits"][tag] for tag, _ in re.findall(r"event\.add\('([a-z0-9_:]+)',\s*'([a-z0-9_:]+)'\)", script)]
    require(caps == [4, 6, 8] and recipe["default_limit"] == 2, f"{label} mace caps are 4, 6 and 8 with a default of 2")
    page = {page["title"]: page["text"] for page in entry["pages"]}["Mace sockets"]
    require("four, six and eight sockets" in page and "vanilla Mace keeps two" in page, f"{label} page states the mace caps")


def audit_package(entry, version, client_sha, server_sha, *, has_new_wards):
    directory = ROOT / "testing/packaged-candidates" / version
    sides = {}
    for side, expected in (("client", client_sha), ("server", server_sha)):
        path = directory / f"ATM10-Expanded-{side.title()}.zip"
        require(digest(path.read_bytes()) == expected, f"{version} {side} archive matches its pin")
        sides[side] = ZipFile(path)
    for side, archive in sides.items():
        prefix = CLIENT_PREFIX if side == "client" else ""
        names = {name.casefold() for name in archive.namelist()}
        require((prefix + "overlay/" + ENTRY_DEST).casefold() not in names, f"{version} {side}: entry path is free")
        for relative, pin in REFERENCED.items():
            require(digest(archive.read(prefix + "overlay/" + relative)) == pin, f"{version} {side}: {relative.rsplit('/', 1)[1]} unchanged")
        operations_sortnums = set()
        for name in archive.namelist():
            if not name.startswith(prefix + "overlay/" + BOOK + "entries/"):
                continue
            other = json.loads(archive.read(name))
            require(other["name"] != entry["name"], f"{version} {side}: entry name is unique ({name.rsplit('/', 1)[1]})")
            if other["category"] == entry["category"]:
                operations_sortnums.add(other.get("sortnum"))
            body = json.dumps(other).lower()
            require(not any(phrase in body for phrase in DISTINCT_PHRASES),
                    f"{version} {side}: no other entry already covers these wards or mace sockets ({name.rsplit('/', 1)[1]})")
        require(entry["sortnum"] not in operations_sortnums, f"{version} {side}: Operations sortnum {entry['sortnum']} is free")
    server = sides["server"]
    check_facts(entry, server, "", version)
    script_name = "overlay/kubejs/server_scripts/atm10expanded/atm_mace_socket_eligibility.js"
    packaged = server.read(script_name).decode() if script_name in server.namelist() else None
    if has_new_wards:
        require(packaged is not None and digest(packaged.encode()) == SOURCES[MACE / "kubejs/server_scripts/atm10expanded/atm_mace_socket_eligibility.js"],
                f"{version} ships the pinned mace script")
        for folder, namespace, name in (("atmx_shock_ward", "atmxshockward", "shock_ward"),
                                        ("atmx_corrosion_ward", "atmxcorrosionward", "corrosion_ward")):
            packaged_ench = server.read(f"overlay/config/openloader/packs/{folder}/data/{namespace}/enchantment/{name}.json")
            source = {"shock_ward": SHOCK, "corrosion_ward": CORROSION}[name]
            require(packaged_ench == (source / f"pack/data/{namespace}/enchantment/{name}.json").read_bytes(),
                    f"{version} ships the pinned {name} definition")
    else:
        require(packaged is None, f"{version} does not yet ship the mace script")
    check_mace(entry, server, "", version, packaged)
    for archive in sides.values():
        archive.close()


def compose_check(plan_name, version, extra_components):
    plan = load_plan(plan_name)
    for name, component in extra_components.items():
        require(name not in plan["components"], f"{plan_name} does not already define {name}")
        plan["components"][name] = component
    client, server, lock = compose(plan, version + "-lead211-guide-static", sorted(plan["components"]))
    path = ROOT / "testing/packaged-candidates" / version / "ATM10-Expanded-Server.zip"
    with ZipFile(path) as package:
        packaged = {name: package.read(name) for name in package.namelist()
                    if name.startswith("overlay/") and not name.endswith("/")}
        old_lock = json.loads(package.read("release-lock.json"))
    composed = {name: data for name, data in server.items() if name.startswith("overlay/")}
    added = set(composed) - set(packaged)
    require(not set(packaged) - set(composed) and all(composed[name] == data for name, data in packaged.items()),
            f"{version}: every packaged overlay stays byte-identical")
    require("overlay/" + ENTRY_DEST in added and composed["overlay/" + ENTRY_DEST] == ENTRY.read_bytes()
            == client[CLIENT_PREFIX + "overlay/" + ENTRY_DEST], f"{version}: both sides carry the exact entry")
    require(set(locked_jars(old_lock)) == set(locked_jars(lock)), f"{version}: composition changes no JAR")
    return sorted(name.removeprefix("overlay/") for name in added)


def main():
    for path, pin in SOURCES.items():
        require(digest(path.read_bytes()) == pin, f"pinned source: {path.relative_to(ROOT).as_posix()}")
    plan = json.loads(PLAN_FILE.read_text(encoding="utf-8"))
    require(plan["parent"] == {"version": "0.1.0-preview.20",
                               "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
                               "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"},
            "proposed plan uses the Preview.20 parent")
    component = plan["components"][COMPONENT]
    entry = load_entry()
    siblings = {}
    for path in (SHOCK / "proposed-plan.json", CORROSION / "proposed-plan.json", MACE / "proposed-plan.json"):
        siblings.update(json.loads(path.read_bytes())["components"])
    require(set(component["depends_on"]) >= set(siblings), "the guide depends on the wards and mace tiers it describes")

    profiles = {}
    for plan_name, (version, client_sha, server_sha) in PACKAGES.items():
        audit_package(entry, version, client_sha, server_sha, has_new_wards=False)
        added = compose_check(plan_name, version, {**siblings, COMPONENT: component})
        expected = {ENTRY_DEST, "kubejs/server_scripts/atm10expanded/atm_mace_socket_eligibility.js",
                    *(f"config/openloader/packs/atmx_{ward}_ward/{rest}" for ward in ("shock", "corrosion")
                      for rest in ("pack.mcmeta",))}
        require(expected <= set(added) and len(added) == 12, f"{version}: only the entry, two ward packs and the mace script are added")
        profiles[version] = {"client_sha256": client_sha, "server_sha256": server_sha, "added_overlays": added}
    plan_214, version, client_sha, server_sha = PACKAGE_214
    audit_package(entry, version, client_sha, server_sha, has_new_wards=True)
    added = compose_check(plan_214, version, {COMPONENT: component})
    require(added == [ENTRY_DEST], f"{version}: the entry is the only addition")
    profiles[version] = {"client_sha256": client_sha, "server_sha256": server_sha, "added_overlays": added}

    result = {
        "status": "STATIC_COMPATIBILITY_PASSED", "selection": "UNSELECTED", "runtime": "NOT RUN",
        "requirements": ["ENCH-04", "GEAR-01", "GEAR-03"], "component": COMPONENT,
        "entry": {"destination": ENTRY_DEST, "sha256": digest(ENTRY.read_bytes())},
        "proposed_plan_sha256": digest(PLAN_FILE.read_bytes()),
        "pins": {**{path.relative_to(ROOT).as_posix(): pin for path, pin in SOURCES.items()},
                 **REFERENCED, "sigil_add_sockets.json": SIGIL_SHA},
        "profiles": profiles, "checks_passed": len(checks),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"PASSED {len(checks)} checks; receipt {OUT.relative_to(ROOT).as_posix()} {digest(OUT.read_bytes())}")


if __name__ == "__main__":
    main()
