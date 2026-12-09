"""Build and detach-verify a two-resource ordinary Hafnium scrap recovery overlay."""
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
    IO[name] for name in ("check", "require", "invoke", "split", "publish", "write_zip")
)
OUT = ROOT / "testing/hafnium-scrap-recovery-build"
ARTIFACT = "atmx-hafnium-scrap-recovery-0.1.0.zip"
RECIPE = "kubejs/data/atm10expanded/recipe/hafnium_waste_recovery.json"
BOOK = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
GUIDE = BOOK + "entries/hafnium_waste_recovery.json"
CATEGORY = BOOK + "categories/operations.json"
NC = "NuclearCraft-1.21.1-1.3.14.jar"
PB = "productivebees-1.21.1-13.14.0.jar"
MA = "MysticalAgriculture-1.21.1-8.0.29.jar"
PROVIDERS = {
    NC: "d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f",
    PB: "2a7ecbcebb8bb91eca141261addfcdbc112f0be160b618ed47960c3b20ff0bf4",
    MA: "15c2cbde18f25d228b8da26d8c6a040f217f24cc73084b8176d3e18e7140971e",
    "kubejs-neoforge-2101.7.2-build.381.jar": "e4539156a6e93badf140d050306d2b4d7975037541b3c51f746cf78bf6fe14a2",
}
WASTE = "nuclearcraft:hafnium_spallation_waste"
DUST = "nuclearcraft:hafnium_dust"
INGOT = "nuclearcraft:hafnium_ingot"
DUST_TAG = "data/c/tags/item/dusts/hafnium.json"
INGOT_TAG = "data/c/tags/item/ingots/hafnium.json"
MANUFACTORY = "data/nuclearcraft/recipe/manufactory/hafnium.json"
FRESH = "data/nuclearcraft/recipe/rock_crusher/amethyst.json"
SMELT = "data/nuclearcraft/recipe/smelting/hafnium_dust.json"
TARGET = "data/nuclearcraft/recipe/target_chamber/"
TARGET_JOBS = (
    "antideuteron_annihilation", "antideuteron_production", "antiproton_annihilation",
    "antiproton_production", "pion_production",
)
WASTE_RECIPES = {TARGET + job + "_hafnium_ingot.json" for job in TARGET_JOBS}
REFERENCES = {
    NC: (DUST_TAG, INGOT_TAG, MANUFACTORY, FRESH, SMELT, "data/nuclearcraft/recipe/manufactory.json",
         "data/nuclearcraft/recipe/assembler/advanced_processor.json",
         "data/nuclearcraft/recipe/assembler/elite_processor.json", *sorted(WASTE_RECIPES)),
    PB: ("data/productivebees/productivebees/gems/amethyst.json",
         "data/productivebees/recipe/bee_produce/gems/amethyst_bee.json",
         "data/productivebees/recipe/centrifuge/gems/honeycomb_amethyst.json"),
    MA: ("data/mysticalagriculture/recipe/essence/minecraft/amethyst.json",),
}
VANILLA_CRAFT = "data/minecraft/recipe/amethyst_block.json"
RESULT = "PASS native Manufactory codecs, four-to-one Hafnium scrap custody, and original net supply"


def digest(raw):
    return sha256(raw).hexdigest()


def scan_jar(row):
    name, pin, source = row
    if isinstance(source, Path):
        with source.open("rb") as file:
            require(file_digest(file, "sha256").hexdigest() == pin, f"Provider bytes differ: {name}")
    else:
        require(digest(source.getbuffer()) == pin, f"Embedded bytes differ: {name}")
    references, waste, tags = {}, {}, {}
    with ZipFile(source) as jar:
        for path in REFERENCES.get(name, ()):
            references[path] = jar.read(path)
        for path in jar.namelist():
            if path in (DUST_TAG, INGOT_TAG):
                tags[path] = json.loads(jar.read(path))
            if path.startswith("data/") and "/recipe/" in path and path.endswith(".json"):
                raw = jar.read(path)
                if WASTE.encode() in raw:
                    waste[path] = digest(raw)
    return name, references, waste, tags


