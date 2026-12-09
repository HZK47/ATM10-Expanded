"""Build and verify the optional native Rogdorium Apiary against the four exact Integrated.199 pairs.

Rogdorium (undergarden:rogdorium) fuels the Undergarden Infuser's Rogdorium slot and is an ingredient
of the Infuser and Spear. The Infuser has a separate Utherium slot. Native ore and Ancient Root drops
supply the initial Rogdorium. This overlay adds a renewable Productive Bees route for the same item.
"""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
RECIPES = run_path(str(SOURCE.parent / "phosphoric-acid-batch/build.py"))
ROOT, IO = RECIPES["ROOT"], RECIPES["BASE"]
check, require, invoke, method, publish, write_zip = (
    IO[key] for key in ("check", "require", "invoke", "split", "publish", "write_zip")
)
OUT = ROOT / "testing/rogdorium-apiary-build"
ARTIFACT = "atmx-rogdorium-apiary-0.1.0.zip"
NS = "atmx_rogdorium_apiary"
BEE = NS + ":rogdorium"
ROGDORIUM, BLOCK, NUGGET = "undergarden:rogdorium", "undergarden:rogdorium_block", "undergarden:rogdorium_nugget"
UNDERGARDEN = "The_Undergarden-1.21.1-0.9.6.jar"
BEES = "productivebees-1.21.1-13.14.0.jar"
KUBEJS = "kubejs-neoforge-2101.7.2-build.381.jar"
NEOVITAE = "neovitae-1.21.1-1.1.53.jar"
PROVIDERS = {
    UNDERGARDEN: "49e3db6ce2cf6864e9d45f0633de95bc3ef72cbd5ebffee493fca7198d30ccb0",
    BEES: "2a7ecbcebb8bb91eca141261addfcdbc112f0be160b618ed47960c3b20ff0bf4",
    KUBEJS: "e4539156a6e93badf140d050306d2b4d7975037541b3c51f746cf78bf6fe14a2",
    NEOVITAE: "a3ad9be2f28abd1eeafe6cdc5a3961d04439f54ddcd2c57d25f0793e951c0dd9",
    "Patchouli-1.21.1-93-NEOFORGE.jar": "959af52ed6640c316c3a8469203420be4aeea11ad6603890ba83bf48f5d9f993",
}
ASSET = f"kubejs/assets/{NS}/lang/en_us.json"
DATA = f"kubejs/data/{NS}/"
DEFINITION = DATA + "productivebees/rogdorium.json"
PATHS = {kind: DATA + f"recipe/{kind}/rogdorium.json" for kind in ("bee_conversion", "bee_produce", "centrifuge")}
BOOK = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
GUIDE = BOOK + "entries/rogdorium_apiary.json"
CATEGORY = BOOK + "categories/operations.json"
ADD = (DEFINITION, *PATHS.values(), ASSET, GUIDE)
WITNESS = "PASS native Rogdorium bee discovery, conversion, typed production and centrifuge readback"
LIB = "META-INF/jarjar/productivelib-1.21.1-0.2.0.jar"
LIB_PIN = "6671c8aa783d5fc3056b5a24b041edcf51b9c774b68fd85a790ae3346e4550e7"
CHANCE = 0.3

