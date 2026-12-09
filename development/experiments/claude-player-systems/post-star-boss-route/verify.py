"""Offline checks for the post-Star boss route component.

Run from the repository root:
    py -3.13 -B development/experiments/claude-player-systems/post-star-boss-route/verify.py

Nothing here launches Minecraft. The script reads the Integrated.200 packaged
archives, the unmodified ATM10 8.6 server quest book and the pinned Cataclysm
JAR, then checks that every ID, link, advancement and item this component
references exists, and that each successor file changes only what the README
says it changes. It writes evidence.json next to this script.
"""

import argparse
import hashlib
import io
import json
import re
import sys
import zipfile
from pathlib import Path

COMPONENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = COMPONENT_DIR.parents[3]

CATACLYSM_JAR = "server/runtime/mods/L_Ender's Cataclysm 1.21.1-3.33.jar"
CATACLYSM_SHA256 = "371956d0c2e3b56729ee93b955e936875d210e372fe734cdb74326d89ef79875"
CANDIDATE_DIR = "testing/packaged-candidates/0.1.0-dev.integrated.200"
BASE_QUESTS = "downloads/ServerFiles-8.6/config/ftbquests/quests"

QUESTS = "config/ftbquests/quests"
MANUAL = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us"
SERVER_PREFIX = "overlay/"
CLIENT_PREFIX = "overrides/atm10-expanded/overlay/"

# Files this component ships, relative to its own directory (and to the pack root).
SUCCESSOR_FILES = [
    f"{QUESTS}/chapters/atmx_leviathan_abyssal_trial.snbt",
    f"{QUESTS}/lang/en_us/chapters/atmx_leviathan_abyssal_trial.snbt",
    f"{QUESTS}/chapters/atmx_after_atm_star.snbt",
    f"{QUESTS}/lang/en_us/chapters/atmx_after_atm_star.snbt",
    f"{MANUAL}/entries/boss_route_overview.json",
    f"{MANUAL}/categories/boss_routes.json",
]
NEW_FILES = [f"{MANUAL}/entries/boss_route_post_star.json"]

# IDs created by this component. Everything else must already exist.
NEW_IDS = {"DF262C7D0E342DF9", "32EB8239EEC52306", "AD1EB884B976F47D"}
# Task IDs the successor deliberately retires (they were manual checkmarks).
RETIRED_IDS = {"1734492378D17CE0", "6882B50D86B17818"}

