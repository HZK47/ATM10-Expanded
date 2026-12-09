"""Verify and build the paid same-grade Frozen Queen gem exchange."""
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
IO = run_path(str(SOURCE.parent / "paid-water-separator/build.py"))
ROOT = IO["ROOT"]
OUT = ROOT / "testing/frozen-queen-gem-cutting-build"
ARTIFACT = "atmx-frozen-queen-gem-cutting-0.1.0.zip"
APOTH = "Apotheosis-1.21.1-8.9.0.jar"
PLACEBO = "Placebo-1.21.1-9.9.4.jar"
ATTRIBUTES = "ApothicAttributes-1.21.1-2.11.0.jar"
TWILIGHT = "twilightforest-1.21.1-4.8.3345-universal.jar"
KUBEJS = "kubejs-neoforge-2101.7.2-build.381.jar"
PINS = {
    APOTH: "23a8b4a21d0d8744f097c77c8a96fcba14c4b95f3b1bb542412f40dab272872e",
    PLACEBO: "d8952c019d6e54befe37155bc9876985ec57bf73dd33872115c7a65ac6bceba0",
    ATTRIBUTES: "17c42bb6dd5c0d820fe090e1bb5959578cd5ab7b70caf98a2a59b319fcc7e1ba",
    TWILIGHT: "493da16d10210f9f53a3c33b3d8fcb4ae9b14016ee420d753c894562bd9aba35",
    KUBEJS: "e4539156a6e93badf140d050306d2b4d7975037541b3c51f746cf78bf6fe14a2",
}
RECIPE = "kubejs/data/atm10expanded/recipe/gem_cutting/frozen_queen_twilight_cut.json"
MAGE_SLAYER = "kubejs/data/atm10expanded/recipe/gem_cutting/mage_slayer_end_exchange.json"
BOOK = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
GUIDE = BOOK + "entries/frozen_queen_gem_cutting.json"
CATEGORY = BOOK + "categories/operations.json"
FOREST = "apotheosis:twilight/forest"
QUEEN = "apotheosis:twilight/queen"
DUST = "apotheosis:gem_dust"
RESULT = "PASS native Gem Cutting codec, strict family and grade, four/one/one reagent debit, and one paid result"


def digest(raw):
    return sha256(raw).hexdigest()


def selected_profiles(payload):
    profiles = {}
    for release in ("195", "196"):
        for suffix in ("", "-mobility-1", "-skyfall-1", "-stellar-1"):
            receipt_path = ROOT / f"reference/audits/integrated-development-candidate-{release}{suffix}.json"
            receipt = json.loads(receipt_path.read_bytes())
            directory = (ROOT / receipt["archive_directory"]).resolve(strict=True)
            require(directory.parent == ROOT / "testing/packaged-candidates" and directory.name == receipt["version"],
                    "Use exact local candidate archive pair")
            for name, pin in receipt["archive_sha256"].items():
                IO["check"](directory / name, pin)
            with ZipFile(directory / "ATM10-Expanded-Client.zip") as client, ZipFile(directory / "ATM10-Expanded-Server.zip") as server:
                lock = server.read("release-lock.json")
                prefix = "overrides/atm10-expanded/"
                require(lock == client.read(prefix + "release-lock.json") and digest(lock) == receipt["shared_lock_sha256"],
                        "Exact paired lock differs")
                selected = json.loads(lock)
                require((selected["version"], selected["minecraft"], selected["neoforge"])
                        == (receipt["version"], "1.21.1", "21.1.266"), "Exact game tuple differs")
                require(PINS.items() <= IO["locked_jars"](selected).items(), "Native provider pins differ")
                require(not payload.keys() & (selected["overlay_sha256"].keys() | selected["server_overlay_sha256"].keys()),
                        "Overlay resource already owned")
                require(server.read("overlay/" + CATEGORY) == client.read(prefix + "overlay/" + CATEGORY),
                        "Field Manual category differs by side")
                for archive in (client, server):
                    for member in archive.namelist():
                        if "/recipe/gem_cutting/" not in member or not member.endswith(".json"):
                            continue
                        data = json.loads(archive.read(member))
                        require(member.endswith(MAGE_SLAYER) and data["output"]["components"]["apotheosis:gem"] == "apotheosis:the_end/mageslayer",
                                "An existing exchange might overlap the same Twilight family")
            profiles[receipt["version"]] = {"lock_sha256": receipt["shared_lock_sha256"], "archive_sha256": receipt["archive_sha256"]}
    return profiles