# Any mention of the material, its grades, its natural root block or the new species in package data.
CENSUS = re.compile(rb"rogdor", re.IGNORECASE)  # also catches the Rogdoric Ancient Root and Gronglet
TEXT_SUFFIXES = (".json", ".js", ".toml", ".zs", ".mcfunction", ".cfg", ".yaml", ".yml")
UG_DATA = "data/undergarden/"
PB_DATA = "data/productivebees/"
PB_STOCK = (
    "productivebees/undergarden/cloggrum.json", "recipe/bee_conversion/undergarden/cloggrum_bee.json",
    "recipe/centrifuge/undergarden/honeycomb_cloggrum.json", "recipe/centrifuge/undergarden/honeycomb_froststeel.json",
    "recipe/centrifuge/undergarden/honeycomb_regalium.json", "recipe/powered_centrifuge/mekanism.json",
)
# Every stock recipe that names the Rogdorium family, with what it consumes and returns in nugget units
# (nugget = 1, ingot-grade Rogdorium = 9, block = 81). Ore is the only unconverted source.
UNITS = {NUGGET: 1, ROGDORIUM: 9, BLOCK: 81}
STOCK_RECIPES = {
    "smelt_dreadrock_rogdorium_ore": ("undergarden:dreadrock_rogdorium_ore", 1, ROGDORIUM, 1),
    "blast_dreadrock_rogdorium_ore": ("undergarden:dreadrock_rogdorium_ore", 1, ROGDORIUM, 1),
    "rogdorium_block": (ROGDORIUM, 9, BLOCK, 1),
    "rogdorium_block_to_crystal": (BLOCK, 1, ROGDORIUM, 9),
    "rogdorium_nugget_to_ingot": (NUGGET, 9, ROGDORIUM, 1),
    "rogdorium_to_nugget": (ROGDORIUM, 1, NUGGET, 9),
}
STOCK_CONSUMERS = {"infuser": "undergarden:infuser", "spear": "undergarden:spear"}
# Recipes whose Infuser slot (not an item ingredient) consumes Rogdorium as fuel.
INFUSER_FUEL_RECIPES = ("rogdoric_gronglet", "denizen_totem_infusing", "utheric_cluster_to_utherium_crystal_infusing")


def digest(raw):
    return sha256(raw).hexdigest()


def jar_census(row):
    name, pin, source = row
    if isinstance(source, Path):
        with source.open("rb") as stream:
            require(file_digest(stream, "sha256").hexdigest() == pin, "Locked JAR differs: " + name)
    else:
        require(digest(source.getbuffer()) == pin, "Embedded JAR differs: " + name)
    with ZipFile(source) as jar:
        matching, comb_recipes, untyped = {}, [], []
        for member in jar.namelist():
            if member.endswith(tuple(path.removeprefix("kubejs/") for path in ADD)):
                raise ValueError("Candidate resource already exists: " + member)
            if member.startswith("data/") and member.endswith(".json"):
                raw = jar.read(member)
                if CENSUS.search(raw):
                    matching[member] = digest(raw)
                if "/recipe/" in member and b"configurable_honeycomb" in raw:
                    comb_recipes.append(member)
                    if b"productivebees:bee_type" not in raw:
                        untyped.append(member)
        return name, matching, comb_recipes, untyped


PROCESSING_ONLY = "config/neovitae/materials.json"
TRANSLATION = re.compile(r"(^|/)assets/[^/]+/lang/[^/]+\.json$")  # display names cannot create or move items
processing_references = {}


def verify_processing_only(raw):
    """Neo Vitae lists Rogdorium as an ore to process. It is not a source of new material."""
    entries = [row for row in json.loads(raw) if row.get("name") == "rogdorium"]
    require(len(entries) == 1, "Expected exactly one Neo Vitae Rogdorium entry")
    entry = entries[0]
    require(entry["generative"] is False and entry["gen_ore"] == "" and entry["gen_raw"] == ""
            and entry["ore_tag"] == "c:ores/rogdorium" and entry["smelt_to"] == ROGDORIUM
            and entry["dust_yield_from_ore"] == 3, "Neo Vitae must only process the existing ore")
    return {"entry": entry, "config_sha256": digest(raw)}


def archive_census(archive):
    found = {}
    for member in archive.namelist():
        require(not member.endswith(ADD), "Already owned candidate overlay: " + member)
        if member.endswith(TEXT_SUFFIXES):
            raw = archive.read(member)
            if CENSUS.search(raw):
                if member.removeprefix("overrides/") == PROCESSING_ONLY:
                    processing_references[digest(raw)] = verify_processing_only(raw)
                elif not TRANSLATION.search(member):
                    found[member] = digest(raw)
    require(not found, "Selected scripts, datapacks or config already contain Rogdorium: " + str(found))


