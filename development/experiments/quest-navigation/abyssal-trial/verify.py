"""Verify the optional Abyssal Trial quest branch against the exact Integrated.193 pairs."""

import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "development/tools"))
from audit_candidate_quests import digest, installed_quest_resources, quest_comparison
from audit_original_quests import JAVA, RUNTIME, ftb_classpath, read_records, run_parser, summarize
from build_release import CLIENT, EXPECTED_CLIENT, EXPECTED_SERVER, SERVER, sha256 as file_digest
from check_staged_release import PREFIX

BUILD = ROOT / "testing/abyssal-trial-quests-build"
BASE = "integrated-development-candidate-193"
CHAPTER = "config/ftbquests/quests/chapters/atmx_leviathan_abyssal_trial.snbt"
ENGLISH = "config/ftbquests/quests/lang/en_us/chapters/atmx_leviathan_abyssal_trial.snbt"
TRIAL = "atmx-leviathan-abyssal-trial-0.1.0.jar"
TRIAL_SHA = "e9fe0579b9b801f52b2ad6b5390d1206aff9b48f8d36945e8bf98137740a7661"
TARGETS = {"05850541675B2493", "45FBEABEBA7CC09E", "1C5EA7D62BAF2108", "746DE905D45A396C"}


def exact_profile(receipt, additions):
    root = (ROOT / receipt["archive_directory"]).resolve(strict=True)
    assert root.parent == ROOT / "testing/packaged-candidates" and root.name == receipt["version"]
    for name, expected in receipt["archive_sha256"].items():
        assert file_digest(root / name) == expected, name
    with ZipFile(root / "ATM10-Expanded-Server.zip") as server, ZipFile(root / "ATM10-Expanded-Client.zip") as client:
        metadata = server.read("release-lock.json")
        assert digest(metadata) == receipt["shared_lock_sha256"]
        assert metadata == client.read(PREFIX + "release-lock.json")
        lock = json.loads(metadata)
        selected, = [row for row in lock["additions"] if row["mod_id"] == "atmxleviathantrial"]
        assert selected["server"] and not selected["client"] and selected["filename"] == TRIAL
        assert digest(server.read("overlay/mods/" + TRIAL)) == selected["sha256"] == TRIAL_SHA
        assert PREFIX + "overlay/mods/" + TRIAL not in client.namelist()
        assert not set(additions) & (lock["overlay_sha256"].keys() | lock["server_overlay_sha256"].keys())
        for name in server.namelist():
            if name.startswith("overlay/config/ftbquests/quests/chapters/") and name.endswith(".snbt"):
                text = server.read(name)
                if b'group: "7151F58F79E0DD2D"' in text:
                    assert re.search(rb"\border_index:\s*(\d+)", text) is None or int(
                        re.search(rb"\border_index:\s*(\d+)", text)[1]
                    ) < 44
    return {"archive_sha256": receipt["archive_sha256"], "shared_lock_sha256": receipt["shared_lock_sha256"]}


def main():
    files = {name: (HERE / name).read_bytes() for name in (CHAPTER, ENGLISH)}
    assert file_digest(CLIENT) == EXPECTED_CLIENT and file_digest(SERVER) == EXPECTED_SERVER
    profiles = {}
    for suffix in ("", "-stellar-1", "-mobility-1", "-skyfall-1"):
        path = ROOT / f"reference/audits/{BASE}{suffix}.json"
        receipt = json.loads(path.read_bytes())
        profiles[receipt["version"]] = exact_profile(receipt, files)
        if not suffix:
            standard = receipt
    BUILD.mkdir(exist_ok=True)
    assert BUILD.resolve(strict=True) == BUILD
    with TemporaryDirectory(prefix="trial-quests-", dir=BUILD) as folder:
        work = Path(folder)
        assert work.resolve(strict=True).parent == BUILD
        _, installed, locked_library = installed_quest_resources(standard, work)
        assert set(files).isdisjoint(installed)
        for name, resources in (("before", installed), ("after", installed | files)):
            snapshot = work / (name + ".zip")
            with ZipFile(snapshot, "x") as zip_file:
                for relative, raw in sorted(resources.items()):
                    zip_file.writestr(relative, raw)
            source = run_parser(work / name, archive=snapshot)
            assert source["ftb_library_sha256"] == locked_library and summarize(work / name, source)["status"] == "PASSED"
        original, updated = read_records(work / "before"), read_records(work / "after")
        changes = quest_comparison(original, updated)
        assert changes["new_unique_quests"] == 4 and not changes["removed_original_quest_ids"]
        chapter, = [row for row in updated if row[0] == "chapter" and row[2] == Path(CHAPTER).name]
        quests = [row for row in updated if row[0] == "quest" and row[2] == chapter[1]]
        quest_ids = {row[1] for row in quests}
        tasks = [row for row in updated if row[0] == "task" and row[2] in quest_ids]
        assert len(tasks) == 4 and all(row[3] == "checkmark" for row in tasks)
        assert all(row[7] == "0" for row in quests)
        assert len(re.findall(rb"\boptional: true\b", files[CHAPTER])) == 4
        assert [row[3] for row in quests] == ["", *[row[1] for row in quests[:-1]]]
        links = [row[3] for row in updated if row[0] == "link" and row[2] == chapter[1]]
        assert set(links) == TARGETS and len(links) == 4
        assert TARGETS <= {row[1] for row in original if row[0] == "quest"}

        path = work / "language.snbt"
        path.write_bytes(files[ENGLISH])
        cp, expected = ftb_classpath(RUNTIME)
        assert expected == locked_library
        args = work / "language.args"
        identifiers = " ".join(quest[1] for quest in quests)
        args.write_text(f'-Xmx128m -cp "{cp}" "{(HERE / "ReadTrialLanguage.java").as_posix()}"'
                        f' "{path.as_posix()}" {identifiers}\n', encoding="utf8")
        language = subprocess.check_output([str(JAVA), "@" + str(args)], cwd=work, text=True, encoding="utf8")
        assert "PASS native FTB English trial guidance" in language, language

    proof = {
        "requirements": ["QUEST-02", "QUEST-03", "BOSS-01"], "side": "both",
        "minecraft_launched": False, "profiles": profiles, "ftb_library_sha256": locked_library,
        "provider_sha256": {TRIAL: TRIAL_SHA},
        "new_optional_quests": 4, "original_links": sorted(TARGETS), "quest_rewards": 0,
        "fixture": "PASS native FTB graph, exact original link targets, English descriptions and four manual observations",
        "overlay_sha256": {name: digest(raw) for name, raw in files.items()},
        "source_sha256": {path.relative_to(HERE).as_posix(): digest(path.read_bytes())
                          for path in sorted(HERE.rglob("*")) if path.is_file()},
    }
    raw = (json.dumps(proof, indent=2, sort_keys=True) + "\n").encode()
    output = BUILD / "verification.json"
    if output.exists():
        assert output.read_bytes() == raw
    else:
        output.write_bytes(raw)
    print(proof["fixture"])
    print(digest(raw))


if __name__ == "__main__":
    main()
