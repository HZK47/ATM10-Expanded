"""Bind the durable trial and matching player guidance to exact Integrated.208 packages."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "development/tools"), str(HERE.parent / "claude-wave-quests")]
from build_candidate import encode_json, load_plan, overlay_files
from build_release import locked_jars
import snbt

REVISION = "integrated-development-candidate-208"
MODES = ("", "-stellar-1", "-mobility-1", "-skyfall-1")
AUDITS = ROOT / "reference/audits"
DURABLE = ROOT / "testing/leviathan-trial-durable-mastery-build"
DURABLE_SOURCE = "development/experiments/leviathan-trial-durable-mastery"
OUT = ROOT / "testing/post-star-leviathan-mastery-integration-build"
TRIAL = "leviathan-abyssal-trial"
CHAPTER = "config/ftbquests/quests/chapters/atmx_leviathan_abyssal_trial.snbt"
LOCALE = "config/ftbquests/quests/lang/en_us/chapters/atmx_leviathan_abyssal_trial.snbt"
GUIDE = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/boss_route_post_star.json"
ASSETS = (CHAPTER, LOCALE, GUIDE)
STEPS = ("abyssal_return", "abyssal_mastery", "deep_victory")


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(raw):
    return sha256(raw).hexdigest()


def freeze(path, raw):
    if path.is_file():
        require(path.read_bytes() == raw, f"Frozen output changed: {path}")
        return
    with path.open("xb") as file:
        file.write(raw)


def check_native_trial():
    receipt = (DURABLE / "verification.json").read_bytes()
    require(digest(receipt) == "29cca711fc828dc1b99c306f452e2b8148b134e3891e7d0184558a2444b74ccc",
            "Durable trial receipt differs")
    native = json.loads(receipt)
    require(native["version"] == "0.1.3" and native["side"] == "server" and not native["minecraft_launched"]
            and all(line.startswith("PASS ") for line in native["verification"]), "Untested native component inputs")
    path = DURABLE / native["artifact"]
    require(digest(path.read_bytes()) == native["artifact_sha256"], "The native trial bytes changed")
    with ZipFile(path) as artifact:
        require(artifact.testzip() is None, "Invalid durable trial archive")
        for step in STEPS:
            advancement = json.loads(artifact.read(f"data/atmxleviathantrial/advancement/{step}.json"))
            require(list(advancement["criteria"]) == ["witnessed"], "Quest criterion missing: " + step)
    return native, path, digest(receipt)


def verify_added_quests(old):
    previous = snbt.loads(old.decode())
    now = snbt.loads((HERE / CHAPTER).read_text(encoding="utf-8"))
    strings = snbt.loads((HERE / LOCALE).read_text(encoding="utf-8"))
    unmodified = {key: value for key, value in previous.items() if key != "quests"}
    require({key: value for key, value in now.items() if key != "quests"} == unmodified,
            "Original chapter ownership or links changed")
    old_quests, quests = previous["quests"], now["quests"]
    require(quests[:len(old_quests)] == old_quests and len(quests) == len(old_quests) + len(STEPS),
            "Original quest and reward definitions changed")
    previous_id = old_quests[-1]["id"]
    ids = set()
    for step, quest in zip(STEPS, quests[len(old_quests):], strict=True):
        task, = quest["tasks"]
        require(quest["optional"] and quest["dependencies"] == [previous_id] and "rewards" not in quest
                and task["advancement"] == "atmxleviathantrial:" + step and task["criterion"] == "witnessed"
                and f"quest.{quest['id']}.title" in strings and f"task.{task['id']}.title" in strings,
                "Mismatched mastery task: " + step)
        ids.update((quest["id"], task["id"]))
        previous_id = quest["id"]
    require(len(ids) == 2 * len(STEPS), "Repeated added quest or task ID")
    return ids


def verify_package(mode, native):
    candidate = json.loads((AUDITS / (REVISION + mode + ".json")).read_bytes())
    folder = ROOT / candidate["archive_directory"]
    require(folder.resolve(strict=True) == folder and folder.parent == ROOT / "testing/packaged-candidates",
            "Use an exact regular packaged candidate")
    pair = {name: folder / name for name in ("ATM10-Expanded-Server.zip", "ATM10-Expanded-Client.zip")}
    require({name: digest(path.read_bytes()) for name, path in pair.items()} == candidate["archive_sha256"],
            "The exact packaged pair differs")
    original = {}
    with ZipFile(pair["ATM10-Expanded-Server.zip"]) as server, ZipFile(pair["ATM10-Expanded-Client.zip"]) as client:
        lock = server.read("release-lock.json")
        require(digest(lock) == candidate["shared_lock_sha256"] and
                client.read("overrides/atm10-expanded/release-lock.json") == lock, "Mismatched package locks")
        manifest = json.loads(lock)
        require(native["providers_sha256"].items() <= locked_jars(manifest).items(), "Exact combat providers differ")
        for name in ASSETS:
            original[name] = server.read("overlay/" + name)
            require(client.read("overrides/atm10-expanded/overlay/" + name) == original[name],
                    "Original trial guidance disagrees by side: " + name)
        ids = verify_added_quests(original[CHAPTER])
        for asset in server.namelist():
            if "/ftbquests/quests/" in asset and asset.endswith(".snbt"):
                prior = server.read(asset)
                require(all(quest.encode() not in prior for quest in ids), "Existing quest ID collides: " + asset)
    hashes = {name: candidate[name] for name in ("archive_sha256", "shared_lock_sha256")}
    return candidate["version"], hashes, original, ids


def replacements(mode, native, jar, assets):
    plan = load_plan(REVISION + mode)
    selected = {TRIAL: deepcopy(plan["components"][TRIAL])}
    replaced = set()
    for key, old in plan["components"].items():
        for row in old.get("overlays", ()):
            if row["destination"] not in ASSETS:
                continue
            name = row["destination"]
            require(name not in replaced and row.get("side", "both") == "both", "Unclear trial guidance owner: " + name)
            require(dict(overlay_files(row)).get(name) == assets[name], "Trial guidance bytes differ: " + name)
            definition = selected.setdefault(key, deepcopy(old))
            updated, = (entry for entry in definition["overlays"] if entry["destination"] == name)
            updated["source"] = (HERE / name).relative_to(ROOT).as_posix()
            updated.pop("sha256", None)
            replaced.add(name)
    require(replaced == set(ASSETS), "A required trial asset has no selected owner")
    slot, = selected[TRIAL]["compiled"]
    source = plan["components"][TRIAL]
    original = native["packaged_predecessor"]
    require(slot["mod_id"] == native["mod_id"] and slot["sha256"] == original["sha256"] and
            digest(encode_json(source)) == original["component_sha256"], "Predecessor component changed")
    slot.update(version=native["version"], path=jar.relative_to(ROOT).as_posix(),
                sha256=native["artifact_sha256"], source=DURABLE_SOURCE)
    return {key: {"previous_sha256": digest(encode_json(plan["components"][key])), "definition": change}
            for key, change in sorted(selected.items())}


def main():
    native, jar, native_proof = check_native_trial()
    profiles, proposals = {}, {}
    ids = set()
    for mode in MODES:
        version, previous, assets, ids = verify_package(mode, native)
        profiles[version] = previous
        proposals[REVISION + mode] = replacements(mode, native, jar, assets)
    OUT.mkdir(exist_ok=True)
    raw = encode_json({"status": "UNSELECTED", "profiles": proposals})
    freeze(OUT / "component-replacements.json", raw)
    source_paths = (*ASSETS, "README.md", "build.py")
    record = {
        "status": "STATIC_HANDOFF_PASSED", "profiles": profiles, "native_receipt_sha256": native_proof,
        "artifact_sha256": native["artifact_sha256"], "proposal_sha256": digest(raw),
        "new_quest_and_task_ids": sorted(ids), "source_sha256": {name: digest((HERE / name).read_bytes()) for name in source_paths},
        "minecraft_launched": False,
    }
    freeze(OUT / "verification.json", encode_json(record))
    print("PASS durable Abyssal Trial and three matching advancement quests bound to all four exact Integrated.208 pairs.")


if __name__ == "__main__":
    main()