def verify_packs():
    profiles, matching, combs, untyped_combs, seen = {}, {}, {}, {}, set()
    filenames = ("ATM10-Expanded-Client.zip", "ATM10-Expanded-Server.zip")
    prefix = "overrides/atm10-expanded/"
    for suffix in ("", "-stellar.1", "-mobility.1", "-skyfall.1"):
        version = "0.1.0-dev.integrated.199" + suffix
        receipt = ROOT / "reference/audits" / f"integrated-development-candidate-199{suffix.replace('.', '-')}.json"
        exact = json.loads(receipt.read_text(encoding="utf-8-sig"))
        folder = ROOT / "testing/packaged-candidates" / version
        require(exact["version"] == version and ROOT / exact["archive_directory"] == folder, "Selected receipt changed")
        for name in filenames:
            check(folder / name, exact["archive_sha256"][name])
        with ZipFile(folder / filenames[0]) as client, ZipFile(folder / filenames[1]) as server:
            raw = server.read("release-lock.json")
            require(raw == client.read(prefix + "release-lock.json") and digest(raw) == exact["shared_lock_sha256"],
                    "Client and server must share the exact release lock")
            lock = json.loads(raw)
            require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266"),
                    "Selected game/loader differs")
            require(PROVIDERS.items() <= IO["locked_jars"](lock).items(), "Exact provider selections differ")
            for archive in (client, server):
                archive_census(archive)
            linked = {}
            raw = server.read("overlay/" + CATEGORY)
            require(client.read(prefix + "overlay/" + CATEGORY) == raw, "Existing guide category differs")
            linked["overlay/" + CATEGORY] = digest(raw)
            rows = [entry for entry in RECIPES["all_recipe_providers"](server, lock) if entry[:2] not in seen]
            seen.update(row[:2] for row in rows)
            with ThreadPoolExecutor(max_workers=6) as pool:
                for jar, found, comb_recipes, untyped in pool.map(jar_census, rows):
                    if found:
                        matching[jar] = found
                    if comb_recipes:
                        combs[jar] = len(comb_recipes)
                    if untyped:
                        untyped_combs[jar] = untyped
        profiles[version] = {"profile_receipt_sha256": digest(receipt.read_bytes()), "archive_sha256": exact["archive_sha256"],
                             "lock_sha256": exact["shared_lock_sha256"], "selected_consumers_sha256": linked}
    for name in ("ServerFiles-8.6.zip", "All-the-Mods-10-8.6.zip"):
        with ZipFile(ROOT / "downloads" / name) as original:
            archive_census(original)
    require(set(matching) == {UNDERGARDEN}, "Another exact producer or owned species requires separate review: "
            + str({jar: sorted(found)[:5] for jar, found in matching.items() if jar != UNDERGARDEN}))
    # Other mods only accept combs of their own species. A comb recipe that ignores the species would be a
    # second consumer of this colony's output, so it needs separate review.
    require(set(untyped_combs) <= {BEES}, "A recipe accepts any typed honeycomb: " + str(set(untyped_combs) - {BEES}))
    return profiles, matching, {"recipes_naming_typed_comb_by_jar": combs, "stock_untyped_comb_recipes": untyped_combs}, len(seen)


