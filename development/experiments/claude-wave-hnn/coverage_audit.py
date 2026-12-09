"""Static BIO-01 coverage and exclusion report for the Integrated.205 server payload.

Joins the observed runtime entity registry (benchmarks/expanded-hnn-fish-2/entity-coverage.json)
with every HNN data model, entity loot table, biome spawner, NeoForge add_spawns modifier and
`c:bosses` tag present in the exact upstream server files, the lock's verified additions and
replacements, and the Integrated.205 server overlay. Every living registry entity without a model
receives one explicit classification. Read-only apart from the report it writes.

Usage: py -3.13 -B development/experiments/claude-wave-hnn/coverage_audit.py
"""
import hashlib
import io
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
LANE = Path(__file__).resolve().parent
REGISTRY = ROOT / "benchmarks/expanded-hnn-fish-2/entity-coverage.json"
SERVER_FILES = ROOT / "downloads/ServerFiles-8.6"
CANDIDATES = ROOT / "downloads/candidates"
VANILLA = ROOT / "testing/release-server-0.1.0-preview.9/libraries/net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-extra.jar"
VANILLA_SHA256 = "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd"
PACKAGE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.205/ATM10-Expanded-Server.zip"
OUTPUT = ROOT / "testing/claude-wave-hnn/coverage-integrated205.json"
SELECTED = LANE / "starlight-hunters/cohort.json"
MODEL = re.compile(r"(?:^|/)data/([a-z0-9_.-]+)/data_models/([a-z0-9_./-]+)\.json$")
LOOT = re.compile(r"(?:^|/)data/([a-z0-9_.-]+)/loot_tables?/entities/([a-z0-9_./-]+)\.json$")
BIOME = re.compile(r"(?:^|/)data/[a-z0-9_.-]+/worldgen/biome/.+\.json$")
SPAWN_MODIFIER = re.compile(r"(?:^|/)data/[a-z0-9_.-]+/neoforge/biome_modifier/.+\.json$")
BOSS_TAG = re.compile(r"(?:^|/)data/(?:c|forge)/tags/entit(?:y_type|y_types|ies)/bosses\.json$")
LIVING = {"monster", "creature", "water_ambient", "water_creature", "ambient", "axolotls",
          "underground_water_creature"}
# Entities a player or the server controls, never a creature to model or reproduce.
AUTHORITY = {"minecraft:player", "minecraft:villager", "minecraft:wandering_trader"}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(archive, name):
    try:
        return json.loads(archive.read(name).decode("utf-8-sig"))
    except ValueError:
        return None


def model_entities(data):
    if not isinstance(data, dict):
        return []
    entities = [data.get("entity")] + list(data.get("variants") or [])
    return [entity for entity in entities if isinstance(entity, str)]


def spawn_entries(data):
    if not isinstance(data, dict):
        return []
    entries = data.get("spawners")
    if isinstance(entries, dict) and "type" in entries:
        return [entries]
    if isinstance(entries, list):
        return entries
    if isinstance(entries, dict):
        return [entry for values in entries.values() if isinstance(values, list) for entry in values]
    return []


def loot_summary(data):
    """Return (unconditional item IDs, conditional item IDs) for an entity loot table."""
    plain, conditional = set(), set()
    for pool in (data or {}).get("pools", []):
        pool_conditional = bool(pool.get("conditions"))
        for entry in pool.get("entries", []):
            if entry.get("type") != "minecraft:item" or "name" not in entry:
                continue
            (conditional if pool_conditional or entry.get("conditions") else plain).add(entry["name"])
    return sorted(plain), sorted(conditional - plain)


class Index:
    def __init__(self):
        self.models, self.loot, self.spawns, self.bosses = {}, {}, {}, set()

    def scan(self, archive, label):
        for name in archive.namelist():
            if name.endswith(".jar"):
                with archive.open(name) as nested:
                    self.scan(zipfile.ZipFile(io.BytesIO(nested.read())), f"{label}!{name}")
                continue
            if not name.endswith(".json"):
                continue
            if match := MODEL.search(name):
                self.models[f"{match[1]}:{match[2]}"] = {"source": f"{label}!{name}",
                                                         "entities": model_entities(read_json(archive, name))}
            elif match := LOOT.search(name):
                self.loot[f"{match[1]}:{match[2]}"] = loot_summary(read_json(archive, name))
            elif BIOME.search(name) or SPAWN_MODIFIER.search(name):
                for entry in spawn_entries(read_json(archive, name)):
                    if isinstance(entry, dict) and entry.get("weight", 1) > 0 and isinstance(entry.get("type"), str):
                        self.spawns.setdefault(entry["type"], set()).add(f"{label}!{name}")
            elif BOSS_TAG.search(name):
                values = (read_json(archive, name) or {}).get("values", [])
                self.bosses.update(v if isinstance(v, str) else v.get("id", "") for v in values)


