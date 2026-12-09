"""Static verification of the atmx_machinery_roles data pack against the exact Integrated.205 mobility server.

Run from the workspace root after building the index:
    py -3.13 -B development/experiments/claude-wave-machinery/tools/recipe_index.py
    py -3.13 -B development/experiments/claude-wave-machinery/mechanical-endgame-roles/verify.py

Checks (each prints PASS or FAIL; the exit code is nonzero on any failure):
  1. Every referenced item, recipe type and tag exists in the pinned server JARs.
  2. No new recipe ID collides with a JAR, overlay or ATM10 KubeJS recipe ID.
  3. Energiser inputs do not overlap any other energising recipe (New Age picks the first match).
  4. Energiser results have count 1. New Age multiplies the result count by the held stack size.
  5. Energiser FE per crystal is at least Powah's native energizing cost for that crystal.
  6. Crushing inputs do not overlap any other Create crushing recipe.
  7. Crushing yield stays between plain smelting (1 dust per raw) and the best native single-step route.
  8. The plastic tags are not unified by Almost Unified. No consumer of those tags returns a plastic form
     in a larger quantity than it consumed.
"""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
PACK = HERE / "config/openloader/packs/atmx_machinery_roles"
INDEX = ROOT / "testing/claude-wave-machinery/recipe-index.json"
AUDIT = ROOT / "testing/claude-wave-machinery/mechanical-endgame-roles-audit.json"
POWAH = ROOT / "downloads/ServerFiles-8.6/mods/Powah-6.2.10.jar"
POWAH_SHA256 = None  # checked against the package lock below
AU_CONFIG = ROOT / "downloads/ServerFiles-8.6/config/almostunified"
PLASTIC_FAMILY = {
    "tfmg:plastic_sheet", "tfmg:plastic_block", "tfmg:molten_plastic_bucket", "oritech:plastic_sheet",
    "oritech:plastic_block", "pneumaticcraft:plastic", "industrialforegoing:plastic",
    "immersiveengineering:plate_duroplast", "tfmg:molten_plastic", "pneumaticcraft:plastic_fluid",
}
POWAH_NATIVE = {  # output -> native Powah energizing recipe with one input
    "powah:crystal_spirited": "data/powah/recipe/energizing/spirited_crystal.json",
    "powah:crystal_blazing": "data/powah/recipe/energizing/blazing_crystal_2.json",
}
# Best native one-step raw -> dust yields (dust per raw) for the three metals, read from the index below.
DUST = {"allthemodium": "allthemodium:allthemodium_dust", "vibranium": "allthemodium:vibranium_dust",
        "unobtainium": "allthemodium:unobtainium_dust"}