def scan_archive(archive):
    for path in archive.namelist():
        require(not path.endswith((RECIPE, GUIDE, DUST_TAG, INGOT_TAG, MANUFACTORY, FRESH, SMELT, VANILLA_CRAFT)),
                "Already owned native or proposed resource: " + path)
        if "kubejs/" in path and path.endswith((".js", ".json", ".toml")):
            require(WASTE.encode() not in archive.read(path), "Unexpected existing exact scrap overlay: " + path)


def verify_selection():
    profiles, native, matching, tags = {}, {}, {}, {}
    seen = set()
    client_name, server_name = ("ATM10-Expanded-Client.zip", "ATM10-Expanded-Server.zip")
    client_prefix = "overrides/atm10-expanded/"
    audits = ROOT / "reference/audits"
    for version_number in (196, 197):
        for role in ("", "-stellar-1", "-mobility-1", "-skyfall-1"):
            version = f"0.1.0-dev.integrated.{version_number}" + (role[:-2] + ".1" if role else "")
            receipt = audits / f"integrated-development-candidate-{version_number}{role}.json"
            selected = json.loads(receipt.read_text(encoding="utf-8-sig"))
            folder = ROOT / "testing/packaged-candidates" / version
            require(selected["version"] == version and ROOT / selected["archive_directory"] == folder,
                    "Unexpected exact release receipt path")
            pins = selected["archive_sha256"]
            check(folder / client_name, pins[client_name])
            check(folder / server_name, pins[server_name])
            with ZipFile(folder / client_name) as client, ZipFile(folder / server_name) as server:
                raw = server.read("release-lock.json")
                require(raw == client.read(client_prefix + "release-lock.json")
                        and digest(raw) == selected["shared_lock_sha256"], "Paired release lock differs")
                lock = json.loads(raw)
                require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266"),
                        "Unexpected exact runtime")
                require(PROVIDERS.items() <= IO["locked_jars"](lock).items(), "Selected native providers differ")
                addition, = [row for row in lock["additions"] if row["mod_id"] == "nuclearcraft"]
                require(addition["client"] and addition["server"] and addition["sha256"] == PROVIDERS[NC],
                        "Exact NuclearCraft must be selected on both sides")
                scan_archive(client)
                scan_archive(server)
                category = server.read("overlay/" + CATEGORY)
                require(category == client.read(client_prefix + "overlay/" + CATEGORY), "Guide category sides differ")
                rows = [entry for entry in RECIPES["all_recipe_providers"](server, lock) if entry[:2] not in seen]
                seen.update(entry[:2] for entry in rows)
                with ThreadPoolExecutor(max_workers=6) as workers:
                    for name, references, waste, grade_tags in workers.map(scan_jar, rows):
                        native.update(references)
                        for path, pin in waste.items():
                            matching[f"{name}/{path}"] = pin
                        for path, tag in grade_tags.items():
                            tags.setdefault(path, {})[name] = tag
            profiles[version] = {
                "client": pins[client_name], "server": pins[server_name], "lock": selected["shared_lock_sha256"],
                "comparison_receipt": digest(receipt.read_bytes()), "field_manual_category": digest(category),
            }
    for filename in ("ServerFiles-8.6.zip", "All-the-Mods-10-8.6.zip"):
        with ZipFile(ROOT / "downloads" / filename) as archive:
            scan_archive(archive)
    require(set(matching) == {f"{NC}/{path}" for path in WASTE_RECIPES}, "Stock direct scrap recipe coverage differs")
    require(tags == {DUST_TAG: {NC: {"values": [DUST]}}, INGOT_TAG: {NC: {"values": [INGOT]}}},
            "Ordinary grades must remain exact singleton tags")
    check(IO["EXTRA"], "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd")
    with ZipFile(IO["EXTRA"]) as vanilla:
        native[VANILLA_CRAFT] = vanilla.read(VANILLA_CRAFT)
    return profiles, native, matching, len(seen)


