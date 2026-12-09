"""Find data-defined enchantment ranks above the original maximum (ENCH-01, ENCH-02).

Apothic Enchanting 1.6.4 keeps Enchantment#getMaxLevel() at the datapack value. Only
its own table, anvil, library, the /enchant command and a fixed coremod class list
read the expanded maximum, while vanilla random loot, villager book trades,
EnchantmentHelper and SingleEnchantment read the loot maximum. A data file can still
name an explicit rank. This audit lists every explicit rank in loot functions and
item components that exceeds the original maximum recorded in
reference/audits/enchantment-ceilings-baseline-8.6.json.

The audit is read-only. It opens archives in place and executes nothing from them.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
CEILINGS = ROOT / "reference/audits/enchantment-ceilings-baseline-8.6.json"
UPSTREAM_MODS = ROOT / "downloads/ServerFiles-8.6/mods"
CANDIDATE_MODS = ROOT / "downloads/candidates"
PACKAGE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.205/ATM10-Expanded-Server.zip"
RECEIPT = ROOT / "reference/audits/integrated-development-candidate-205.json"
DATA_PATH = re.compile(r"(?:^|/)data/([a-z0-9_.-]+)/(.+)\.json$")
ENCHANT_COMPONENTS = ("minecraft:enchantments", "minecraft:stored_enchantments")
KUBEJS_ENCHANT = re.compile(r"enchant[a-z_]*\s*\(\s*['\"]([a-z0-9_.-]+:[a-z0-9_/.-]+)['\"]\s*,\s*(\d+)", re.I)


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def original_ceilings():
    data = json.loads(CEILINGS.read_text(encoding="utf-8"))
    ceilings = {}
    for identity, entry in data["enchantments"].items():
        original = entry["original_max_reported_by_apothic"] or entry["vanilla_definition_max"]
        ceilings[identity] = {"original": original, "expanded": entry["apothic_configured_max"]}
    return ceilings


def highest_value(provider):
    """Return the highest rank a loot number provider can produce, or None if unknown."""
    if isinstance(provider, (int, float)):
        return int(provider)
    if not isinstance(provider, dict):
        return None
    kind = provider.get("type", "minecraft:uniform" if "min" in provider else None)
    if kind == "minecraft:constant":
        return highest_value(provider.get("value"))
    if kind == "minecraft:uniform":
        return highest_value(provider.get("max"))
    if kind == "minecraft:binomial":
        return highest_value(provider.get("n"))
    return None


def explicit_ranks(node, trail=()):
    """Yield (enchantment, highest rank, json trail, mechanism) for explicit ranks."""
    if isinstance(node, dict):
        function = str(node.get("function", "")).removeprefix("minecraft:")
        if function == "set_enchantments" and isinstance(node.get("enchantments"), dict):
            additive = bool(node.get("add", False))
            for identity, provider in node["enchantments"].items():
                yield identity, highest_value(provider), trail, "set_enchantments" + (" add" if additive else "")
        for key in ENCHANT_COMPONENTS:
            value = node.get(key)
            if isinstance(value, dict):
                levels = value.get("levels", value)
                if isinstance(levels, dict):
                    for identity, level in levels.items():
                        if identity != "show_in_tooltip":
                            yield identity, highest_value(level), trail, key
        for key, child in node.items():
            yield from explicit_ranks(child, trail + (str(key),))
    elif isinstance(node, list):
        for index, child in enumerate(node):
            yield from explicit_ranks(child, trail + (str(index),))


def scan_archive(archive, label, ceilings, findings, scanned):
    with ZipFile(archive) as bundle:
        for name in bundle.namelist():
            if name.endswith(".jar") and "META-INF/jarjar/" in name:
                continue
            if name.endswith(".js") and "kubejs/" in name:
                text = bundle.read(name).decode("utf-8", "replace")
                for identity, level in KUBEJS_ENCHANT.findall(text):
                    record(findings, ceilings, label, name, identity, int(level), (), "kubejs literal")
                continue
            match = DATA_PATH.search(name)
            if not match:
                continue
            raw = bundle.read(name)
            if b"enchant" not in raw:
                continue
            try:
                document = json.loads(raw.decode("utf-8-sig"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                continue
            scanned["json_with_enchant_text"] += 1
            for identity, level, trail, mechanism in explicit_ranks(document):
                record(findings, ceilings, label, name, identity, level, trail, mechanism)


def record(findings, ceilings, label, name, identity, level, trail, mechanism):
    ceiling = ceilings.get(identity)
    if level is None:
        findings.append({"source": label, "file": name, "enchantment": identity, "highest_rank": None,
                         "mechanism": mechanism, "path": "/".join(trail), "class": "UNRESOLVED_PROVIDER"})
        return
    if ceiling is None or ceiling["original"] is None:
        return
    if level <= ceiling["original"]:
        return
    expanded = ceiling["expanded"] or ceiling["original"]
    findings.append({
        "source": label,
        "file": name,
        "enchantment": identity,
        "highest_rank": level,
        "original_max": ceiling["original"],
        "expanded_max": expanded,
        "mechanism": mechanism,
        "path": "/".join(trail),
        "class": "ABOVE_EXPANDED" if level > expanded else "ABOVE_ORIGINAL",
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, help="Write the JSON report to this path.")
    args = parser.parse_args()

    ceilings = original_ceilings()
    receipt_text = RECEIPT.read_text(encoding="utf-8")
    findings, sources, scanned = [], [], {"json_with_enchant_text": 0}
    archives = [(path, "upstream:" + path.name, True) for path in sorted(UPSTREAM_MODS.glob("*.jar"))]
    archives += [(path, "candidate:" + path.name, path.name in receipt_text)
                 for path in sorted(CANDIDATE_MODS.glob("*.jar"))]
    for path, label, selected in archives:
        scan_archive(path, label, ceilings, findings, scanned)
        sources.append({"source": label, "sha256": sha256(path), "named_in_integrated_205_receipt": selected})

    with ZipFile(PACKAGE) as package:
        overlay_jars = [name for name in package.namelist() if name.startswith("overlay/mods/") and name.endswith(".jar")]
        scratch = ROOT / "testing/claude-wave-enchanting/overlay-jars"
        scratch.mkdir(parents=True, exist_ok=True)
        for name in overlay_jars:
            target = scratch / Path(name).name
            target.write_bytes(package.read(name))
            scan_archive(target, "overlay:" + target.name, ceilings, findings, scanned)
            sources.append({"source": "overlay:" + target.name, "sha256": sha256(target),
                            "named_in_integrated_205_receipt": True})
    scan_archive(PACKAGE, "overlay-data:" + PACKAGE.name, ceilings, findings, scanned)
    sources.append({"source": "overlay-data:" + PACKAGE.name, "sha256": sha256(PACKAGE),
                    "named_in_integrated_205_receipt": True})

    unique = {}
    for item in findings:
        unique[(item["source"], item["file"], item["enchantment"], item["path"], item["mechanism"])] = item
    findings = sorted(unique.values(), key=lambda item: (item["class"], item["enchantment"], item["source"], item["file"]))
    report = {
        "scope": "Explicit data-defined enchantment ranks above the original maximum. Read-only static scan.",
        "ceilings": str(CEILINGS.relative_to(ROOT)),
        "archives_scanned": len(sources),
        "json_files_with_enchant_text": scanned["json_with_enchant_text"],
        "finding_counts": {kind: sum(1 for item in findings if item["class"] == kind)
                           for kind in ("ABOVE_EXPANDED", "ABOVE_ORIGINAL", "UNRESOLVED_PROVIDER")},
        "findings": findings,
        "sources": sources,
    }
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("archives_scanned", "json_files_with_enchant_text", "finding_counts")}))


if __name__ == "__main__":
    main()