def native_data(paths, custom):
    resources = {}

    def read(archive, name):
        data = archive.read(name)
        resources[name] = digest(data)
        return json.loads(data)

    with ZipFile(ROOT / "downloads/ServerFiles-8.6.zip") as original:
        require(not any(name.endswith((RECIPE, GUIDE)) for name in original.namelist()), "Baseline owns an exchange resource")
    with ZipFile(paths[APOTH]) as apoth, ZipFile(paths[TWILIGHT]) as twilight:
        prefix = "data/apotheosis/"
        forest = read(apoth, prefix + "gems/twilight/forest.json")
        queen = read(apoth, prefix + "gems/twilight/queen.json")
        for family in (forest, queen):
            require(family["unique"] and family["constraints"] == {"dimensions": ["twilightforest:twilight_forest"]}
                    and family["min_purity"] == "flawed" and family["weights"] == {
                        "summit": {"quality": 2.0, "weight": 50}, "pinnacle": {"quality": 2.0, "weight": 50}
                    }, "Exact same-pool earned Twilight tier or uniqueness differs")
        cold, = [row for row in queen["bonuses"] if row.get("mob_effect") == "twilightforest:frosted"]
        require(cold["gem_class"]["types"] == ["apotheosis:bow", "apotheosis:trident"]
                and cold["target"] == "arrow_target"
                and cold["values"] == {"flawless": {"duration": 180, "amplifier": 1, "cooldown": 500},
                                       "perfect": {"duration": 240, "amplifier": 2, "cooldown": 500}},
                "Original specialization does not begin at the supported Flawless Bow/Trident grade")
        for name in apoth.namelist():
            if name.startswith(prefix + "recipe/gem_cutting/") and name.endswith(".json"):
                recipe = read(apoth, name)
                require(recipe["type"] == "apotheosis:purity_upgrade"
                        and all(ingredient["item"] == DUST for ingredient in recipe["left"]),
                        "An original cut competes with the new Pearl placement")
        salvage = read(apoth, prefix + "recipe/salvaging/gem/flawless.json")
        require(salvage["input"] == {"type": "apotheosis:gem", "purity": "flawless"}
                and salvage["outputs"] == [{"max_count": 7, "min_count": 4, "stack": {"count": 1, "id": DUST}}],
                "Same-grade native salvage value differs")
        loot = read(twilight, "data/twilightforest/loot_table/entities/alpha_yeti.json")
        entry, = [entry for pool in loot["pools"] for entry in pool["entries"] if entry["name"] == "twilightforest:ice_bomb"]
        require(entry["functions"][0]["function"] == "minecraft:set_count" and entry["functions"][0]["count"] == 6.0,
                "The native base Alpha Yeti should yield Ice Bombs")
        palace = read(twilight, "data/twilightforest/loot_table/blocks/aurora_block.json")
        require(palace["pools"][0]["entries"] == [{"type": "minecraft:item", "name": "twilightforest:aurora_block"}],
                "Native Aurora Block custody differs")

    require(custom["type"] == "apotheosis:basic_gem_cutting"
            and custom["base"] == {"type": "neoforge:components", "items": ["apotheosis:gem"], "strict": True,
                                   "components": {"apotheosis:gem": FOREST, "apotheosis:purity": "flawless"}}
            and custom["top"] == [{"item": "twilightforest:ice_bomb", "count": 4}]
            and custom["left"] == [{"item": "apotheosis:godforged_pearl", "count": 1}]
            and custom["right"] == [{"item": "twilightforest:aurora_block", "count": 1}]
            and custom["output"] == {"id": "apotheosis:gem", "count": 1,
                                     "components": {"apotheosis:gem": QUEEN, "apotheosis:purity": "flawless"}},
            "Expected one costly same-grade exact cut")
    return resources


