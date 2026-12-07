"""Compare candidate fabrication rewards with explicit loot entries in the verified pack."""
import json
from collections import Counter, defaultdict
from pathlib import Path
from zipfile import ZipFile

from build_release import ROOT, sha256
from test_hnn_wildlife import RUNTIME, direct_item_ids

SCREENING = ROOT / "reference/audits/hnn-coverage-screening.json"
RESULT = ROOT / "reference/audits/hnn-reward-sources.json"
ADDRESSED = frozenset({
    "deeperdarker:angler_fish", "cataclysm:lionfish", "eternal_starlight:rookfish", "eternal_starlight:shadow_snail",
})
ENCOUNTERS = frozenset({
    "ars_nouveau:wilden_boss", "draconicevolution:draconic_guardian", "cataclysm:ancient_remnant",
    "cataclysm:ignis", "cataclysm:maledictus", "cataclysm:netherite_monstrosity", "cataclysm:scylla",
    "cataclysm:the_harbinger", "eternal_starlight:the_gatekeeper", "minecraft:illusioner",
    "minecraft:ravager", "iceandfire:cyclops", "iceandfire:dread_lich", "iceandfire:fire_dragon",
    "iceandfire:hydra", "iceandfire:ice_dragon", "iceandfire:lightning_dragon", "iceandfire:sea_serpent",
    "irons_spellbooks:citadel_keeper", "irons_spellbooks:dead_king", "irons_spellbooks:necromancer",
    "occultism:afrit_wild", "twilightforest:knight_phantom",
})


def resource(entity):
    namespace, path = entity.split(":", 1)
    return f"data/{namespace}/loot_table/entities/{path}.json"


def register(tables, name, source, data):
    loot = json.loads(data)
    entry = {"source": source, "explicit_items": sorted(set(direct_item_ids(loot)))}
    tables[name].append(entry)


def screen():
    catalog = json.loads(SCREENING.read_text(encoding="utf-8"))["candidate"]["records"]
    candidates = {model: row for model, row in catalog.items() if row["status"] == "REWARD_AND_PROGRESSION_REVIEW_REQUIRED"}
    resources = {resource(entity) for row in candidates.values() for entity in (row["primary"], *row["variants"])}
    tables = defaultdict(list)
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    artifact_names = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    artifact_names.update({row["filename"]: row["sha256"] for row in lock["additions"] if row["server"]})
    providers = {}
    for filename, checksum in sorted(artifact_names.items()):
        jar = RUNTIME / "mods" / filename
        with ZipFile(jar) as archive:
            relevant = resources.intersection(archive.namelist())
            if relevant:
                if sha256(jar) != checksum:
                    raise ValueError(f"Provider differs from lock: {filename}")
                providers[filename] = checksum
                for name in sorted(relevant):
                    register(tables, name, f"mods/{filename}", archive.read(name))
    vanilla = RUNTIME / "libraries/net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar"
    with ZipFile(vanilla) as archive:
        for name in sorted(resources.intersection(archive.namelist())):
            register(tables, name, vanilla.relative_to(RUNTIME).as_posix(), archive.read(name))
    roots = [RUNTIME / "kubejs", *sorted((RUNTIME / "config/openloader/packs").glob("*"))]
    for root in roots:
        for name in sorted(resources):
            path = root / name
            if path.is_file():
                register(tables, name, path.relative_to(RUNTIME).as_posix(), path.read_bytes())

    records = {}
    for model, row in sorted(candidates.items()):
        sources = {entity: tables.get(resource(entity), []) for entity in (row["primary"], *row["variants"])}
        by_item = {item for entries in sources.values() for entry in entries for item in entry["explicit_items"]}
        primary = row["primary"]
        boundary = "ORDINARY_WILDLIFE_TRIAL" if primary in ADDRESSED else "ENCOUNTER_REVIEW" if primary in ENCOUNTERS else "REWARD_REVIEW"
        records[model] = {
            "primary": primary, "review": boundary, "loot_tables": sources,
            "candidate_items_present_in_explicit_loot": sorted(by_item.intersection(row["fabricator_drop_ids"])),
            "candidate_items_requiring_other_evidence": sorted(item for item in row["fabricator_drop_ids"] if item and item not in by_item),
        }
    return {
        "status": "PARTIAL",
        "scope": "Explicit item entries in direct entity loot tables. Runtime precedence, conditional and scripted loot, and unlocks require separate evidence.",
        "release": lock["version"], "screening_sha256": sha256(SCREENING), "providers_sha256": providers,
        "native_vanilla_loot_sha256": sha256(vanilla), "counts": Counter(row["review"] for row in records.values()),
        "with_direct_loot_table": sum(any(row["loot_tables"].values()) for row in records.values()),
        "with_explicit_candidate_item": sum(bool(row["candidate_items_present_in_explicit_loot"]) for row in records.values()),
        "models": records,
    }


if __name__ == "__main__":
    result = screen()
    if len(result["models"]) != 93 or result["counts"]["ORDINARY_WILDLIFE_TRIAL"] != 4:
        raise ValueError("The candidate screening does not match the expected baseline")
    with RESULT.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(f"Checked {len(result['models'])} candidates. {result['with_direct_loot_table']} have direct loot files. "
          f"{result['with_explicit_candidate_item']} match at least one explicit candidate item.")