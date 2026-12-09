"""Inspect the exact selected glaze recipes and directly named conversion paths."""
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
import re
from zipfile import ZipFile

RESOURCE = re.compile(r"(?:^|/)data/[^/]+/(?:recipes?/|tags/items?/)")
CRAFT = {"minecraft:crafting_shaped", "minecraft:crafting_shapeless"}
COOK = {"minecraft:smelting", "clayworks:baking", "ceramics:kiln"}
SCOPE = (
    "Glaze-named recipe and item-tag resources in the exact selected archives, including bundled "
    "compatibility packs and nested providers. The check classifies direct conversion routes. "
    "It does not model arbitrary tag aliases, executable mod behavior, or multi-stage energy recovery."
)


def require(condition, label):
    if not condition:
        raise ValueError(label)


def sha(data):
    return sha256(data).hexdigest()


def plain_item(value):
    return value if isinstance(value, str) else value.get("item", "")


def result_value(value):
    if isinstance(value, str):
        return value, 1
    return value.get("id", value.get("item", "")), value.get("count", 1)


def review_recipe(recipe, location, palette, alternatives):
    require(isinstance(recipe.get("type"), str), f"Missing glaze recipe serializer: {location}")
    kind = recipe["type"]
    if ":" not in kind:
        kind = "minecraft:" + kind
    result, amount = result_value(recipe.get("result", {}))
    if kind == "actuallyadditions:color_change":
        source = plain_item(recipe["ingredient"])
        require(source in palette and result in palette and amount == 1, f"New glaze recolor result: {location}")
        alternatives[source] = result
    elif kind == "chipped:workbench":
        groups = {entry.get("tag") for entry in recipe["ingredients"] if "glazed_terracotta" in str(entry)}
        require(groups == {"chipped:" + item.split(":")[1] for item in palette if item.startswith("minecraft:")},
                f"The Chipped palette groups changed: {location}")
    elif kind in COOK:
        source = plain_item(recipe["ingredient"])
        require(result.endswith("_glazed_terracotta") and source == result.replace("_glazed_terracotta", "_terracotta")
                and amount == 1, f"Changed glaze cooking result or substrate: {location}")
    else:
        require(kind in CRAFT | {"occultism:ritual"} and not result.endswith((":terracotta", "_terracotta")),
                f"Review this new direct glaze recovery rule: {location}")
    return kind


def direct_resources(archive, parent, palette, alternatives, findings, counts):
    for name in sorted(archive.namelist()):
        if name.startswith("META-INF/jarjar/") and name.endswith(".jar"):
            with ZipFile(BytesIO(archive.read(name))) as nested:
                direct_resources(nested, parent + "!" + name, palette, alternatives, findings, counts)
        if not name.endswith(".json") or not RESOURCE.search(name):
            continue
        raw = archive.read(name)
        if b"glazed_terracotta" not in raw:
            continue
        location = f"{parent}!{name}"
        item = json.loads(raw)
        if "/tags/" in name:
            kind = "item_tag"
        else:
            kind = review_recipe(item, location, palette, alternatives)
        counts[kind] += 1
        findings[location] = sha(raw)


def take_snapshot(sources, native_assets, palette):
    findings, alternatives, counts = {}, {}, Counter()
    for name, source in sources:
        with ZipFile(source) as archive:
            direct_resources(archive, name, palette, alternatives, findings, counts)
    with ZipFile(native_assets) as archive:
        direct_resources(archive, native_assets.name, palette, alternatives, findings, counts)
    vanilla = {key for key in palette if key.startswith("minecraft:")}
    require(set(alternatives) == set(alternatives.values()) == vanilla,
            "The Actually Additions recolor cycle differs from the original sixteen glazes")
    require(counts["chipped:workbench"] == 1, "Unexpected Chipped glaze workbench path")
    return {"scope": SCOPE, "recipes_by_kind": dict(sorted(counts.items())),
            "one_to_one_recolors": dict(sorted(alternatives.items())),
            "matched_resource_sha256": dict(sorted(findings.items()))}