def fixture(work, paths):
    def disassemble(name):
        return IO["invoke"]("javap", "-p", "-c", "-classpath", paths[APOTH],
                            "dev.shadowsoffire.apotheosis.socket.gem.cutting." + name)

    menu = IO["split"](disassemble("GemCuttingMenu"), "public boolean clickMenuButton(")
    slot = IO["split"](disassemble("GemCuttingMenu$1"), "public int getSlotLimit(")
    require(menu.index("GemCuttingRecipe.matches:") < menu.index("GemCuttingRecipe.assemble:")
            < menu.index("GemCuttingRecipe.decrementInputs:") < menu.index("InternalItemHandler.setStackInSlot:")
            and "ifne" in slot and "iconst_1" in slot,
            "The native exact one-center-gem settlement changed")
    # Apply the installed Placebo publisher access transform only to the fixture's class view.
    # The exact archives and the shared data pack remain untouched.
    transformer = SOURCE.parent / "knightmetal-sword-refit/DetachedTextColorTransform.java"
    IO["check"](transformer, "505fd1a5fa5bd8c10d39fa68a453dde5e6bb99701195cfa4ff45626dbbe3eeb7")
    at_engine = IO["LIBRARIES"] / "net/neoforged/accesstransformers/10.0.1/accesstransformers-10.0.1.jar"
    IO["check"](at_engine, "89fb0dc3d68f8a5961f309ee110dad7d2c1094ba204595602b71e02e104838a1")
    with ZipFile(paths[PLACEBO]) as jar:
        declared_transform = jar.read("META-INF/accesstransformer.cfg")
    at_file = work / "placebo-at.cfg"
    at_file.write_bytes(declared_transform)
    transformed = work / "classes"
    local = IO["classpath"](work)
    game = next(Path(path) for path in local.split(os.pathsep) if path.endswith("-srg.jar"))
    cp = os.pathsep.join((local, at_engine.as_posix(), *(path.as_posix() for path in paths.values())))
    transform_args = work / "transform.args"
    transform_args.write_text(f'-Xmx128m --class-path "{cp}" "{transformer.as_posix()}" "{game.as_posix()}" '
                              f'"{at_file.as_posix()}" "{transformed.as_posix()}"\n', encoding="utf-8")
    IO["invoke"]("java", "@" + str(transform_args), cwd=work)
    cp = os.pathsep.join((transformed.as_posix(), cp))
    args = work / "fixture.args"
    args.write_text(f'-Xmx256m\n--class-path "{cp}"\n"{(SOURCE / "FrozenQueenFixture.java").as_posix()}"\n'
                    f'"{(SOURCE / RECIPE).as_posix()}"\n', encoding="utf-8")
    output = IO["invoke"]("java", "@" + str(args), cwd=work)
    require(RESULT in output, output)
    return digest(declared_transform)


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Only the isolated project output is supported")
    payload = {name: (SOURCE / name).read_bytes() for name in (RECIPE, GUIDE)}
    require(json.loads(payload[GUIDE])["category"] == "atm10expanded:operations", "Original guide category changed")
    profiles = selected_profiles(payload)
    paths = {name: ROOT / "downloads/ServerFiles-8.6/mods" / name for name in PINS}
    for name, path in paths.items():
        IO["check"](path, PINS[name])
    stock = native_data(paths, json.loads(payload[RECIPE]))
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="frozen-queen-", dir=OUT) as folder:
        work = Path(folder)
        stock["Placebo META-INF/accesstransformer.cfg"] = fixture(work, paths)
        archive = work / ARTIFACT
        IO["write_zip"](archive, payload)
        raw = archive.read_bytes()
        with ZipFile(archive) as output:
            require({name: output.read(name) for name in output.namelist()} == payload, "Two shared additive resources expected")
    proof = {
        "requirements": ["GEAR-01", "GEAR-502"], "side": "both", "profiles": profiles, "provider_sha256": PINS,
        "native_member_sha256": stock, "fixture": RESULT, "minecraft_launched": False,
        "artifact": ARTIFACT, "artifact_sha256": digest(raw), "same_grade_salvage": {"min_dust": 4, "max_dust": 7},
        "overlay_sha256": {key: digest(data) for key, data in payload.items()},
        "source_sha256": {path.relative_to(SOURCE).as_posix(): digest(path.read_bytes())
                          for path in sorted(SOURCE.rglob("*")) if path.is_file()},
    }
    for name, body in ((ARTIFACT, raw), ("verification.json", (json.dumps(proof, indent=2, sort_keys=True) + "\n").encode())):
        IO["publish"](OUT / name, body)
        print(digest(body), (OUT / name).relative_to(ROOT))
    print(RESULT)


require = IO["require"]
if __name__ == "__main__":
    main()