def audit_balance(native, recipe):
    data = {path: json.loads(raw) for path, raw in native.items()}
    for path in WASTE_RECIPES:
        require(data[path]["item_inputs"] == [{"count": 1, "tag": "c:ingots/hafnium"}]
                and data[path]["item_outputs"] == [{"item": WASTE}], "Native waste must follow one paid ingot")
    for name in ("advanced_processor", "elite_processor"):
        doc = data[f"data/nuclearcraft/recipe/assembler/{name}.json"]
        require({"tag": "c:dusts/hafnium", "count": 1} in doc["item_inputs"]
                and doc["item_outputs"] == [{"item": f"nuclearcraft:{name}"}], "Actual dust consumer differs")
    require(data[SMELT]["ingredient"] == {"tag": "c:dusts/hafnium"}
            and data[SMELT]["result"] == {"count": 1, "id": INGOT}, "Native remelt lot differs")
    require(recipe == {
        "type": "nuclearcraft:manufactory", "item_inputs": [{"item": WASTE, "count": 4}],
        "item_outputs": [{"item": DUST, "count": 1}], "energy_per_tick": 75, "process_time": 600,
    }, "Unexpected recovery recipe scope, cost or recipe identity")
    fresh = data[FRESH]
    require(fresh["item_inputs"] == [{"count": 32, "item": "minecraft:amethyst_block"}]
            and fresh["item_outputs"] == [{"tag": "c:dusts/yttrium"}, {"tag": "c:dusts/hafnium"}]
            and (fresh["energy_per_tick"], fresh["process_time"]) == (105, 200), "Primary Hafnium supply differs")
    bee, hive, comb = (data[path] for path in REFERENCES[PB])
    crop = data[REFERENCES[MA][0]]
    craft = data[VANILLA_CRAFT]
    require(bee["flowerTag"] == "productivebees:flowers/amethyst"
            and hive["ingredient"] == "productivebees:amethyst"
            and hive["results"][0]["item"]["item"] == "productivebees:configurable_honeycomb"
            and comb["ingredient"]["components"] == {"productivebees:bee_type": "productivebees:amethyst"}
            and {"item": {"item": "minecraft:amethyst_shard"}, "chance": 0.3} in comb["outputs"]
            and crop["pattern"] == ["EEE", "E E", "EEE"] and crop["result"] == {"id": "minecraft:amethyst_shard", "count": 20}
            and craft["pattern"] == ["##", "##"] and list(craft["key"].values()) == [{"item": "minecraft:amethyst_shard"}]
            and craft["result"] == {"count": 1, "id": "minecraft:amethyst_block"}, "Original renewable Amethyst inputs differ")
    return {
        "minimum_original_ingots_per_batch": 4, "base_power_fe_per_tick": 75, "base_ticks": 600, "base_fe": 45000,
        "ordinary_dust_output": 1, "maximum_ingot_recovery": 1, "minimum_target_metal_spent": 3,
        "primary_amethyst_blocks": 32, "primary_base_fe": 21000,
    }