HEX_ID = re.compile(r"\b[0-9A-F]{16}\b")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Checks:
    def __init__(self):
        self.results = []

    def expect(self, name, ok, detail=""):
        self.results.append({"check": name, "ok": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + name + (f" ({detail})" if detail else ""))

    @property
    def failed(self):
        return [r for r in self.results if not r["ok"]]


def read_zip_text(archive: zipfile.ZipFile, name: str) -> str:
    return archive.read(name).decode("utf-8")


def ids_in(text: str) -> set:
    return set(HEX_ID.findall(text))


def verify_packaged(candidate):
    checks = Checks()
    with zipfile.ZipFile(candidate / "ATM10-Expanded-Server.zip") as server, zipfile.ZipFile(
        candidate / "ATM10-Expanded-Client.zip"
    ) as client:
        lock_raw = server.read("release-lock.json")
        locks_match = lock_raw == client.read("overrides/atm10-expanded/release-lock.json")
        checks.expect("client and server share the release lock", locks_match)
        lock = json.loads(lock_raw)["overlay_sha256"]
        for rel in SUCCESSOR_FILES + NEW_FILES:
            expected = (COMPONENT_DIR / rel).read_bytes()
            matches = (
                expected == server.read(SERVER_PREFIX + rel) == client.read(CLIENT_PREFIX + rel)
                and hashlib.sha256(expected).hexdigest() == lock.get(rel)
            )
            checks.expect(f"selected on both sides: {rel}", matches)
    print(f"{len(checks.results) - len(checks.failed)}/{len(checks.results)} packaged checks passed")
    return 1 if checks.failed else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--candidate-dir", default=CANDIDATE_DIR, help="Baseline pair before applying this component")
    parser.add_argument("--packaged-dir", help="Verify the exact overlay bytes after this component is packaged")
    parser.add_argument("--base-quests", default=BASE_QUESTS)
    parser.add_argument("--cataclysm-jar", default=CATACLYSM_JAR)
    args = parser.parse_args()

    if args.packaged_dir:
        return verify_packaged(REPO_ROOT / args.packaged_dir)

    checks = Checks()
    candidate = REPO_ROOT / args.candidate_dir
    server_zip = zipfile.ZipFile(candidate / "ATM10-Expanded-Server.zip")
    client_zip = zipfile.ZipFile(candidate / "ATM10-Expanded-Client.zip")
    server_names = set(server_zip.namelist())
    client_names = set(client_zip.namelist())

    # 1. Successors replace files that exist in both archives today; new files do not.
    for rel in SUCCESSOR_FILES:
        side_ok = (SERVER_PREFIX + rel) in server_names and (CLIENT_PREFIX + rel) in client_names
        checks.expect(f"successor target present in both archives: {rel}", side_ok)
    for rel in NEW_FILES:
        clash = (SERVER_PREFIX + rel) in server_names or (CLIENT_PREFIX + rel) in client_names
        checks.expect(f"new file does not overwrite anything: {rel}", not clash)

    # 2. Collect every quest-book ID that exists without this component.
    existing_ids = set()
    replaced = {SERVER_PREFIX + rel for rel in SUCCESSOR_FILES}
    for name in server_names:
        if name.endswith(".snbt") and name not in replaced:
            existing_ids |= ids_in(read_zip_text(server_zip, name))
    base_root = REPO_ROOT / args.base_quests
    for path in base_root.rglob("*.snbt"):
        existing_ids |= ids_in(path.read_text(encoding="utf-8", errors="replace"))
    packaged_originals = {rel: read_zip_text(server_zip, SERVER_PREFIX + rel) for rel in SUCCESSOR_FILES if rel.endswith(".snbt")}
    original_ids = set().union(*(ids_in(t) for t in packaged_originals.values()))

    ours = {rel: (COMPONENT_DIR / rel).read_text(encoding="utf-8") for rel in SUCCESSOR_FILES + NEW_FILES}
    our_ids = set().union(*(ids_in(ours[rel]) for rel in SUCCESSOR_FILES if rel.endswith(".snbt")))

    collisions = NEW_IDS & (existing_ids | original_ids)
    checks.expect("new FTB IDs are unique across base book and Integrated.200", not collisions, ", ".join(sorted(collisions)))
    unexpected = our_ids - existing_ids - original_ids - NEW_IDS
    checks.expect("every other FTB ID already exists", not unexpected, ", ".join(sorted(unexpected)))
    removed = original_ids - our_ids
    checks.expect("only the two checkmark task IDs are retired", removed == RETIRED_IDS, ", ".join(sorted(removed)))

    # 3. Dependencies and quest links point at real quests.
    trial = ours[f"{QUESTS}/chapters/atmx_leviathan_abyssal_trial.snbt"]
    after = ours[f"{QUESTS}/chapters/atmx_after_atm_star.snbt"]
    referenced = set(re.findall(r'linked_quest: "([0-9A-F]{16})"', trial + after))
    for deps in re.findall(r"dependencies: \[([^\]]*)\]", trial):
        referenced |= ids_in(deps)
    missing_refs = referenced - existing_ids - original_ids
    checks.expect("all dependencies and quest links resolve", not missing_refs, ", ".join(sorted(missing_refs)))

    # 4. Each lang task/quest key used by the chapter has a translation.
    trial_lang = ours[f"{QUESTS}/lang/en_us/chapters/atmx_leviathan_abyssal_trial.snbt"]
    for task_id in re.findall(r'tasks: \[\{ id: "([0-9A-F]{16})"', trial):
        checks.expect(f"task {task_id} has an English title", f'"task.{task_id}.title"' in trial_lang)
    for quest_id in re.findall(r'^\t\t\tid: "([0-9A-F]{16})"', trial, re.M):
        checks.expect(f"quest {quest_id} has title and description", f'"quest.{quest_id}.title"' in trial_lang and f'"quest.{quest_id}.quest_desc"' in trial_lang)

    # 5. Native data exists in the exact pinned Cataclysm build.
    jar_path = REPO_ROOT / args.cataclysm_jar
    jar_hash = sha256(jar_path)
    checks.expect("Cataclysm JAR matches pinned 3.33 hash", jar_hash == CATACLYSM_SHA256, jar_hash)
    with zipfile.ZipFile(jar_path) as jar:
        kill = json.loads(jar.read("data/cataclysm/advancement/kill_leviathan.json"))
        checks.expect("cataclysm:kill_leviathan has criterion 'ignis' for the_leviathan",
                      kill["criteria"].get("ignis", {}).get("conditions", {}).get("entity", {}).get("type") == "cataclysm:the_leviathan")
        recipes = [json.loads(jar.read(n)) for n in jar.namelist() if n.startswith("data/cataclysm/recipe/abyssal_sacrifice")]
        checks.expect("both native Abyssal Sacrifice recipes exist", len(recipes) == 2 and all(r["result"]["id"] == "cataclysm:abyssal_sacrifice" for r in recipes))
        recipe_items = {i["item"] for r in recipes for i in r["ingredients"]}
        expected_items = {"minecraft:nautilus_shell", "cataclysm:athame", "cataclysm:crystallized_coral", "cataclysm:coral_chunk",
                          "minecraft:heart_of_the_sea", "minecraft:diamond_block", "minecraft:emerald_block",
                          "minecraft:iron_block", "minecraft:amethyst_block", "minecraft:gold_block"}
        checks.expect("guide lists exactly the native recipe ingredients", recipe_items == expected_items)

    # 6. Server companions that own the commands and the victory advancement ship in Integrated.200.
    def jar_bytes(fragment):
        """Return the packaged JAR names containing fragment and all of their entry bytes joined."""
        names = [n for n in server_names if n.startswith(SERVER_PREFIX + "mods/") and fragment in n]
        blob = b""
        for name in names:
            with zipfile.ZipFile(io.BytesIO(server_zip.read(name))) as inner:
                blob += b"".join(inner.read(entry) for entry in inner.namelist())
        return names, blob

    trial_jars, trial_blob = jar_bytes("atmx-leviathan-abyssal-trial-")
    checks.expect("Abyssal Trial companion ships", len(trial_jars) == 1, ", ".join(trial_jars))
    checks.expect("trial companion defines abyssal_victory with criterion 'witnessed'",
                  b'"witnessed"' in trial_blob and b"Abyssal Trial Victory" in trial_blob)
    checks.expect("trial companion registers atmxleviathanchallenge arm/status",
                  all(s in trial_blob for s in (b"atmxleviathanchallenge", b"arm", b"status")))
    mastery_jars, mastery_blob = jar_bytes("atmx-leviathan-sunken-city-mastery-")
    checks.expect("Sunken City mastery companion ships and registers atmxleviathan",
                  len(mastery_jars) == 1 and b"atmxleviathan" in mastery_blob)
    ignis_jars, ignis_blob = jar_bytes("atmx-paid-ignis-rematch-")
    checks.expect("paid Ignis rematch ships and registers enroll/status",
                  len(ignis_jars) == 1 and all(s in ignis_blob for s in (b"atmxignisrematch", b"enroll", b"status")))

    # 7. Field Manual: valid JSON, real category, every link resolves, pages no longer than existing ones.
    entry_ids = {Path(n).stem for n in client_names if f"{MANUAL}/entries/" in n and n.endswith(".json")}
    entry_ids |= {Path(rel).stem for rel in NEW_FILES}
    category_ok = (CLIENT_PREFIX + f"{MANUAL}/categories/boss_routes.json") in client_names
    checks.expect("category atm10expanded:boss_routes exists", category_ok)
    longest_existing = max(len(p.get("text", "")) for n in client_names if f"{MANUAL}/entries/" in n and n.endswith(".json")
                           for p in json.loads(read_zip_text(client_zip, n)).get("pages", []))
    category = json.loads(ours[f"{MANUAL}/categories/boss_routes.json"])
    original_category = json.loads(read_zip_text(client_zip, CLIENT_PREFIX + f"{MANUAL}/categories/boss_routes.json"))
    changed = {k for k in original_category if original_category[k] != category.get(k)} | (category.keys() - original_category.keys())
    checks.expect("category successor changes only its description", changed == {"description"}, ", ".join(sorted(changed)))
    for rel in [r for r in SUCCESSOR_FILES + NEW_FILES if r.endswith(".json") and "/entries/" in r]:
        entry = json.loads(ours[rel])
        checks.expect(f"{Path(rel).name} is in boss_routes", entry["category"] == "atm10expanded:boss_routes")
        links = set(re.findall(r"\$\(l:atm10expanded:([a-z0-9_]+)\)", ours[rel]))
        checks.expect(f"{Path(rel).name} links resolve", links <= entry_ids, ", ".join(sorted(links - entry_ids)))
        macros = set(re.findall(r"\$\(([a-z]+)[:)]", ours[rel]))
        checks.expect(f"{Path(rel).name} uses only macros already in the book", macros <= {"l", "br", "thing", "bold"}, ", ".join(sorted(macros)))
        longest = max(len(p["text"]) for p in entry["pages"])
        checks.expect(f"{Path(rel).name} pages fit the existing maximum", longest <= longest_existing, f"{longest} <= {longest_existing}")

    evidence = {
        "component": "claude-player-systems/post-star-boss-route",
        "candidate": args.candidate_dir,
        "candidate_sha256": {n: sha256(candidate / n) for n in ("ATM10-Expanded-Server.zip", "ATM10-Expanded-Client.zip")},
        "cataclysm_jar_sha256": jar_hash,
        "file_sha256": {rel: sha256(COMPONENT_DIR / rel) for rel in SUCCESSOR_FILES + NEW_FILES},
        "evidence_kind": "offline static checks; no Minecraft launch",
        "results": checks.results,
        "passed": not checks.failed,
    }
    (COMPONENT_DIR / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print(f"\n{len(checks.results) - len(checks.failed)}/{len(checks.results)} checks passed")
    return 1 if checks.failed else 0


if __name__ == "__main__":
    sys.exit(main())
