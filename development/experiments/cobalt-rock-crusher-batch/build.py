"""Build and verify the exact shared NuclearCraft Raw Cobalt batch overlay."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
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
OUT = ROOT / "testing/cobalt-rock-crusher-batch-build"
ARTIFACT = "atmx-cobalt-rock-crusher-batch-0.1.0.zip"
VERSION = "0.1.0-dev.integrated.192"
PAIRS = {
    VERSION: (
        "2a7bf5be997bdfedca782215795105ed1c339520cf8e02e1abaa9bb0207d1f41",
        "34227ef6a31dcf87e5959792ee302de8412a5e6b82706868f7a631929d60bc28",
        "97d5b05760e3b2a449309f48b74995a0df983130d56869da79b6b5368a6e5c8e",
    ),
    VERSION + "-mobility.1": (
        "8454c6df7f6287164b68963cb80d7f08bb183a2f0ca381f1c5a3d3e5e478a5a9",
        "05d50b34d6271199afae2092d888d3d054dfa738778e490bed892051669253dc",
        "43cbd6e5b69e85d9b4583f0012f088656ed39ca4899b888323cf8e54a5bb0864",
    ),
    VERSION + "-skyfall.1": (
        "25935eb7529e599a724c26b24dfd7575454a2106f58784626b7707aff8d0b2f2",
        "fb54e2d33efeb4770ccc8f8e9f5a13c1e66a5e7e0cc164c9180295c5fea0277b",
        "f8fecd2443969f3554e4672ee183b67d46b3a0b6e6027d7fa9dd7e143ce5e2c6",
    ),
    VERSION + "-stellar.1": (
        "e9f5acec9d6fdf9eafb7d29006d8369186dadd1431f0d33fcb6212e6d5e201af",
        "d9ca52448c960fe84437a823a3b2984166ceee020666c2af9cd572b8d0b76493",
        "889d5172b3e04c35760692d8f7f35a861f7ac087b5899f1eafb6068f8118d463",
    ),
}
NC = "NuclearCraft-1.21.1-1.3.14.jar"
IE = "ImmersiveEngineering-1.21.1-12.4.2-194.jar"
MI = "Modern-Industrialization-2.5.12.jar"
KUBEJS = "kubejs-neoforge-2101.7.2-build.381.jar"
PROVIDERS = {
    NC: "d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f",
    IE: "45942985a4a4aebf265b8e22a0c54a96208637471f36f2532ff5d4911322debc",
    MI: "56f59a5a4481c98d44fa1c582e577b7324e43788227cab5ba66b5b17eeab5262",
    KUBEJS: "e4539156a6e93badf140d050306d2b4d7975037541b3c51f746cf78bf6fe14a2",
}
RECIPE = "kubejs/data/atm10expanded/recipe/cobalt_raw_rock_crusher_batch.json"
BOOK = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
GUIDE = BOOK + "entries/cobalt_rock_crusher_batch.json"
CATEGORY = BOOK + "categories/operations.json"
CROP = "kubejs/data/atm10expanded/recipe/cobalt_essence.json"
CROP_PIN = "8db2408a963bc7a8c828bba5c3bbb92f6516a2fc22feadb970ce0342d50707ce"
MACHINE = "data/nuclearcraft/recipe/rock_crusher.json"
ORE = "data/nuclearcraft/recipe/rock_crusher/cobalt_ore.json"
SINGLE = "data/nuclearcraft/recipe/manufactory/cobalt_raw.json"
SINK = "data/nuclearcraft/recipe/cobalt_heat_sink.json"
RAW_TAG = "data/c/tags/item/raw_materials/cobalt.json"
DUST_TAG = "data/c/tags/item/dusts/cobalt.json"
ORE_TAG = "data/c/tags/item/ores/cobalt.json"
BLOCK_TAG = "data/c/tags/item/storage_blocks/raw_cobalt.json"
TUNGSTEN_TAG = "data/c/tags/item/storage_blocks/raw_tungsten.json"
RAW = "nuclearcraft:raw_cobalt"
DUST = "nuclearcraft:cobalt_dust"
REFERENCES = {
    MACHINE: "6e62e76e6a3b933277465c855260301e4616a8be320b2dfe18c3e6a61992d2e3",
    ORE: "ef897ab2b508a27738fea6b5105c9a7f976ea742b1a1d88996f6e78dc73ae212",
    SINGLE: "7acf2d01e99f1e67ca6deee55bc29906f3847e4243231c589f13f1b77fede387",
    SINK: "32a7bb8b2018b4a25a4572ee854fff1af106e8ee6353b04d256155f992abf025",
    RAW_TAG: "9fbb51d194216284211bdd5093587b0b6fff3d685554acc482c82b8aed554749",
    DUST_TAG: "57aae81bd1c409cbbfa7c889102a2b05f4ce69a86f57a6d3f5e8cf3a94b6e71c",
    ORE_TAG: "1df7acbdfd3d6d20240aa5795bcc87696757bb5d17e8ea6d5999976da63e81e2",
}
COND = {"type": "neoforge:not", "value": {"type": "neoforge:tag_empty", "tag": "c:storage_blocks/raw_cobalt"}}
SEARCH = (RAW.encode(), b"c:raw_materials/cobalt", b"c:storage_blocks/raw_cobalt")
RESULT = "PASS native Cobalt codecs, exact grade and 12-to-20 lot, stock routes and full-output refusal"


def digest(data):
    return sha256(data).hexdigest()


def scan_jar(row):
    name, _, source = row
    found = {}
    with ZipFile(source) as jar:
        for path in jar.namelist():
            if path in (RAW_TAG, DUST_TAG, ORE_TAG, BLOCK_TAG, TUNGSTEN_TAG):
                found[path] = jar.read(path)
            if path.startswith("data/") and "/recipe/" in path and path.endswith(".json"):
                raw = jar.read(path)
                if any(term in raw for term in SEARCH):
                    found[path] = raw
    return name, found


def verify_selection():
    profiles = {}
    seen = set()
    tag_members = {}
    recipes = {}
    for version, (client_pin, server_pin, lock_pin) in PAIRS.items():
        folder = ROOT / "testing/packaged-candidates" / version
        client, server = (folder / f"ATM10-Expanded-{role}.zip" for role in ("Client", "Server"))
        check(client, client_pin)
        check(server, server_pin)
        with ZipFile(client) as client_zip, ZipFile(server) as server_zip:
            raw = server_zip.read("release-lock.json")
            prefix = "overrides/atm10-expanded/"
            require(raw == client_zip.read(prefix + "release-lock.json") and digest(raw) == lock_pin,
                    "Paired release lock changed")
            lock = json.loads(raw)
            require((lock["version"], lock["minecraft"], lock["neoforge"]) == (version, "1.21.1", "21.1.266"),
                    "Unexpected pack, loader or game version")
            require(PROVIDERS.items() <= IO["locked_jars"](lock).items(), "Pinned provider selection changed")
            addition, = [row for row in lock["additions"] if row["mod_id"] == "nuclearcraft"]
            require(addition["client"] and addition["server"] and addition["sha256"] == PROVIDERS[NC],
                    "Exact NuclearCraft is required on both sides")
            for archive in (client_zip, server_zip):
                for name in archive.namelist():
                    require(not name.endswith((RECIPE, GUIDE, BLOCK_TAG, *REFERENCES)), "Existing owned/native path: " + name)
                    if "overlay/" in name and name.endswith((".js", ".json")) and not name.endswith((CROP, BOOK + "entries/cobalt_cultivation.json")):
                        require(not any(term in archive.read(name) for term in SEARCH), "Unexpected exact Cobalt overlay: " + name)
            for resource in (CROP, CATEGORY):
                key = "overlay/" + resource
                require(client_zip.read(prefix + key) == server_zip.read(key), "Shared support overlay differs")
            require(digest(server_zip.read("overlay/" + CROP)) == CROP_PIN, "Exact Cobalt crop recipe changed")

            selected = [entry for entry in RECIPES["all_recipe_providers"](server_zip, lock) if entry[:2] not in seen]
            seen.update(entry[:2] for entry in selected)
            with ThreadPoolExecutor(max_workers=6) as workers:
                for filename, resources in workers.map(scan_jar, selected):
                    for path, data in resources.items():
                        if "/recipe/" in path:
                            recipes[filename + "/" + path] = data
                        else:
                            require(path != BLOCK_TAG, "A selected stock Cobalt block tag is present")
                            tag_members.setdefault(path, {})[filename] = json.loads(data)["values"]
        profiles[version] = dict(zip(("client", "server", "lock"), (client_pin, server_pin, lock_pin), strict=True))

    with ZipFile(ROOT / "downloads/ServerFiles-8.6.zip") as origin:
        legacy = [name for name in origin.namelist() if name.endswith((RECIPE, GUIDE, BLOCK_TAG))]
        require(not legacy, "Original overlays already own a proposed resource or raw block tag")
        for name in origin.namelist():
            if name.startswith("kubejs/") and name.endswith((".js", ".json")):
                require(not any(term in origin.read(name) for term in SEARCH), "Original exact Cobalt overlay: " + name)

    require(tag_members[RAW_TAG] == {NC: [RAW]} and tag_members[DUST_TAG] == {NC: [DUST]},
            "Raw or ordinary dust grade is no longer unique")
    require(tag_members[ORE_TAG] == {NC: ["nuclearcraft:cobalt_ore", "nuclearcraft:cobalt_deepslate_ore"]},
            "Native original ore membership changed")
    require("modern_industrialization:raw_tungsten_block" in tag_members[TUNGSTEN_TAG][MI],
            "Exact native Tungsten raw block differs")

    provider_inputs = {}
    for path, raw in sorted(recipes.items()):
        doc = json.loads(raw)
        if SEARCH[2] in raw:
            require(COND in doc["neoforge:conditions"], "Raw Cobalt block reference has no positive tag gate")
        # Preserve stock raw-producing routes and record their actual inputs. They do not consume the new dust.
        if path.endswith(("squeezer/ore/raw_cobalt.json", "laser_drill_ore/raw_materials/cobalt.json")):
            feed = doc.get("input_item", doc.get("catalyst"))
            require(feed in ({"tag": "c:ores/cobalt"}, {"item": "industrialforegoing:blue_laser_lens"}),
                    "Stock raw input unexpectedly depends on newly produced dust")
            provider_inputs[path] = feed
    require(len(provider_inputs) == 3, "Known selected ore and Laser Drill producers changed")
    return profiles, len(seen), tag_members, {p: digest(body) for p, body in sorted(recipes.items())}, provider_inputs


def audit_native(nc, custom):
    check(nc, PROVIDERS[NC])
    with ZipFile(nc) as jar:
        references = {path: jar.read(path) for path in REFERENCES}
    require({path: digest(raw) for path, raw in references.items()} == REFERENCES, "Unexpected native resource bytes")
    machine = json.loads(references[MACHINE])
    sink = json.loads(references[SINK])
    single = json.loads(references[SINGLE])
    require(machine["type"] == "minecraft:crafting_shaped" and machine["result"]["id"] == "nuclearcraft:rock_crusher"
            and machine["pattern"] == ["PMP", "ACA", "PTP"] and machine["key"]["T"] == {"tag": "c:ingots/tough_alloy"},
            "Original equipment investment differs")
    require(sink["result"]["id"] == "nuclearcraft:cobalt_heat_sink"
            and sum(row.count("I") for row in sink["pattern"]) == 4
            and sink["key"]["I"] == {"tag": "c:dusts/cobalt"}, "Original dust demand changed")
    output_count = custom["item_outputs"][0]["count"]
    input_count = custom["item_inputs"][0]["count"]
    require(custom == {
        "type": "nuclearcraft:rock_crusher",
        "energy_per_tick": 105,
        "item_inputs": [{"count": 12, "item": RAW}],
        "item_outputs": [{"count": 20, "item": DUST}],
        "process_time": 1200,
    }, "Designated recipe identity, payment, or output changed")
    native_dust = input_count * single["item_outputs"][0]["count"]
    native_ticks = input_count * single["process_time"]
    native_fe = native_ticks * single["energy_per_tick"]
    batch_ticks = custom["process_time"]
    batch_fe = batch_ticks * custom["energy_per_tick"]
    require(output_count < native_dust and batch_ticks < native_ticks and batch_fe > native_fe,
            "Expected faster paid batch trades yield and total energy")
    balance = {
        "raw_per_lot": input_count,
        "manufactory": {"dust": native_dust, "base_ticks": native_ticks, "base_fe": native_fe},
        "rock_crusher": {"dust": output_count, "base_ticks": batch_ticks, "base_fe": batch_fe},
        "ordinary_heat_sinks_per_lot_with_separate_casings": output_count // 4,
    }
    return references, balance


def verify_processor(nc):
    def disassemble(class_name):
        return invoke("javap", "-p", "-c", "-classpath", nc, class_name)

    native = disassemble("igentuman.nc.recipe.RecipeInfo")
    begin = method(native, "private boolean tryStartRecipe(net.minecraft.world.item.crafting.Recipe<?>, int);")
    fit = method(native, "private int findMaximumParallelism(")
    assign = method(native, "private boolean assignItemInput(")
    debit = method(native, "private void consumeInputs(")
    payout = method(native, "public boolean produceOutputs();")
    registry = disassemble("igentuman.nc.setup.entries.Processors")
    definition = registry.split("String rock_crusher", 1)[1].split("Method proc:", 1)[0]
    cap_method = method(registry, "private static void proc(")
    base = disassemble("igentuman.nc.block_entity.GlobalBlockEntity")
    require("iconst_1" in method(base, "public boolean shouldConsumeItemInputs();")
            and "RecipeInfo.tick:" in method(base, "public void serverTick();"),
            "Actual processor tick and item debit activation differ")
    require(re.search(r"iconst_0\s+\d+: iconst_1\s+\d+: iconst_0\s+\d+: iconst_3", definition)
            and "ModEntryBuilder.itemCap:" in cap_method, "Native Crusher slot shape changed")
    require(begin.index("findMaximumParallelism:") < begin.index("consumeInputs:")
            and "canFitOutputs:" in fit and "itemInputAssignment:" in fit
            and all(token in assign for token in ("SizedIngredient.count:", "scaledAmount:", "getCount:", "Ingredient.test:"))
            and debit.index("SizedIngredient.count:") < debit.index("imul") < debit.index("ItemCapabilityHandler.extractItem:")
            and payout.index("getOutputStack:") < payout.index("scaled:") < payout.index("ItemCapabilityHandler.setStackInSlot:"),
            "Actual native full-lot input/output transaction changed")
    return ("GlobalBlockEntity.serverTick -> RecipeInfo.tick -> findMaximumParallelism and exact scaled "
            "Ingredient assignment -> native extractItem at admission -> scaled native output after work")


def fixture(work, nc, native):
    args = work / "native-fixture.args"
    path_single = work / "manufactory.json"
    path_ore = work / "ore.json"
    path_single.write_bytes(native[SINGLE])
    path_ore.write_bytes(native[ORE])
    cp = os.pathsep.join((IO["classpath"](work), nc.as_posix()))
    sources = (SOURCE / "NativeCobaltBatchFixture.java", SOURCE / RECIPE, path_single, path_ore)
    args.write_text(f'-Xmx256m\n--class-path "{cp}"\n' + "".join(f'"{p.as_posix()}"\n' for p in sources), encoding="utf-8")
    stdout = invoke("java", "@" + str(args), cwd=work)
    require(stdout.strip().splitlines()[-1].endswith(RESULT), "Detached native Cobalt checks failed")


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Expected dedicated local evidence path")
    payload = {p: (SOURCE / p).read_bytes() for p in (RECIPE, GUIDE)}
    require(json.loads(payload[GUIDE])["category"] == "atm10expanded:operations", "Field Manual category differs")
    profiles, jars, tags, comparison_recipes, producers = verify_selection()
    nc = ROOT / "downloads/candidates" / NC
    native, balance = audit_native(nc, json.loads(payload[RECIPE]))
    transaction = verify_processor(nc)
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="cobalt-", dir=OUT) as directory:
        work = Path(directory)
        fixture(work, nc, native)
        archive = work / ARTIFACT
        write_zip(archive, payload)
        with ZipFile(archive) as loaded:
            require({key: loaded.read(key) for key in loaded.namelist()} == payload, "Two shared resources expected")
        binary = archive.read_bytes()
    report = {
        "requirements": ["RES-01", "RES-02"],
        "side": "both",
        "artifact": ARTIFACT,
        "artifact_sha256": digest(binary),
        "selected_profiles": profiles,
        "selected_providers_sha256": PROVIDERS,
        "direct_cobalt_recipe_members_sha256": comparison_recipes,
        "native_resource_sha256": REFERENCES | {CROP: CROP_PIN},
        "native_stock_producer_inputs": producers,
        "selected_server_jars_reviewed": jars,
        "exact_tag_members": tags,
        "native_static_transaction": transaction,
        "native_detached_fixture": RESULT,
        "base_balance": balance,
        "minecraft_launched": False,
        "overlay_sha256": {name: digest(raw) for name, raw in payload.items()},
        "source_sha256": {p.relative_to(SOURCE).as_posix(): digest(p.read_bytes())
                          for p in sorted(SOURCE.rglob("*")) if p.is_file()},
    }
    for name, data in ((ARTIFACT, binary), ("verification.json", (json.dumps(report, indent=2, sort_keys=True) + "\n").encode())):
        publish(OUT / name, data)
        print(digest(data), (OUT / name).relative_to(ROOT))
    print(RESULT)


if __name__ == "__main__":
    main()
