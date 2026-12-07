"""Extract original and configured enchantment ceilings from the exact ATM10 baseline."""
import json
import re
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2]
BASELINE = ROOT / "testing" / "baseline-8.6"
CONFIG = BASELINE / "config" / "apotheosis" / "enchantments.cfg"
VANILLA = BASELINE / "libraries/net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-extra.jar"
OUTPUT = ROOT / "reference" / "audits" / "enchantment-ceilings-baseline-8.6.json"
CATEGORY = re.compile(r'^"([a-z0-9_.-]+:[a-z0-9_/.-]+)" \{\s*\n(.*?)^\}', re.M | re.S)


def config_integer(entry, key):
    match = re.search(rf'^\s*I:"{re.escape(key)}"=(-?\d+)\s*$', entry, re.M)
    return int(match[1]) if match else None


def main():
    definitions = {}
    with ZipFile(VANILLA) as jar:
        for name in sorted(jar.namelist()):
            if name.startswith("data/minecraft/enchantment/") and name.endswith(".json"):
                identity = "minecraft:" + name.removeprefix("data/minecraft/enchantment/").removesuffix(".json")
                definitions[identity] = json.loads(jar.read(name))["max_level"]
    if len(definitions) != 42:
        raise ValueError(f"Unexpected vanilla enchantment count: {len(definitions)}")

    configured = {}
    for identity, body in CATEGORY.findall(CONFIG.read_text(encoding="utf-8-sig")):
        if identity in configured:
            raise ValueError(f"Repeated config category: {identity}")
        source_match = re.search(r'\boriginally (\d+)\.', body)
        original = int(source_match[1]) if source_match else None
        stats = {key: config_integer(body, label) for key, label in (
            ("apothic_configured_max", "Max Level"),
            ("apothic_configured_loot_max", "Max Loot Level"),
            ("apothic_forced_effective_cap", "Forced Level Cap"),
        )}
        if any(value is None for value in stats.values()):
            raise ValueError(f"Incomplete baseline ceiling evidence: {identity}")
        configured[identity] = {
            "vanilla_definition_max": definitions.get(identity),
            "original_max_reported_by_apothic": original,
            **stats,
        }
    if not definitions.keys() <= configured.keys():
        raise ValueError(f"Vanilla entries missing from Apothic config: {definitions.keys() - configured.keys()}")
    mismatches = {key: value for key, value in configured.items() if key in definitions
                  and value["original_max_reported_by_apothic"] is not None
                  and value["original_max_reported_by_apothic"] != definitions[key]}
    report = {
        "status": "STATIC BASELINE",
        "scope": "Raw original Minecraft definitions and Apothic Enchanting settings. Actual access by table, loot, trade, anvil and library still requires runtime verification.",
        "baseline": "ATM10 8.6",
        "minecraft": "1.21.1",
        "apothic_enchanting": "1.6.4",
        "vanilla_definition_source": VANILLA.relative_to(ROOT).as_posix(),
        "apothic_config_source": CONFIG.relative_to(ROOT).as_posix(),
        "vanilla_enchantments": len(definitions),
        "apothic_config_entries": len(configured),
        "configured_at_least_twenty": [k for k, v in sorted(configured.items()) if v["apothic_configured_max"] >= 20],
        "vanilla_origin_mismatches": mismatches,
        "missing_apothic_origin_comment": [key for key, value in sorted(configured.items()) if value["original_max_reported_by_apothic"] is None],
        "enchantments": dict(sorted(configured.items())),
    }
    with OUTPUT.open("x", encoding="utf-8", newline="\n") as out:
        json.dump(report, out, indent=2)
        out.write("\n")
    print(f"{len(definitions)} vanilla definitions, {len(configured)} configured enchantments, {len(mismatches)} vanilla origin discrepancies")


if __name__ == "__main__":
    main()