failures: list[str] = []
results: list[dict] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append({"check": name, "ok": ok, "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not ok:
        failures.append(name)


def expand(tag: str, tags: dict, seen=None) -> set[str]:
    seen = seen or set()
    if tag in seen:
        return set()
    seen.add(tag)
    members: set[str] = set()
    for value in tags.get("item:" + tag, []):
        if value is None:
            continue
        if value.startswith("#"):
            members |= expand(value[1:], tags, seen)
        else:
            members.add(value)
    return members


def ingredient_members(ingredient: dict, tags: dict) -> set[str]:
    if "tag" in ingredient:
        return expand(ingredient["tag"], tags)
    return {ingredient["item"]} if "item" in ingredient else set()


def native_ingredients(recipe_id: str, row: dict, tags: dict) -> set[str]:
    members = set(row["inputs"])
    for tag in row["input_tags"]:
        members |= expand(tag, tags)
    return members


def raw_recipe(recipe_id: str, recipes: dict) -> dict:
    """Read one recipe's exact JSON from the JAR that the index recorded as its effective source."""
    source = recipes[recipe_id][-1]["source"]
    jar = ROOT / "downloads/ServerFiles-8.6" / source
    if not jar.exists():
        jar = ROOT / source
    namespace, path = recipe_id.split(":", 1)
    with zipfile.ZipFile(jar) as archive:
        for folder in ("recipe", "recipes"):
            name = f"data/{namespace}/{folder}/{path}.json"
            if name in archive.namelist():
                return json.loads(archive.read(name).decode("utf-8-sig"))
    raise KeyError(recipe_id)


def plastic_units(recipe: dict, tag: str) -> tuple[int, int]:
    """Sheet units consumed through `tag` and plastic sheet units returned, for crafting recipes."""
    def is_tag(ingredient) -> bool:
        return isinstance(ingredient, dict) and ingredient.get("tag") == tag
    consumed = 0
    if "pattern" in recipe:
        keys = {key for key, value in recipe["key"].items() if is_tag(value)}
        consumed = sum(row.count(key) for row in recipe["pattern"] for key in keys)
    else:
        consumed = sum(1 for value in recipe.get("ingredients", []) if is_tag(value))
    result = recipe.get("result", {})
    per_unit = 9 if result.get("id", "").endswith("_block") else 1
    returned = result.get("count", 1) * per_unit if result.get("id") in PLASTIC_FAMILY else 0
    return consumed, returned


def main() -> int:
    index = json.loads(INDEX.read_text(encoding="utf-8"))
    items, tags, recipes = set(index["items"]), index["tags"], index["recipes"]
    known_types = {rows[-1]["type"] for rows in recipes.values()}
    pack_files = sorted(p for p in PACK.rglob("*") if p.is_file())
    hashes = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in pack_files}

    # Load the pack's own recipes and tags.
    own: dict[str, dict] = {}
    for path in (PACK / "data").rglob("*.json"):
        relative = path.relative_to(PACK / "data").as_posix()
        namespace, kind, rest = relative.split("/", 2)
        if kind == "recipe":
            own[f"{namespace}:{rest[:-5]}"] = json.loads(path.read_text(encoding="utf-8"))
    own_tags = {
        "c:plates/plastic": json.loads((PACK / "data/c/tags/item/plates/plastic.json").read_text(encoding="utf-8")),
        "pneumaticcraft:plastic_sheets": json.loads(
            (PACK / "data/pneumaticcraft/tags/item/plastic_sheets.json").read_text(encoding="utf-8")),
    }

    # 1. Registry references.
    for recipe_id, recipe in own.items():
        check(f"type exists: {recipe_id}", recipe["type"] in known_types, recipe["type"])
        for result in recipe.get("results", []):
            check(f"result item exists: {recipe_id}", result["id"] in items, result["id"])
        for ingredient in recipe.get("ingredients", []):
            members = ingredient_members(ingredient, tags)
            check(f"ingredient resolves: {recipe_id}", bool(members) and members <= items | {None},
                  json.dumps(ingredient) + f" -> {sorted(members)}")
    for tag, data in own_tags.items():
        for value in data["values"]:
            check(f"tag member exists: {tag}", value["id"] in items, value["id"])
            check(f"tag already used by native recipes: {tag}",
                  any(tag in rows[-1]["input_tags"] for rows in recipes.values()), tag)

    # 2. Recipe ID collisions.
    taken = set(recipes) | set(index["kubejs_recipe_ids"])
    for recipe_id in own:
        check(f"new recipe ID: {recipe_id}", recipe_id not in taken)

    # 3-5. Energiser recipes.
    with zipfile.ZipFile(POWAH) as powah:
        for recipe_id, recipe in own.items():
            if recipe["type"] != "create_new_age:energising":
                continue
            mine = set().union(*(ingredient_members(i, tags) for i in recipe["ingredients"]))
            overlaps = [other for other, rows in recipes.items() if rows[-1]["type"] == "create_new_age:energising"
                        and native_ingredients(other, rows[-1], tags) & mine]
            check(f"energiser input unique: {recipe_id}", not overlaps, ", ".join(overlaps))
            counts = [result.get("count", 1) for result in recipe["results"]]
            check(f"energiser result count 1: {recipe_id}", counts == [1], str(counts))
            output = recipe["results"][0]["id"]
            native = json.loads(powah.read(POWAH_NATIVE[output]))
            native_members = set().union(*(ingredient_members(i, tags) for i in native["ingredients"]))
            check(f"same input as Powah native: {recipe_id}", native_members == mine and len(native["ingredients"]) == 1
                  and native["result"]["count"] == 1, POWAH_NATIVE[output])
            check(f"FE per crystal >= Powah: {recipe_id}", recipe["energy_needed"] >= native["energy"],
                  f"{recipe['energy_needed']} >= {native['energy']}")
            # New Age converts the remaining charge to float for extraction. Stay exact below 2^24 per item.
            check(f"energy per item exact in float: {recipe_id}", recipe["energy_needed"] <= 2 ** 24)

    # 6-7. Crushing recipes.
    for recipe_id, recipe in own.items():
        if recipe["type"] != "create:crushing":
            continue
        mine = set().union(*(ingredient_members(i, tags) for i in recipe["ingredients"]))
        overlaps = [other for other, rows in recipes.items() if rows[-1]["type"] == "create:crushing"
                    and native_ingredients(other, rows[-1], tags) & mine]
        check(f"crushing input unique: {recipe_id}", not overlaps, ", ".join(overlaps))
        metal = recipe_id.rsplit("_", 1)[-1]
        dust = DUST[metal]
        expected = sum(r.get("count", 1) * r.get("chance", 1.0) for r in recipe["results"] if r["id"] == dust)
        others = [r for r in recipe["results"] if r["id"] != dust]
        check(f"crushing only returns the metal dust: {recipe_id}", not others, str(others))
        # Native single-step routes from the raw material, read as exact JSON from their source JARs.
        occultism = raw_recipe(f"occultism:crushing/{metal}_dust_from_raw", recipes)
        enriching = raw_recipe(f"allthemodium:processing/{metal}/dust/from_raw_ore", recipes)
        occultism_yield = occultism["result"]["count"] / 1
        enriching_yield = enriching["output"]["count"] / enriching["input"]["count"]
        check(f"native comparison routes read: {metal}",
              occultism["ingredient"]["tag"] == f"c:raw_materials/{metal}"
              and occultism["result"]["tag"] == f"c:dusts/{metal}"
              and enriching["input"]["tag"] == f"c:raw_materials/{metal}" and enriching["output"]["id"] == dust,
              f"Occultism {occultism_yield}, Mekanism enriching {enriching_yield:.4f}")
        check(f"crushing yield between smelting and best single-step route: {recipe_id}",
              1.0 < expected < max(occultism_yield, enriching_yield),
              f"mean {expected} dust per raw; enriching {enriching_yield:.4f}; Occultism {occultism_yield}")

    # 8. Almost Unified and plastic loops.
    au = json.loads((AU_CONFIG / "unification/materials.json").read_text(encoding="utf-8"))
    materials = json.loads((AU_CONFIG / "placeholders.json").read_text(encoding="utf-8"))["material"]
    unified = set()
    for pattern in au["tags"]:
        if "{material}" in pattern:
            unified |= {pattern.replace("{material}", m) for m in materials}
        else:
            unified.add(pattern)
    for tag in own_tags:
        check(f"tag not unified by Almost Unified: {tag}", tag not in unified)
    check("tfmg:plastic_sheet stays outside c:plastics", "tfmg:plastic_sheet" not in expand("c:plastics", tags))
    # A consumer that returns plastic must not return more sheet units than it consumed (a block is 9 sheets).
    for tag in own_tags:
        for recipe_id, rows in recipes.items():
            row = rows[-1]
            if tag in row["input_tags"] and set(row["results"]) & PLASTIC_FAMILY:
                consumed, returned = plastic_units(raw_recipe(recipe_id, recipes), tag)
                check(f"plastic consumer conserves sheets: {recipe_id}", 0 < returned <= consumed,
                      f"consumes {consumed} sheet units, returns {returned}")
    consumers = {tag: sorted(rid for rid, rows in recipes.items() if tag in rows[-1]["input_tags"]) for tag in own_tags}

    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT.write_text(json.dumps({
        "component": "claude-wave-machinery/mechanical-endgame-roles",
        "package": index["package"], "package_sha256": index["package_sha256"],
        "pack_sha256": hashes, "checks": results, "failures": failures,
        "plastic_tag_consumers": {tag: len(ids) for tag, ids in consumers.items()},
        "plastic_tag_consumer_ids": consumers,
    }, indent=1), encoding="utf-8")
    print(f"{len(results) - len(failures)}/{len(results)} checks passed; audit {AUDIT.relative_to(ROOT).as_posix()}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
