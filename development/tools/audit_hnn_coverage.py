"""Cross-check Exact Extra Data Models files against the observed HNN entity registry."""
import json
import re
from collections import Counter
from zipfile import ZipFile

from build_release import ROOT, sha256

REGISTRY = ROOT / "benchmarks/expanded-hnn-fish-2/entity-coverage.json"
CATALOG = ROOT / "downloads/candidates/ExtraDataModels-1.21-4.4.2.zip"
RESULT = ROOT / "reference/audits/hnn-coverage-screening.json"
MODEL_PATH = re.compile(r"data/([a-z0-9_.-]+)/data_models/([a-z0-9_./-]+)\.json")
RESOURCE_ID = re.compile(r"[a-z0-9_.-]+:[a-z0-9_./-]+")
VANILLA_NON_CREATURES = frozenset("""
area_effect_cloud armor_stand arrow block_display boat breeze_wind_charge chest_boat
chest_minecart command_block_minecart dragon_fireball egg end_crystal ender_pearl
evoker_fangs experience_bottle experience_orb eye_of_ender falling_block fireball
firework_rocket fishing_bobber furnace_minecart glow_item_frame hopper_minecart
interaction item item_display item_frame leash_knot lightning_bolt llama_spit marker
minecart ominous_item_spawner painting potion shulker_bullet small_fireball snowball
spawner_minecart spectral_arrow text_display tnt tnt_minecart trident wind_charge
wither_skull
""".split())
VANILLA_AUTHORITY = frozenset({"player", "villager", "wandering_trader"})
VANILLA_ENCOUNTERS = frozenset({"giant", "illusioner", "piglin_brute", "pillager", "ravager", "skeleton_horse", "vex", "zombie_horse"})


def classify_addition(primary, variants, registry, runtime_model_ids, model_id):
    if primary not in registry:
        return "PRIMARY_ENTITY_ABSENT"
    if model_id in runtime_model_ids:
        return "EXISTING_MODEL_ID"
    if any(registry[entity]["models"] for entity in (primary, *variants) if entity in registry):
        return "EXISTING_ENTITY_COVERAGE"
    if any(entity not in registry for entity in variants):
        return "VARIANT_REVIEW_REQUIRED"
    return "REWARD_AND_PROGRESSION_REVIEW_REQUIRED"


def scope_entity(entity, record):
    namespace, name = entity.split(":", 1)
    if record["models"]:
        return "MODELED"
    if namespace != "minecraft":
        return "MODDED_MISC_REVIEW" if record["category"] == "misc" else "MODDED_CREATURE_REVIEW"
    if name in VANILLA_NON_CREATURES:
        return "VANILLA_NON_CREATURE_EXCLUDED"
    if name in VANILLA_AUTHORITY:
        return "VANILLA_PLAYER_OR_TRADE_EXCLUDED"
    if name in VANILLA_ENCOUNTERS:
        return "VANILLA_ENCOUNTER_REVIEW"
    return "VANILLA_CREATURE_REVIEW"


def screen():
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    runtime_model_ids = {model for row in registry.values() for model in row["models"]}
    coverage = {"entity_counts": Counter(), "entities_by_status": {}}
    for entity, record in sorted(registry.items()):
        status = scope_entity(entity, record)
        coverage["entity_counts"][status] += 1
        coverage["entities_by_status"].setdefault(status, []).append(entity)

    candidate_counts = Counter()
    candidate_models = {}
    with ZipFile(CATALOG) as archive:
        for name in sorted(archive.namelist()):
            path = MODEL_PATH.fullmatch(name)
            if path is None:
                continue
            namespace, key = path.groups()
            model_id = f"{namespace}:{key}"
            if model_id in candidate_models:
                raise ValueError(f"Duplicate candidate resource: {model_id}")
            try:
                model = json.loads(archive.read(name))
                primary = model.get("entity")
                variants = model.get("variants", [])
                if not isinstance(primary, str) or not RESOURCE_ID.fullmatch(primary):
                    raise ValueError("Invalid primary entity resource ID")
                if not isinstance(variants, list) or not all(
                    isinstance(variant, str) and RESOURCE_ID.fullmatch(variant) for variant in variants
                ):
                    raise ValueError("Invalid variant entity resource IDs")
                status = classify_addition(primary, variants, registry, runtime_model_ids, model_id)
                candidate_models[model_id] = {
                    "status": status,
                    "primary": primary,
                    "variants": variants,
                    "entities_absent_in_witness": [entity for entity in (primary, *variants) if entity not in registry],
                    "fabricator_drop_ids": [
                        row.get("id") for row in model.get("fabricator_drops", []) if isinstance(row, dict)
                    ],
                }
            except ValueError as error:
                status = "INVALID_DATA"
                candidate_models[model_id] = {"status": status, "reason": str(error)}
            candidate_counts[status] += 1
    return {
        "status": "PARTIAL",
        "scope": "Entity classifications use the ATM10 8.6 fish runtime witness. Extra Data Models files are screened statically against that registry.",
        "registry": {"path": REGISTRY.relative_to(ROOT).as_posix(), "sha256": sha256(REGISTRY),
                     "entity_ids": len(registry), "existing_model_ids": len(runtime_model_ids), **coverage},
        "candidate": {"path": CATALOG.relative_to(ROOT).as_posix(), "sha256": sha256(CATALOG),
                      "statuses": candidate_counts, "records": candidate_models},
        "decisions": {
            "VANILLA_NON_CREATURE_EXCLUDED": "Utility, projectile, decoration or object IDs are outside creature reproduction.",
            "VANILLA_PLAYER_OR_TRADE_EXCLUDED": "Keep player identity and trade actors outside automated creature reproduction.",
            "VANILLA_ENCOUNTER_REVIEW": "Review native encounter, discovery gates and rewards before automation.",
            "VANILLA_CREATURE_REVIEW": "Check ordinary and behavior-based production before choosing a distinctive model.",
            "MODDED_MISC_REVIEW": "Inspect implementation. The misc category includes real entities and utility objects.",
            "MODDED_CREATURE_REVIEW": "Check spawn provenance, unique rewards and safe native behavior.",
        },
        "open": [
            "Review modded entity classes, cosmetic variants, resource conditions and scripted encounter exclusions.",
            "Verify candidate item IDs, input, energy, attribution, reward economy and registered runtime outcomes before release.",
        ],
    }


if __name__ == "__main__":
    result = screen()
    # Keep known witness exclusions grounded in the exact runtime registry.
    if result["registry"]["entity_ids"] != 1429 or result["registry"]["entity_counts"]["MODELED"] != 146:
        raise ValueError("The historical runtime witness differs")
    if sum(result["candidate"]["statuses"].values()) != 377:
        raise ValueError("The pinned Extra Data Models archive differs")
    with RESULT.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")
    print(f"Screened {result['registry']['entity_ids']} registry entries and {len(result['candidate']['records'])} candidate models.")
    print(dict(result["candidate"]["statuses"]))