def recipe_strings(node):
    """Every item id and tag named anywhere in a recipe JSON value."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from recipe_strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from recipe_strings(value)


def ingredient_count(recipe):
    """Return the single input item of a stock recipe and how many of it one craft or smelt spends."""
    if "ingredient" in recipe:
        return recipe["ingredient"]["item"], 1
    if "ingredients" in recipe:
        items = {slot["item"] for slot in recipe["ingredients"]}
        require(len(items) == 1, "Stock recipe must spend one input item")
        return items.pop(), len(recipe["ingredients"])
    require(len(recipe["key"]) == 1, "Stock recipe must spend one input item")
    (symbol, slot), = recipe["key"].items()
    return slot["item"], sum(row.count(symbol) for row in recipe["pattern"])


def walk_names(node, names):
    """Collect every loot entry name in a loot table."""
    if isinstance(node, dict):
        if isinstance(node.get("name"), str):
            names.add(node["name"])
        for value in node.values():
            walk_names(value, names)
    elif isinstance(node, list):
        for value in node:
            walk_names(value, names)


def verify_flow(undergarden_matches, stock):
    """Prove every route to or from the material, and that no stock recipe multiplies it."""
    recipes = {member.removeprefix(UG_DATA + "recipe/").removesuffix(".json"): member
               for member in undergarden_matches if member.startswith(UG_DATA + "recipe/")}
    require(set(recipes) == set(STOCK_RECIPES) | set(STOCK_CONSUMERS) | set(INFUSER_FUEL_RECIPES),
            "Stock recipes naming Rogdorium changed: " + str(sorted(recipes)))
    for name, (source, source_count, product, product_count) in STOCK_RECIPES.items():
        data = json.loads(stock[recipes[name]])
        require(data["result"] == {"count": product_count, "id": product}, "Stock product differs: " + name)
        require(ingredient_count(data) == (source, source_count), "Stock ingredient differs: " + name)
        if source in UNITS:
            require(source_count * UNITS[source] == product_count * UNITS[product],
                    "A stock conversion is not conserved: " + name)
    for name, product in STOCK_CONSUMERS.items():
        data = json.loads(stock[recipes[name]])
        require(data["result"]["id"] == product, "Stock consumer must not return Rogdorium: " + name)
    for name in INFUSER_FUEL_RECIPES:
        data = json.loads(stock[recipes[name]])
        require(data["type"] == "undergarden:infuser_conversion" and data["slot_type"] == "rogdorium"
                and data["result"]["id"] not in UNITS, "Infuser conversion must spend, not return, fuel: " + name)
    loot = {}
    for member in undergarden_matches:
        if "/loot_table/" in member:
            drops = set()
            walk_names(json.loads(stock[member]), drops)
            loot[member.removeprefix(UG_DATA + "loot_table/blocks/").removesuffix(".json")] = sorted(drops)
    # The ore drops the ingot-grade item. The natural Rogdoric Ancient Root drops nuggets. No recipe makes that root.
    require(loot == {"dreadrock_rogdorium_ore": sorted(["undergarden:dreadrock_rogdorium_ore", ROGDORIUM]),
                     "rogdoric_ancient_root": sorted([NUGGET, "undergarden:rogdoric_ancient_root"]),
                     "rogdoric_gronglet": ["undergarden:rogdoric_gronglet"],
                     "rogdorium_block": [BLOCK]}, "Stock loot sources of Rogdorium changed: " + str(loot))
    require(not any(json.loads(stock[member])["result"]["id"] == "undergarden:rogdoric_ancient_root"
                    for member in undergarden_matches if member.startswith(UG_DATA + "recipe/")),
            "A recipe now produces the nugget-dropping root")
    return {"stock_recipes": sorted(recipes), "stock_loot": sorted(loot)}


def verify_native():
    jars = {name: ROOT / "downloads/ServerFiles-8.6/mods" / name for name in PROVIDERS}
    for name, pin in PROVIDERS.items():
        check(jars[name], pin)
    stock = {}
    with ZipFile(jars[UNDERGARDEN]) as ug:
        for member in ug.namelist():
            if member.startswith(UG_DATA) and member.endswith(".json") and CENSUS.search(ug.read(member)):
                stock[member] = ug.read(member)
        for member in ("tags/item/infuser_rogdorium_fuels.json", "recipe/utheric_cluster_to_utherium_crystal_infusing.json"):
            stock[UG_DATA + member] = ug.read(UG_DATA + member)
        stock["data/c/tags/item/ingots/rogdorium.json"] = ug.read("data/c/tags/item/ingots/rogdorium.json")
        stock["data/c/tags/item/storage_blocks/rogdorium.json"] = ug.read("data/c/tags/item/storage_blocks/rogdorium.json")
        stock["data/c/tags/item/ores/rogdorium.json"] = ug.read("data/c/tags/item/ores/rogdorium.json")
        stock["data/c/tags/item/nuggets/rogdorium.json"] = ug.read("data/c/tags/item/nuggets/rogdorium.json")
    with ZipFile(jars[BEES]) as bees:
        for member in PB_STOCK:
            stock[PB_DATA + member] = bees.read(PB_DATA + member)
        lib = bees.read(LIB)
        require(digest(lib) == LIB_PIN, "Exact productive codec library differs")
    def data(member):
        return json.loads(stock[member])
    require(data(UG_DATA + "tags/item/infuser_rogdorium_fuels.json") == {"values": [ROGDORIUM]},
            "The Infuser fuel must remain the one native item")
    for kind, item in (("ingots", ROGDORIUM), ("storage_blocks", BLOCK), ("ores", "undergarden:dreadrock_rogdorium_ore"),
                       ("nuggets", NUGGET)):
        require(data(f"data/c/tags/item/{kind}/rogdorium.json") == {"values": [item]}, "Material grade tag differs: " + kind)
    ore_loot = data(UG_DATA + "loot_table/blocks/dreadrock_rogdorium_ore.json")
    require(ROGDORIUM in json.dumps(ore_loot) and "silk_touch" in json.dumps(ore_loot),
            "The ore must keep its Silk Touch and Rogdorium drops")
    natural = data(PB_DATA + PB_STOCK[1])
    require((natural["source"], natural["result"], natural["item"]) ==
            ("productivebees:iron", "productivebees:cloggrum", {"tag": "c:storage_blocks/cloggrum"}),
            "The original parent route differs")
    stock_chances = {}
    for member in PB_STOCK[2:5]:
        outputs = data(PB_DATA + member)["outputs"]
        require(outputs[0]["chance"] > CHANCE and outputs[0]["item"]["item"].startswith("undergarden:"),
                "The new return must stay below every stock Undergarden metal comb: " + member)
        stock_chances[Path(member).stem] = outputs[0]["chance"]
    require(data(PB_DATA + PB_STOCK[-1])["result"] == {"id": "productivebees:powered_centrifuge"},
            "Expected stock automatically supplied centrifuge")
    def code(jar, owner):
        return invoke("javap", "-p", "-c", "-classpath", jars[jar], owner)
    infuser = code(UNDERGARDEN, "quek.undergarden.block.entity.InfuserBlockEntity")
    require("UGTags$Items.INFUSER_ROGDORIUM_FUELS:" in infuser and "InfuserState.INFUSING_ROGDORIUM:" in infuser,
            "The Infuser must still spend the Rogdorium fuel slot")
    # Neo Vitae turns an ingot into one dust and only an ore into three, and a dust smelts back to the same item.
    registry = code(NEOVITAE, "com.breakinblocks.neovitae.common.material.MaterialRegistry")
    ingot_at = registry.rindex("MaterialDefinition.getIngotTag:()")
    ingot_recipe = " ".join(re.sub(r"\d+:\s+", "", re.sub(r"//.*", "", registry[ingot_at:].split("addAthanorRecipe:", 1)[0])).split())
    ore_at = registry.index("MaterialDefinition.getOreTag:()", ingot_at)
    ore_recipe = registry[ore_at:].split("addAthanorRecipe:", 1)[0]
    require("aload 4 iconst_1 aconst_null dconst_0 iconst_0" in ingot_recipe and "getDustYieldFromOre" not in ingot_recipe,
            "Neo Vitae ingot processing is not exactly one dust")
    require("getDustYieldFromOre" in ore_recipe, "Neo Vitae must apply its ore bonus only to ore")
    interact = method(code(BEES, "cy.jdkdigital.productivebees.util.BeeHelper"),
                      "public static net.minecraft.world.entity.Entity itemInteract(")
    require(interact.index("BeeConversionRecipe.matches:") < interact.index("Player.isCreative:") <
            interact.index("ItemStack.shrink:") and "BeeConversionRecipe.result:" in interact, "Native conversion cost changed")
    names = invoke("javap", "-p", "-v", "-classpath", jars[BEES],
                   "cy.jdkdigital.productivebees.common.entity.bee.ConfigurableBee")
    require(r"entity.productivebees.\u0001_bee" in names, "Native configurable Bee translation key changed")
    animal = code(BEES, "cy.jdkdigital.productivebees.common.entity.bee.ProductiveBee")
    require("ResourceLocation.toString:" in method(animal, "public static java.lang.String getBeeName("),
            "Native namespaced species label lookup changed")
    loader = code(KUBEJS, "dev.latvian.mods.kubejs.script.data.KubeFileResourcePack")
    require("void listResources(" in loader and "KubeJSPaths.get:" in loader, "Native KubeJS resource discovery differs")
    centrifuge = code(BEES, "cy.jdkdigital.productivebees.common.block.entity.CentrifugeBlockEntity")
    powered = code(BEES, "cy.jdkdigital.productivebees.common.block.entity.PoweredCentrifugeBlockEntity")
    require(all(token in centrifuge for token in ("ChancedOutput.chance:", "RandomSource.nextFloat:",
                                                "BlockEntityItemStackHandler.addOutput:", "ItemStack.shrink:"))
            and "centrifugePowerUse:" in powered and "EnergyStorage.extractEnergy:" in powered,
            "Native comb consumption, output and paid machine path differ")
    return jars[BEES], lib, stock, stock_chances


def verify_payload(raw):
    parsed = {path: json.loads(data) for path, data in raw.items()}
    require(parsed[ASSET] == {"entity.productivebees.rogdorium_bee": "Rogdorium Bee"}
            and parsed[GUIDE]["category"] == "atm10expanded:operations", "Guide or name ownership differs")
    require(parsed[DEFINITION]["conditions"] == [{"type": "neoforge:mod_loaded", "modid": "undergarden"}],
            "Species must load only with its habitat mod")
    require(parsed[DEFINITION]["flowerBlock"] == BLOCK and parsed[DEFINITION]["breedingItem"] == BLOCK,
            "Habitat and breeding cost must be the exact native block")
    comb = {"type": "productivebees:component", "components": {"productivebees:bee_type": BEE},
            "items": "productivebees:configurable_honeycomb"}
    require(parsed[PATHS["bee_produce"]]["results"] == [{"item": comb}]
            and parsed[PATHS["centrifuge"]]["ingredient"] == comb, "Native inlet and outlet grade must agree")
    require(parsed[PATHS["centrifuge"]]["outputs"] == [{"item": {"item": ROGDORIUM}, "chance": CHANCE}],
            "The only product must be one native Rogdorium at the recorded chance")
    require(parsed[PATHS["bee_conversion"]]["source"] == "productivebees:cloggrum"
            and parsed[PATHS["bee_conversion"]]["item"] == {"item": BLOCK}, "Conversion must spend one exact native block")
    for path in PATHS.values():
        require({"type": "productivebees:bee_exists", "bee": BEE} in parsed[path]["neoforge:conditions"],
                "Each native recipe must require the loaded owned species")


def fixture(work, bees, library):
    lib = work / "productivelib.jar"
    lib.write_bytes(library)
    cp = os.pathsep.join((IO["classpath"](work), bees.as_posix(), lib.as_posix()))
    params = work / "fixture.args"
    args = (SOURCE / "RogdoriumApiaryNativeFixture.java", SOURCE / "kubejs")
    params.write_text(f'-Xmx256m\n--class-path "{cp}"\n' + "".join(f'"{p.as_posix()}"\n' for p in args), encoding="utf-8")
    stdout = invoke("java", "@" + str(params), cwd=work)
    require(WITNESS in stdout, "Detached native apiary fixture did not run")


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Expected a local owned evidence folder")
    payload = {name: (SOURCE / name).read_bytes() for name in ADD}
    verify_payload(payload)
    packs, census, combs, jars_checked = verify_packs()
    bees, lib, stock, stock_chances = verify_native()
    flow = verify_flow(census[UNDERGARDEN], stock)
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="rogdorium-", dir=OUT) as temp:
        work = Path(temp)
        fixture(work, bees, lib)
        archive = work / ARTIFACT
        write_zip(archive, payload)
        with ZipFile(archive) as opened:
            require({name: opened.read(name) for name in opened.namelist()} == payload, "Exact shared ZIP resources differ")
        binary = archive.read_bytes()
    report = {
        "requirements": ["RES-01"], "artifact": ARTIFACT, "artifact_sha256": digest(binary), "side": "both",
        "profiles": packs, "provider_sha256": PROVIDERS | {LIB: LIB_PIN}, "checked_standalone_jars": jars_checked,
        "entire_exact_stock_reference_census": census, "typed_comb_consumers": combs, "stock_flow": flow,
        "processing_only_references": processing_references,
        "native_paths_sha256": {member: digest(raw) for member, raw in stock.items()},
        "species": BEE, "first_conversion_block": BLOCK, "first_conversion_rogdorium": 9, "habitat_rogdorium": 9,
        "recipe_chance": CHANCE, "stock_undergarden_metal_comb_chances": stock_chances,
        "break_even_combs_for_one_conversion": round(9 / CHANCE),
        "native_honey_byproduct_mb_before_native_modifiers": 100,
        "detached_fixture": WITNESS, "minecraft_launched": False,
        "overlay_sha256": {path: digest(raw) for path, raw in payload.items()},
        "source_sha256": {p.relative_to(SOURCE).as_posix(): digest(p.read_bytes()) for p in SOURCE.rglob("*") if p.is_file()},
    }
    for filename, raw in ((ARTIFACT, binary), ("verification.json", (json.dumps(report, indent=2, sort_keys=True) + "\n").encode())):
        publish(OUT / filename, raw)
        print(digest(raw), (OUT / filename).relative_to(ROOT))
    print(WITNESS)


if __name__ == "__main__":
    main()
