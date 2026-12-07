"""Compile the isolated NeoForge progressive-anvil experiment using the locked local runtime."""
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "development" / "experiments" / "progressive-anvils" / "src" / "main"
BASELINE = ROOT / "testing" / "baseline-8.6"
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
BUILD = ROOT / "testing" / "mod-builds" / "progressive-anvils"
MOD = "atm10anvils"

TIERS = {
    "allthemodium": ("allthemodium:block/allthemodium_block", "minecraft:block/gold_block"),
    "vibranium": ("allthemodium:block/vibranium_block", "minecraft:block/amethyst_block"),
    "unobtainium": ("allthemodium:block/unobtainium_block", "minecraft:block/diamond_block"),
    "stellar": ("minecraft:block/netherite_block", "minecraft:block/amethyst_block"),
    "transcendent": ("minecraft:block/crying_obsidian", "minecraft:block/netherite_block"),
}
INGREDIENTS = {
    "allthemodium": (["AAA", "IBI", " A "], {
        "A": "allthemodium:allthemodium_block", "I": "allthemodium:allthemodium_ingot", "B": "minecraft:anvil",
    }),
    "vibranium": (["AAA", "IBI", " A "], {
        "A": "allthemodium:vibranium_block", "I": "allthemodium:vibranium_ingot", "B": f"{MOD}:allthemodium_anvil",
    }),
    "unobtainium": (["AAA", "IBI", " A "], {
        "A": "allthemodium:unobtainium_block", "I": "allthemodium:unobtainium_ingot", "B": f"{MOD}:vibranium_anvil",
    }),
    "stellar": (["ASA", "PBP", " N "], {
        "A": "allthemodium:unobtainium_block", "S": "allthetweaks:atm_star", "P": "mekanism:pellet_antimatter",
        "B": f"{MOD}:unobtainium_anvil", "N": "minecraft:netherite_block",
    }),
    "transcendent": (["SIS", "PBP", "AAA"], {
        "S": "allthetweaks:atm_star", "I": "irons_spellbooks:legendary_ink", "P": "mekanism:pellet_antimatter",
        "B": f"{MOD}:stellar_anvil", "A": "allthemodium:unobtainium_block",
    }),
}


def json_member(archive, path, content):
    archive.writestr(path, json.dumps(content, indent=2) + "\n")


def content(archive):
    translations = {
        f"message.{MOD}.locked": "This anvil cannot apply that level or create a new advanced level.",
        f"message.{MOD}.preserve": "This operation would remove a previously applied enchantment.",
        f"message.{MOD}.cost": "This operation has no valid payable experience cost.",
    }
    own_blocks = []
    for tier, textures in TIERS.items():
        name = f"{tier}_anvil"
        identity = f"{MOD}:{name}"
        own_blocks.append(identity)
        translations[f"block.{MOD}.{name}"] = f"{tier.capitalize()} Anvil"
        body, top = textures
        json_member(archive, f"assets/{MOD}/models/block/{name}.json", {
            "parent": "minecraft:block/template_anvil",
            "textures": {"body": body, "top": top, "particle": body},
        })
        json_member(archive, f"assets/{MOD}/models/item/{name}.json", {"parent": f"{MOD}:block/{name}"})
        json_member(archive, f"assets/{MOD}/blockstates/{name}.json", {"variants": {
            f"facing={face}": {"model": f"{MOD}:block/{name}", "y": degrees}
            for face, degrees in (("north", 0), ("east", 90), ("south", 180), ("west", 270))
        }})
        pattern, key = INGREDIENTS[tier]
        json_member(archive, f"data/{MOD}/recipe/{name}.json", {
            "type": "minecraft:crafting_shaped", "category": "equipment", "pattern": pattern,
            "key": {letter: {"item": item} for letter, item in key.items()}, "result": {"id": identity, "count": 1},
        })
        json_member(archive, f"data/{MOD}/loot_table/blocks/{name}.json", {
            "type": "minecraft:block", "pools": [{
                "rolls": 1, "entries": [{"type": "minecraft:item", "name": identity}],
                "conditions": [{"condition": "minecraft:survives_explosion"}],
            }],
        })
    for tag in ("anvil", "mineable/pickaxe", "needs_diamond_tool"):
        json_member(archive, f"data/minecraft/tags/block/{tag}.json", {"values": own_blocks})
    json_member(archive, f"assets/{MOD}/lang/en_us.json", translations)
    reference = json.loads((ROOT / "reference/audits/enchantment-ceilings-baseline-8.6.json").read_text(encoding="utf-8"))
    originals = {
        key: value["vanilla_definition_max"] or value["original_max_reported_by_apothic"]
        for key, value in reference["enchantments"].items()
    }
    json_member(archive, f"{MOD}/original_enchantment_maxima.json", {
        key: value for key, value in originals.items() if value is not None
    })


def main():
    libraries = BASELINE / "libraries"
    loader = libraries / "net/neoforged/neoforge/21.1.266"
    selected = [
        loader / "neoforge-21.1.266-server.jar",
        libraries / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar",
        loader / "neoforge-21.1.266-universal.jar",
        BASELINE / "mods/ApothicEnchanting-1.21.1-1.6.4.jar",
    ]
    if not all(path.is_file() for path in selected):
        raise FileNotFoundError("Compile against the exact installed ATM10 8.6 Java libraries")
    classpath = [*selected, *sorted(set(libraries.rglob("*.jar")) - set(selected))]
    BUILD.mkdir(parents=True, exist_ok=True)
    if BUILD.resolve() != BUILD or not BUILD.is_relative_to(ROOT / "testing"):
        raise ValueError("Anvil build output must stay inside the project testing directory")
    work = BUILD / "classes"
    if work.exists():
        if work.resolve().parent != BUILD.resolve() or work.is_symlink():
            raise ValueError("Unexpected local compiler output path")
        shutil.rmtree(work)
    work.mkdir()
    args = BUILD / "javac.args"
    cp = ";".join(path.as_posix() for path in classpath)
    sources = "".join(f'"{path.as_posix()}"\n' for path in sorted((SOURCE / "java").rglob("*.java")))
    args.write_text(f'--release 21\n-proc:none\n-d\n"{work.as_posix()}"\n-cp\n"{cp}"\n{sources}', encoding="utf-8")
    subprocess.run([str(JDK / "javac.exe"), f"@{args}"], check=True)
    artifact = BUILD / "atm10-progressive-anvils-0.1.0.jar"
    with ZipFile(artifact, "w", compression=ZIP_DEFLATED) as jar:
        for directory in (work, SOURCE / "resources"):
            for path in sorted(directory.rglob("*")):
                if path.is_file():
                    jar.write(path, path.relative_to(directory).as_posix())
        content(jar)
    with ZipFile(artifact) as jar:
        if jar.testzip() is not None or len(jar.namelist()) != len(set(jar.namelist())):
            raise ValueError("Anvil module failed JAR integrity")
    print(artifact)


if __name__ == "__main__":
    main()