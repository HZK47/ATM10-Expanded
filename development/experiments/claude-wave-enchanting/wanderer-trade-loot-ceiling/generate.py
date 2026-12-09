"""Generate the Apotheosis rare Wandering Trader rank ceiling pack (ENCH-01).

Apothic Enchanting 1.6.4 caps villager book trades and random loot at each enchantment's
configured "Max Loot Level" through its ench_info_loot_redirector coremod. In the pinned
ATM10 configuration that value equals the original maximum for every enchantment.
Apotheosis 8.9.0's ten tiered rare-gear Wandering Trader offers instead write fixed
"minecraft:enchantments" components, which the coremod never sees. At the Summit and
Pinnacle world tiers they sell, for emeralds, ranks up to Sharpness X, Efficiency X and
Rebounding X, which is above even the expanded maximum the progressive anvils accept.

This generator copies each affected trade file from the pinned JAR and lowers only the
ranks above that configured loot ceiling down to it. Item, name, price, tier, rarity, XP
and conditions are unchanged. Use --check to confirm the committed pack matches.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[4]
SOURCE = Path(__file__).resolve().parent
APOTHEOSIS = ROOT / "downloads/ServerFiles-8.6/mods/Apotheosis-1.21.1-8.9.0.jar"
APOTHEOSIS_SHA256 = "23a8b4a21d0d8744f097c77c8a96fcba14c4b95f3b1bb542412f40dab272872e"
ENCHANT_CONFIG = ROOT / "downloads/ServerFiles-8.6/config/apotheosis/enchantments.cfg"
PACK = SOURCE / "config/openloader/packs/atmx_wanderer_trade_loot_ceiling"
TRADES = "data/apotheosis/wanderer_trades/"
CATEGORY = re.compile(r'^"([a-z0-9_.-]+:[a-z0-9_/.-]+)" \{\s*\n(.*?)^\}', re.M | re.S)
PACK_META = {"pack": {"pack_format": 48,
                      "description": "ATM10 Expanded rare Wandering Trader ranks at the configured loot ceiling"}}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def loot_ceilings():
    ceilings = {}
    for identity, body in CATEGORY.findall(ENCHANT_CONFIG.read_text(encoding="utf-8-sig")):
        match = re.search(r'^\s*I:"Max Loot Level"=(-?\d+)\s*$', body, re.M)
        if match:
            ceilings[identity] = int(match[1])
    if len(ceilings) < 100:
        raise ValueError("Unexpected Apothic enchantment configuration")
    return ceilings


def clamp(node, ceilings, changes, trail=()):
    if isinstance(node, dict):
        component = node.get("minecraft:enchantments")
        if isinstance(component, dict) and isinstance(component.get("levels"), dict):
            for identity, level in component["levels"].items():
                ceiling = ceilings.get(identity)
                if ceiling is None:
                    raise ValueError(f"No configured loot ceiling for {identity}")
                if isinstance(level, int) and level > ceiling:
                    component["levels"][identity] = ceiling
                    changes.append({"tier": trail[1] if len(trail) > 1 else None, "enchantment": identity,
                                    "original_rank": level, "admitted_rank": ceiling})
        for key, child in node.items():
            clamp(child, ceilings, changes, trail + (str(key),))
    elif isinstance(node, list):
        for index, child in enumerate(node):
            clamp(child, ceilings, changes, trail + (str(index),))


def generate():
    if sha256(APOTHEOSIS) != APOTHEOSIS_SHA256:
        raise ValueError("Unexpected Apotheosis artifact")
    ceilings = loot_ceilings()
    outputs, summary = {}, {}
    with ZipFile(APOTHEOSIS) as jar:
        for name in sorted(n for n in jar.namelist() if n.startswith(TRADES) and n.endswith(".json")):
            document = json.loads(jar.read(name).decode("utf-8"))
            changes = []
            clamp(document, ceilings, changes)
            if changes:
                outputs[name] = json.dumps(document, indent=4) + "\n"
                summary[name] = changes
    outputs["pack.mcmeta"] = json.dumps(PACK_META, indent=2) + "\n"
    return outputs, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="Verify the committed pack instead of writing it.")
    args = parser.parse_args()
    outputs, summary = generate()
    existing = {path.relative_to(PACK).as_posix() for path in PACK.rglob("*") if path.is_file()} if PACK.exists() else set()
    if args.check:
        mismatched = [name for name, text in outputs.items()
                      if not (PACK / name).is_file() or (PACK / name).read_text(encoding="utf-8") != text]
        extra = sorted(existing - set(outputs))
        if mismatched or extra:
            raise SystemExit(f"Pack differs: mismatched={mismatched} extra={extra}")
    else:
        for stale in existing - set(outputs):
            (PACK / stale).unlink()
        for name, text in outputs.items():
            target = PACK / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="\n")
    files = {name: hashlib.sha256(text.encode("utf-8")).hexdigest() for name, text in sorted(outputs.items())}
    print(json.dumps({"apotheosis_sha256": APOTHEOSIS_SHA256, "files": files,
                      "changed_trades": len(summary), "changed_ranks": sum(len(v) for v in summary.values()),
                      "changes": summary}, indent=2))


if __name__ == "__main__":
    main()
