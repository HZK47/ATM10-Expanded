"""Build the optional native Ambrosium Apiary against the four exact Integrated.205 pairs.

Run from the workspace root:

    py -3.13 -B development/experiments/claude-wave-resources/ambrosium-apiary/build.py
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
# Reuse the digest-checked package and JAR helpers of existing components.
RECIPES = run_path(str(SOURCE.parents[1] / "phosphoric-acid-batch/build.py"))
ROOT, IO = RECIPES["ROOT"], RECIPES["BASE"]
check, require, invoke, method, publish, write_zip = (
    IO[key] for key in ("check", "require", "invoke", "split", "publish", "write_zip")
)
OUT = ROOT / "testing/claude-wave-resources/ambrosium-apiary-build"
ARTIFACT = "atmx-ambrosium-apiary-0.1.0.zip"
NS = "atmx_ambrosium_apiary"
BEE = NS + ":ambrosium"
PARENT = "productivebees:glowing"
AETHER = "aether-1.21.1-1.5.10-neoforge.jar"
BEES = "productivebees-1.21.1-13.14.0.jar"
CREATE = "create-1.21.1-6.0.10.jar"
KUBEJS = "kubejs-neoforge-2101.7.2-build.381.jar"
PROVIDERS = {
    AETHER: "b19386301560a017a458e9790a7b59999e270f93010def0b61e7cbe4c8630dbf",
    BEES: "2a7ecbcebb8bb91eca141261addfcdbc112f0be160b618ed47960c3b20ff0bf4",
    CREATE: "ef87fe5709f1ba1f5b8bb20a2925b5afb4669e178fd6d8bf10c167759eefe37a",
    KUBEJS: "e4539156a6e93badf140d050306d2b4d7975037541b3c51f746cf78bf6fe14a2",
    "Patchouli-1.21.1-93-NEOFORGE.jar": "959af52ed6640c316c3a8469203420be4aeea11ad6603890ba83bf48f5d9f993",
}
ASSET = f"kubejs/assets/{NS}/lang/en_us.json"
DATA = f"kubejs/data/{NS}/"
DEFINITION = DATA + "productivebees/ambrosium.json"
PATHS = {kind: DATA + f"recipe/{kind}/ambrosium.json" for kind in ("bee_conversion", "bee_produce", "centrifuge")}
BOOK = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
GUIDE = BOOK + "entries/ambrosium_apiary.json"
CATEGORY = BOOK + "categories/operations.json"
ADD = (DEFINITION, *PATHS.values(), ASSET, GUIDE)
WITNESS = "PASS native Ambrosium bee discovery, conversion, typed production and centrifuge readback"
LIB = "META-INF/jarjar/productivelib-1.21.1-0.2.0.jar"
LIB_PIN = "6671c8aa783d5fc3056b5a24b041edcf51b9c774b68fd85a790ae3346e4550e7"
CENSUS = re.compile(rb"aether:(?:ambrosium_(?:ore|shard|block)|gems/ambrosium)|productivebees:ambrosium|atmx_ambrosium_apiary:ambrosium")
CRUSHING = "data/create/recipe/crushing/compat/aether/ambrosium_ore.json"
# Existing project consumers of the shard are read back unchanged; this component does not own them.
REFITS = ()
PB_DATA = "data/productivebees/"
NEPTUNE = "atmx-neptune-boss-reward-refit-0.1.0.jar"
# Reviewed Integrated.205 census. Aether owns the shard, ore, block, fuel maps, loot and world generation.
# Create only crushes already-mined ore. The Neptune refit consumes the shard. None of them is a renewable producer.
REVIEWED_REFERENCES = {
    AETHER: None,
    CREATE: {CRUSHING},
    NEPTUNE: {"data/atmxneptunerefit/recipe/earned_neptune_gloves.json"},
}
PB_STOCK = (
    "productivebees/dusts/glowing.json", "recipe/bee_spawning/glowing_glowstone_nest.json",
    "recipe/bee_produce/dusts/glowing_bee.json", "recipe/centrifuge/dusts/honeycomb_glowing.json",
    "recipe/powered_centrifuge/mekanism.json",
)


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
        matching = {}
        for member in jar.namelist():
            if member.endswith(tuple(path.removeprefix("kubejs/") for path in ADD)):
                raise ValueError("Candidate resource already exists: " + member)
            if member.startswith("data/") and member.endswith(".json"):
                raw = jar.read(member)
                if CENSUS.search(raw):
                    matching[member] = digest(raw)
        return name, matching


def archive_census(archive):
    found = {}
    for member in archive.namelist():
        require(not member.endswith(ADD), "Already owned candidate overlay: " + member)
        if "kubejs/" in member and member.endswith((".json", ".js", ".toml")):
            raw = archive.read(member)
            if CENSUS.search(raw):
                found[member] = digest(raw)
    require(not found, "Selected KubeJS scope already contains Ambrosium resources: " + str(found))


def verify_packs():
    profiles, matching, seen = {}, {}, set()
    filenames = ("ATM10-Expanded-Client.zip", "ATM10-Expanded-Server.zip")
    prefix = "overrides/atm10-expanded/"
    for suffix in ("", "-stellar.1", "-mobility.1", "-skyfall.1"):
        version = "0.1.0-dev.integrated.205" + suffix
        receipt = ROOT / "reference/audits" / f"integrated-development-candidate-205{suffix.replace('.', '-')}.json"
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
            for path in (CATEGORY, *REFITS):
                path = "overlay/" + path
                raw = server.read(path)
                require(client.read(prefix + path) == raw, "Existing guide or native-use overlay differs")
                linked[path] = digest(raw)
            rows = [entry for entry in RECIPES["all_recipe_providers"](server, lock) if entry[:2] not in seen]
            seen.update(row[:2] for row in rows)
            with ThreadPoolExecutor(max_workers=6) as pool:
                for jar, found in pool.map(jar_census, rows):
                    if found:
                        matching[jar] = found
        profiles[version] = {"profile_receipt_sha256": digest(receipt.read_bytes()), "archive_sha256": exact["archive_sha256"],
                             "lock_sha256": exact["shared_lock_sha256"], "selected_consumers_sha256": linked}
    for name in ("ServerFiles-8.6.zip", "All-the-Mods-10-8.6.zip"):
        with ZipFile(ROOT / "downloads" / name) as original:
            archive_census(original)
    # Any other JAR that names the shard must be reviewed before it can join this allowlist.
    require(set(matching) <= REVIEWED_REFERENCES.keys()
            and all(REVIEWED_REFERENCES[jar] is None or set(found) <= REVIEWED_REFERENCES[jar]
                    for jar, found in matching.items())
            and set(matching[CREATE]) == {CRUSHING},
            "Another exact producer, ore pool, or owned species requires separate review: " + str(matching))
    return profiles, matching, len(seen)


def verify_native():
    jars = {name: ROOT / "downloads/ServerFiles-8.6/mods" / name for name in PROVIDERS}
    for name, pin in PROVIDERS.items():
        check(jars[name], pin)
    stock = {}
    with ZipFile(jars[AETHER]) as aether:
        for member in ("recipe/ambrosium_block.json", "recipe/ambrosium_shard_from_ambrosium_block.json",
                       "recipe/ambrosium_torch.json", "data_maps/item/altar_fuel.json",
                       "data_maps/item/incubator_fuel.json", "loot_table/blocks/ambrosium_ore.json",
                       "worldgen/configured_feature/ambrosium_ore.json"):
            stock["data/aether/" + member] = aether.read("data/aether/" + member)
    with ZipFile(jars[BEES]) as bees:
        for member in PB_STOCK:
            stock[PB_DATA + member] = bees.read(PB_DATA + member)
        lib = bees.read(LIB)
        require(digest(lib) == LIB_PIN, "Exact productive codec library differs")
    with ZipFile(jars[CREATE]) as create:
        stock[CRUSHING] = create.read(CRUSHING)
    def data(member):
        return json.loads(stock[member])
    exact_block = data("data/aether/recipe/ambrosium_block.json")
    require(exact_block["pattern"] == ["###", "###", "###"]
            and exact_block["key"] == {"#": {"item": "aether:ambrosium_shard"}}
            and exact_block["result"] == {"count": 1, "id": "aether:ambrosium_block"}, "Nine-shard admission changed")
    require(data("data/aether/recipe/ambrosium_shard_from_ambrosium_block.json")["result"]["count"] == 9,
            "Existing block packing must remain conserved")
    # The shard is the Altar fuel and the torch is the Incubator fuel. The block packs ten shards of Altar time
    # into nine shards, which is native and unchanged.
    require(data("data/aether/data_maps/item/altar_fuel.json")["values"] ==
            {"aether:ambrosium_block": {"burn_time": 2500}, "aether:ambrosium_shard": {"burn_time": 250}},
            "Native Altar fuel values differ")
    require(data("data/aether/data_maps/item/incubator_fuel.json")["values"] ==
            {"aether:ambrosium_torch": {"burn_time": 500}}, "Native Incubator fuel differs")
    require(data("data/aether/recipe/ambrosium_torch.json")["result"] == {"count": 4, "id": "aether:ambrosium_torch"},
            "Native torch yield differs")
    natural = data(PB_DATA + PB_STOCK[1])
    require((natural["ingredient"], natural["results"], natural["spawn_item"]) ==
            ({"item": "productivebees:glowstone_nest"}, [PARENT], {"tag": "c:dusts/glowstone"}),
            "The original parent route differs")
    parent = data(PB_DATA + PB_STOCK[0])
    require(parent["flowerTag"] == "productivebees:flowers/glowing", "The parent habitat differs")
    require(data(PB_DATA + PB_STOCK[-1])["result"] == {"id": "productivebees:powered_centrifuge"},
            "Expected stock automatically supplied centrifuge")
    def code(jar, owner):
        return invoke("javap", "-p", "-c", "-classpath", jars[jar], owner)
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
    return jars[BEES], lib, {member: digest(raw) for member, raw in stock.items()}


def verify_payload(raw):
    parsed = {path: json.loads(data) for path, data in raw.items()}
    require(parsed[ASSET] == {"entity.productivebees.ambrosium_bee": "Ambrosium Bee"}
            and parsed[GUIDE]["category"] == "atm10expanded:operations", "Guide or name ownership differs")
    require(parsed[DEFINITION]["conditions"] == [{"type": "neoforge:mod_loaded", "modid": "aether"}],
            "Species must load only with its habitat mod")
    comb = {"type": "productivebees:component", "components": {"productivebees:bee_type": BEE},
            "items": "productivebees:configurable_honeycomb"}
    require(parsed[PATHS["bee_produce"]]["results"] == [{"item": comb}]
            and parsed[PATHS["centrifuge"]]["ingredient"] == comb, "Native inlet and outlet grade must agree")
    for path in PATHS.values():
        require({"type": "productivebees:bee_exists", "bee": BEE} in parsed[path]["neoforge:conditions"],
                "Each native recipe must require the loaded owned species")


def fixture(work, bees, library):
    lib = work / "productivelib.jar"
    lib.write_bytes(library)
    cp = os.pathsep.join((IO["classpath"](work), bees.as_posix(), lib.as_posix()))
    params = work / "fixture.args"
    args = (SOURCE / "AmbrosiumApiaryNativeFixture.java", SOURCE / "kubejs")
    params.write_text(f'-Xmx256m\n--class-path "{cp}"\n' + "".join(f'"{p.as_posix()}"\n' for p in args), encoding="utf-8")
    stdout = invoke("java", "@" + str(params), cwd=work)
    require(WITNESS in stdout, "Detached native apiary fixture did not run")


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Expected a local owned evidence folder")
    payload = {name: (SOURCE / name).read_bytes() for name in ADD}
    verify_payload(payload)
    packs, census, jars_checked = verify_packs()
    bees, lib, stock = verify_native()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="ambrosium-", dir=OUT) as temp:
        work = Path(temp)
        fixture(work, bees, lib)
        archive = work / ARTIFACT
        write_zip(archive, payload)
        with ZipFile(archive) as opened:
            require({name: opened.read(name) for name in opened.namelist()} == payload, "Exact shared ZIP resources differ")
        binary = archive.read_bytes()
    report = {
        "requirements": ["RES-01", "RES-02"], "artifact": ARTIFACT, "artifact_sha256": digest(binary), "side": "both",
        "profiles": packs, "provider_sha256": PROVIDERS | {LIB: LIB_PIN}, "checked_standalone_jars": jars_checked,
        "entire_exact_stock_reference_census": census, "native_paths_sha256": stock,
        "species": BEE, "parent_species": PARENT, "first_conversion_shards": 9, "habitat_shards": 9, "recipe_chance": 0.5,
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