def collect():
    """Index the exact Integrated.205 server closure. Returns (index, unavailable third-party JARs)."""
    package = zipfile.ZipFile(PACKAGE)
    lock = json.loads(package.read("release-lock.json"))
    replaced = {entry["baseline_filename"] for entry in lock["replacements"] if entry.get("baseline_filename")}
    installed, missing = [], []
    for entry in lock["replacements"] + lock["additions"]:
        if not entry.get("server", True):
            continue
        candidate = CANDIDATES / entry["filename"]
        if candidate.is_file() and sha256(candidate) == entry["sha256"]:
            installed.append(candidate)
        elif not entry["filename"].startswith(("atmx-", "atm10-")):
            missing.append(entry["filename"])  # project JARs are bundled in the overlay instead
    index = Index()
    if sha256(VANILLA) != VANILLA_SHA256:
        raise ValueError("Unexpected vanilla 1.21.1 server data JAR")
    index.scan(zipfile.ZipFile(VANILLA), VANILLA.name)
    for jar in sorted((SERVER_FILES / "mods").glob("*.jar")):
        if jar.name not in replaced:
            index.scan(zipfile.ZipFile(jar), jar.name)
    for jar in installed:
        index.scan(zipfile.ZipFile(jar), jar.name)
    for path in sorted((SERVER_FILES / "kubejs").rglob("*.json")):
        relative = path.relative_to(SERVER_FILES).as_posix()
        if match := MODEL.search(relative):
            index.models[f"{match[1]}:{match[2]}"] = {
                "source": path.relative_to(ROOT).as_posix(),
                "entities": model_entities(json.loads(path.read_text(encoding="utf-8-sig")))}
    # The packaged overlay replaces upstream files of the same path, so it is scanned last.
    index.scan(package, "integrated205-server")
    return index, missing


def classify(entity, index, selected):
    plain, conditional = index.loot.get(entity, ([], []))
    if entity in selected:
        return "SELECTED_CLAUDE_WAVE_HNN"
    if entity in AUTHORITY:
        return "EXCLUDED_PLAYER_OR_TRADE_AUTHORITY"
    if entity in index.bosses:
        return "ENCOUNTER_REVIEW_BOSS_TAG"
    if entity not in index.loot:
        return "EXCLUDED_NO_LOOT_TABLE"
    if not plain and not conditional:
        return "EXCLUDED_EMPTY_LOOT"
    if entity not in index.spawns:
        return "REVIEW_NO_DATA_DECLARED_NATURAL_SPAWN"
    if not plain:
        return "REVIEW_CONDITIONAL_LOOT_ONLY"
    return "CANDIDATE_NATURAL_SPAWN_AND_DIRECT_LOOT"


def main():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    selected = {row["entity"] for row in json.loads(SELECTED.read_text(encoding="utf-8"))}
    index, missing = collect()
    covered = {entity for model in index.models.values() for entity in model["entities"]}
    gaps, totals = {}, {}
    for entity, record in sorted(registry.items()):
        category = record["category"]
        if category not in LIVING and not category.startswith(("aether:", "undergarden:")) or entity in covered:
            continue
        plain, conditional = index.loot.get(entity, ([], []))
        verdict = classify(entity, index, selected)
        totals[verdict] = totals.get(verdict, 0) + 1
        gaps[entity] = {"category": category, "classification": verdict, "direct_loot": plain,
                        "conditional_loot": conditional, "natural_spawn_sources": len(index.spawns.get(entity, ()))}
    report = {
        "requirement": "BIO-01",
        "registry": {"path": REGISTRY.relative_to(ROOT).as_posix(), "sha256": sha256(REGISTRY),
                     "note": "Historical runtime registry witness; entities added after it need live inventory."},
        "vanilla_data": {"path": VANILLA.relative_to(ROOT).as_posix(), "sha256": VANILLA_SHA256},
        "package": {"path": PACKAGE.relative_to(ROOT).as_posix(), "sha256": sha256(PACKAGE)},
        "unavailable_third_party_server_jars": missing,
        "model_count": len(index.models),
        "covered_entity_count": len(covered),
        "uncovered_living_count": len(gaps),
        "classification_totals": dict(sorted(totals.items())),
        "classification_meaning": {
            "SELECTED_CLAUDE_WAVE_HNN": "Added by the starlight-hunters cohort in this lane.",
            "EXCLUDED_PLAYER_OR_TRADE_AUTHORITY": "Players and traders are not creatures to reproduce.",
            "ENCOUNTER_REVIEW_BOSS_TAG": "Tagged c:bosses; needs first-victory mastery and an encounter route, not an ordinary model.",
            "EXCLUDED_NO_LOOT_TABLE": "No entity loot table in the server closure, so a Fabricator has no native reward to mirror.",
            "EXCLUDED_EMPTY_LOOT": "Loot table has no item entries.",
            "REVIEW_NO_DATA_DECLARED_NATURAL_SPAWN": "Loot exists but spawning is code, structure, summon or conversion driven; natural attunement is not provable from data.",
            "REVIEW_CONDITIONAL_LOOT_ONLY": "Every item is behind a player-kill, chance or entity-state condition; held back under the ordinary-model convention.",
            "CANDIDATE_NATURAL_SPAWN_AND_DIRECT_LOOT": "Eligible for a later ordinary cohort after per-entity reward review.",
        },
        "gaps": gaps,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(index.models)} models, {len(covered)} covered entities, {len(gaps)} uncovered living entities")
    for verdict, count in sorted(totals.items()):
        print(f"  {verdict}: {count}")
    print(OUTPUT)


if __name__ == "__main__":
    main()