def verify_processor(nc):
    def disassemble(class_name):
        return invoke("javap", "-p", "-c", "-classpath", nc, class_name)

    native = disassemble("igentuman.nc.recipe.RecipeInfo")
    begin = method(native, "private boolean tryStartRecipe(net.minecraft.world.item.crafting.Recipe<?>, int);")
    fit = method(native, "private int findMaximumParallelism(")
    debit = method(native, "private void consumeInputs(")
    payout = method(native, "public boolean produceOutputs();")
    registry = disassemble("igentuman.nc.setup.entries.Processors")
    definition = registry.split("String manufactory", 1)[1].split("Method proc:", 1)[0]
    base = disassemble("igentuman.nc.block_entity.GlobalBlockEntity")
    require("iconst_1" in method(base, "public boolean shouldConsumeItemInputs();")
            and "RecipeInfo.tick:" in method(base, "public void serverTick();"), "Native processor no longer debits items")
    require(re.search(r"iconst_0\s+\d+: iconst_1\s+\d+: iconst_0\s+\d+: iconst_1\s+\d+: bipush\s+13", definition),
            "Expected one solid input and one solid output, no fluid slots")
    require(begin.index("findMaximumParallelism:") < begin.index("consumeInputs:")
            and all(token in fit for token in ("canFitOutputs:", "itemInputAssignment:"))
            and debit.index("SizedIngredient.count:") < debit.index("imul") < debit.index("ItemCapabilityHandler.extractItem:")
            and payout.index("getOutputStack:") < payout.index("scaled:") < payout.index("ItemCapabilityHandler.setStackInSlot:"),
            "Native capacity, exact reservation or completion ordering changed")
    target = disassemble("igentuman.nc.multiblock.particle_chamber.TargetChamberLogic")
    tick = method(target, "protected void process(")
    reserve = method(target, "private static boolean reserveTargetInput(")
    require(tick.index("reserveTargetInput:") < tick.index("emitMaterialOutput:") < tick.rindex("finishCycle:")
            and "ItemCapabilityHandler.extractItem:" in reserve and "SizedIngredient.count:" in reserve,
            "Stock waste falls outside the verified paid target boundary")


def fixture(work, nc, native):
    paths = [work / name for name in ("stock_manufactory.json", "stock_rock_crusher.json")]
    for path, resource in zip(paths, (MANUFACTORY, FRESH), strict=True):
        path.write_bytes(native[resource])
    cp = os.pathsep.join((IO["classpath"](work), nc.as_posix()))
    inputs = (SOURCE / "HafniumRecoveryFixture.java", SOURCE / RECIPE, *paths)
    args = work / "native-fixture.args"
    args.write_text(f'-Xmx256m\n--class-path "{cp}"\n' + "".join(f'"{p.as_posix()}"\n' for p in inputs), encoding="utf-8")
    stdout = invoke("java", "@" + str(args), cwd=work)
    require(stdout.strip().splitlines()[-1].endswith(RESULT), "Detached native Hafnium semantics differ")


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Expected owned build output path")
    payload = {name: (SOURCE / name).read_bytes() for name in (RECIPE, GUIDE)}
    require(json.loads(payload[GUIDE])["category"] == "atm10expanded:operations", "Field Manual category differs")
    profiles, native, waste, providers_reviewed = verify_selection()
    balance = audit_balance(native, json.loads(payload[RECIPE]))
    nc = ROOT / "downloads/candidates" / NC
    check(nc, PROVIDERS[NC])
    verify_processor(nc)
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="hafnium-", dir=OUT) as directory:
        work = Path(directory)
        fixture(work, nc, native)
        archive = work / ARTIFACT
        write_zip(archive, payload)
        with ZipFile(archive) as loaded:
            require({key: loaded.read(key) for key in loaded.namelist()} == payload, "Unexpected overlay resources")
        binary = archive.read_bytes()
    report = {
        "requirements": ["RES-02"], "side": "both", "base_balance": balance, "artifact": ARTIFACT,
        "artifact_sha256": digest(binary), "selected_profiles": profiles,
        "compared_native_server_jars": providers_reviewed, "selected_provider_sha256": PROVIDERS,
        "stock_direct_waste_recipe_sha256": waste, "native_detached_fixture": RESULT,
        "exact_native_resource_sha256": {path: digest(raw) for path, raw in native.items()},
        "overlay_sha256": {path: digest(raw) for path, raw in payload.items()},
        "source_sha256": {p.relative_to(SOURCE).as_posix(): digest(p.read_bytes()) for p in SOURCE.rglob("*") if p.is_file()},
        "minecraft_launched": False,
    }
    for name, content in ((ARTIFACT, binary), ("verification.json", (json.dumps(report, indent=2, sort_keys=True) + "\n").encode())):
        publish(OUT / name, content)
        print(digest(content), (OUT / name).relative_to(ROOT))
    print(RESULT)


if __name__ == "__main__":
    main()
