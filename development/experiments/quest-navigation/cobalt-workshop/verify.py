"""Create and verify the additive Cobalt workshop quest data against Integrated.194."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[3]
sys.path.insert(0, str(ROOT / "development/tools"))
from audit_candidate_quests import installed_quest_resources, quest_comparison
from audit_original_quests import JAVA, RUNTIME, ftb_classpath, read_records, run_parser, summarize
from build_release import CLIENT, EXPECTED_CLIENT, EXPECTED_SERVER, SERVER, locked_jars, sha256 as file_digest, write_zip
from check_staged_release import PREFIX

OUT = ROOT / "testing/cobalt-workshop-quests-build"
NAME = "atmx-cobalt-workshop-quests-0.1.0.zip"
BASE = "integrated-development-candidate-194"
CHAPTER = "config/ftbquests/quests/chapters/atmx_cobalt_workshop.snbt"
ENGLISH = "config/ftbquests/quests/lang/en_us/chapters/atmx_cobalt_workshop.snbt"
GROUP = "7151F58F79E0DD2D"
ALTAR_LINK = "0B37355262121DD5"
ORDER = 48
CROP_ID = "mysticalagriculture:cobalt"
RAW_ID = "nuclearcraft:raw_cobalt"
NC = "NuclearCraft-1.21.1-1.3.14.jar"
MA = "MysticalAgriculture-1.21.1-8.0.29.jar"
POT = "botanypotsmystical-neoforge-1.21.1-21.1.12.jar"
PROVIDERS = {
    NC: "d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f",
    MA: "15c2cbde18f25d228b8da26d8c6a040f217f24cc73084b8176d3e18e7140971e",
    POT: "f7c67bb0fce976b8dfdd1c07e499fbdc472e1e97305ca7ae5e57ccba780f293e",
    "botanypots-neoforge-1.21.1-21.1.44.jar": "45b23ac195511f724f62ab5f0c2d7a1c2c2403ff324a7403a1142e28a7d65edd",
    "MysticalCustomization-1.21.1-6.0.2.jar": "70c63d765ec2bc0ab6e76097af08f6e0aa854f6c737bca828f50ec5b2d7e0f48",
    "ftb-quests-neoforge-2101.1.38.jar": "3752657a82c69b0a80c034700df86f1a3d7c5f3e3aad814b5af748b9082a834b",
    "ftb-library-neoforge-2101.1.39.jar": "ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95",
}
CROP_CONFIG = "config/mysticalcustomization/configure-crops.json"
ESSENCE = "kubejs/data/atm10expanded/recipe/cobalt_essence.json"
BATCH = "kubejs/data/atm10expanded/recipe/cobalt_raw_rock_crusher_batch.json"
OVERLAYS = {
    CROP_CONFIG: "4b9e1a75bed5063ae01de3e4dcc03061e3b6415ca5791adf66fd58cfbecf9405",
    ESSENCE: "8db2408a963bc7a8c828bba5c3bbb92f6516a2fc22feadb970ce0342d50707ce",
    BATCH: "99df30334a6bf86f6ca11bc539ed558da1f90614da37c99f2063a57a56081c74",
}
MACHINE_PATH = "data/nuclearcraft/recipe/"
NATIVE_RESULT = "PASS native FTB syntax, exact four non-consuming milestones, and English workshop costs"


def digest(raw):
    return sha256(raw).hexdigest()


def verify_pair(receipt, proposed):
    directory = (ROOT / receipt["archive_directory"]).resolve(strict=True)
    assert directory.parent == ROOT / "testing/packaged-candidates" and directory.name == receipt["version"]
    for name, pin in receipt["archive_sha256"].items():
        assert file_digest(directory / name) == pin, name
    with ZipFile(directory / "ATM10-Expanded-Server.zip") as server, ZipFile(directory / "ATM10-Expanded-Client.zip") as client:
        lock_bytes = server.read("release-lock.json")
        assert digest(lock_bytes) == receipt["shared_lock_sha256"] and lock_bytes == client.read(PREFIX + "release-lock.json")
        lock = json.loads(lock_bytes)
        assert (lock["version"], lock["minecraft"], lock["neoforge"]) == (receipt["version"], "1.21.1", "21.1.266")
        assert PROVIDERS.items() <= locked_jars(lock).items()
        assert not proposed.keys() & (lock["overlay_sha256"].keys() | lock["server_overlay_sha256"].keys())
        for path, pin in OVERLAYS.items():
            selected = server.read("overlay/" + path)
            assert digest(selected) == pin and selected == client.read(PREFIX + "overlay/" + path), path
        crop = json.loads(server.read("overlay/" + CROP_CONFIG))[CROP_ID]
        essence = json.loads(server.read("overlay/" + ESSENCE))
        batch = json.loads(server.read("overlay/" + BATCH))
        assert crop["enabled"] is True and crop["ingredient"] == {"item": "nuclearcraft:cobalt_block"}
        assert crop["recipes"] == {"crafting": False, "infusion": True, "reprocessor": False}
        assert essence["result"] == {"id": RAW_ID, "count": 1} and essence["pattern"] == ["EEE", "E E", "EEE"]
        assert batch == {"type": "nuclearcraft:rock_crusher", "energy_per_tick": 105,
                         "process_time": 1200, "item_inputs": [{"count": 12, "item": RAW_ID}],
                         "item_outputs": [{"count": 20, "item": "nuclearcraft:cobalt_dust"}]}
        for path in server.namelist():
            if path.startswith("overlay/config/ftbquests/quests/chapters/") and path.endswith(".snbt"):
                text = server.read(path)
                if GROUP.encode() in text:
                    match = re.search(rb"\border_index:\s*(\d+)", text)
                    assert match is None or int(match[1]) != ORDER, path
        provider, = (row for row in lock["additions"] if row["mod_id"] == "nuclearcraft")
        assert provider["filename"] == provider["cache_filename"] == NC and provider["server"] and provider["client"]
        assert provider["client_reference"] in json.loads(client.read("manifest.json"))["files"]


def stock_recipes(nuclearcraft):
    observations = {}
    with ZipFile(SERVER) as upstream:
        jars = {name: upstream.read("mods/" + name) for name in (MA, POT)}
    for name, raw in jars.items():
        assert digest(raw) == PROVIDERS[name]

    def read(jar, name):
        raw = jar.read(name)
        observations[name] = digest(raw)
        return json.loads(raw)

    with ZipFile(BytesIO(jars[MA])) as ma, ZipFile(BytesIO(jars[POT])) as pots, ZipFile(BytesIO(nuclearcraft)) as nc:
        infusion = read(ma, "data/mysticalagriculture/recipe/seed/infusion/cobalt.json")
        bases = [slot["component"] for slot in infusion["ingredients"]]
        assert infusion["input"]["component"] == "seed" and bases == ["material", "essence"] * 4
        assert infusion["result"] == {"id": CROP_ID + "_seeds", "count": 1}
        pot = read(pots, "data/botanypots/recipe/mysticalagriculture/crop/cobalt_seeds.json")
        assert pot["type"] == "botanypotsmystical:mystical_crop" and pot["crop_id"] == CROP_ID
        for ore in ("cobalt_ore", "cobalt_deepslate_ore"):
            loot = read(nc, f"data/nuclearcraft/loot_table/blocks/{ore}.json")
            assert RAW_ID in {entry["name"] for entry in loot["pools"][0]["entries"][0]["children"]}
        smelt = read(nc, MACHINE_PATH + "smelting/raw_cobalt.json")
        assert smelt["result"] == {"id": "nuclearcraft:cobalt_ingot", "count": 1}
        block = read(nc, MACHINE_PATH + "cobalt_block.json")
        assert len(block["ingredients"]) == 9 and block["result"] == {"id": "nuclearcraft:cobalt_block", "count": 1}
        machine = read(nc, MACHINE_PATH + "rock_crusher.json")
        assert sorted("".join(machine["pattern"])) == sorted("PPPPAAMCT")
        ordinary = read(nc, MACHINE_PATH + "manufactory/cobalt_raw.json")
        assert ordinary["item_inputs"] == [{"count": 1, "tag": "c:raw_materials/cobalt"}]
        assert ordinary["item_outputs"] == [{"count": 2, "tag": "c:dusts/cobalt"}]
        assert (ordinary["energy_per_tick"], ordinary["process_time"]) == (50, 200)
        heat_sink = read(nc, MACHINE_PATH + "cobalt_heat_sink.json")
        casing = read(nc, MACHINE_PATH + "empty_heat_sink.json")
        assert heat_sink["pattern"] == [" I ", "IBI", " I "] and heat_sink["key"]["I"] == {"tag": "c:dusts/cobalt"}
        assert heat_sink["result"] == {"id": "nuclearcraft:cobalt_heat_sink", "count": 1}
        assert sorted("".join(casing["pattern"])) == sorted("TTTTIIAAB")
    return observations


def verify_quests(work, receipt, new_files):
    _, before, library = installed_quest_resources(receipt, work)
    assert new_files.keys().isdisjoint(before)
    assert not any(b"cobalt" in data.lower() for path, data in before.items() if "/chapters/" in path and path.endswith(".snbt"))
    for label, files in (("before", before), ("after", before | new_files)):
        archive = work / (label + ".zip")
        write_zip(archive, files)
        source = run_parser(work / label, archive=archive)
        assert source["ftb_library_sha256"] == library and summarize(work / label, source)["status"] == "PASSED"
    original = read_records(work / "before")
    updated = read_records(work / "after")
    changes = quest_comparison(original, updated)
    assert changes["new_unique_quests"] == 4 and not changes["removed_original_quest_ids"]
    chapter, = (row for row in updated if row[0] == "chapter" and row[2] == Path(CHAPTER).name)
    quests = [row for row in updated if row[0] == "quest" and row[2] == chapter[1]]
    assert [row[3] for row in quests] == ["", *(row[1] for row in quests[:-1])]
    assert [row[3] for row in updated if row[0] == "link" and row[2] == chapter[1]] == [ALTAR_LINK]
    assert ALTAR_LINK in {row[1] for row in original if row[0] == "quest"}
    cp, pin = ftb_classpath(RUNTIME)
    assert pin == library
    arguments = work / "language.args"
    sources = (SOURCE / "ReadCobaltQuests.java", SOURCE / CHAPTER, SOURCE / ENGLISH)
    arguments.write_text(f'-Xmx128m -cp "{cp}" ' + " ".join(f'"{path.as_posix()}"' for path in sources) + "\n",
                         encoding="utf-8")
    output = subprocess.check_output([str(JAVA), "@" + str(arguments)], cwd=work, text=True, encoding="utf-8", timeout=90)
    assert NATIVE_RESULT in output, output
    return library, chapter[1]


def main():
    assert OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing")
    assert (file_digest(CLIENT), file_digest(SERVER)) == (EXPECTED_CLIENT, EXPECTED_SERVER)
    new_files = {name: (SOURCE / name).read_bytes() for name in (CHAPTER, ENGLISH)}
    profiles = {}
    for suffix in ("", "-stellar-1", "-mobility-1", "-skyfall-1"):
        receipt = json.loads((ROOT / f"reference/audits/{BASE}{suffix}.json").read_bytes())
        verify_pair(receipt, new_files)
        profiles[receipt["version"]] = {
            "archive_sha256": receipt["archive_sha256"], "shared_lock_sha256": receipt["shared_lock_sha256"],
        }
        if not suffix:
            standard = receipt
    native = (ROOT / "downloads/candidates" / NC).read_bytes()
    assert digest(native) == PROVIDERS[NC]
    resources = stock_recipes(native)

    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="cobalt-quests-", dir=OUT) as scratch:
        work = Path(scratch)
        library, chapter_id = verify_quests(work, standard, new_files)
        archive = work / NAME
        write_zip(archive, new_files)
        raw = archive.read_bytes()
        with ZipFile(archive) as test:
            assert {name: test.read(name) for name in test.namelist()} == new_files

    proof = {
        "requirements": ["RES-01", "RES-02", "QUEST-03"], "side": "both", "chapter_id": chapter_id,
        "quest_rewards": 0, "native_link": ALTAR_LINK, "new_optional_quests": 4, "minecraft_launched": False,
        "profiles": profiles, "provider_sha256": PROVIDERS, "ftb_library_sha256": library, "fixture": NATIVE_RESULT,
        "stock_native_resources_sha256": resources, "exact_selected_cultivation_sha256": OVERLAYS,
        "archive_name": NAME, "archive_sha256": digest(raw),
        "overlay_sha256": {name: digest(data) for name, data in new_files.items()},
        "source_sha256": {path.relative_to(SOURCE).as_posix(): digest(path.read_bytes())
                          for path in sorted(SOURCE.rglob("*")) if path.is_file()},
    }
    for name, data in ((NAME, raw), ("verification.json", (json.dumps(proof, indent=2, sort_keys=True) + "\n").encode())):
        target = OUT / name
        if target.exists():
            assert target.read_bytes() == data, target
        else:
            with target.open("xb") as stream:
                stream.write(data)
        print(digest(data), target.relative_to(ROOT))
    print(NATIVE_RESULT)


if __name__ == "__main__":
    main()
