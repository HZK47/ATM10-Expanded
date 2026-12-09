"""Add native concentrated and extended batches to the packaged industrial brewing catalog.

Integrated.205 ships Industrial Brewing Transactions 0.1.9. This build recreates that exact
catalog source, proves it compiles back to the shipped RecipeChoice class, then appends six
vanilla Glowstone and Redstone mixes. Only the RecipeChoice class and the version change.
"""
import json
import os
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
EXPERIMENTS = SOURCE.parents[1]
NATIVE_BREWS_SOURCE = EXPERIMENTS / "industrial-native-brews"
sys.path.insert(0, str(EXPERIMENTS / "field-draughts-industrial"))
NATIVE_BREWS = run_path(str(NATIVE_BREWS_SOURCE / "build.py"))
FIELD_INDUSTRIAL = NATIVE_BREWS["PREVIOUS"]
ROOT, require, run, write_zip, publish, locked_jars = (
    NATIVE_BREWS[name] for name in ("ROOT", "require", "run", "write_zip", "publish", "locked_jars"))

OUT = ROOT / "testing/claude-wave-magic/industrial-concentrates"
PARENT_JAR = "atmx-industrial-brewing-transactions-0.1.9.jar"
PARENT_SHA = "67fe8632924173dbb193998ca1be0d201cf0cc99952668850f403820dd70e2dd"
ARTIFACT = "atmx-industrial-brewing-transactions-0.1.10.jar"
RECIPE_ENUM = NATIVE_BREWS["RECIPE_ENUM"]
META = NATIVE_BREWS["META"]
FIELD = NATIVE_BREWS["FIELD"]
FIELD_PIN = NATIVE_BREWS["FIELD_PIN"]
PRIOR = FIELD_INDUSTRIAL["PRIOR"]
PRIOR_SOURCE_PIN = FIELD_INDUSTRIAL["PREDECESSOR_SOURCE_PIN"]
BASELINE_RECEIPT = "reference/audits/integrated-development-candidate-205{suffix}.json"
SUFFIXES = ("", "-stellar-1", "-mobility-1", "-skyfall-1")
GUIDE = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/industrial_concentrates.json"

# The 0.1.9 catalog, exactly as industrial-native-brews/build.py generates it.
NATIVE_BREWS_MARKER = "        ANTIDOTE(FieldDraughts.Brew.ANTIDOTE);"
NATIVE_BREWS_RECIPES = '''        ANTIDOTE(FieldDraughts.Brew.ANTIDOTE),
        STRENGTH("minecraft:strength", "Strength", Items.BLAZE_POWDER, "Blaze Powder", Potions.STRENGTH),
        HEALING("minecraft:healing", "Healing", Items.GLISTERING_MELON_SLICE, "Glistering Melon Slices", Potions.HEALING);'''

# New entries use the existing eight-field constructor: the charged reagent is also the
# native mix reagent, and the plain drinkable potion of the same effect is the base.
# Vanilla 1.21.1 has no Strong Night Vision and no Long Healing, so those are absent.
CONCENTRATE_MARKER = '''        HEALING("minecraft:healing", "Healing", Items.GLISTERING_MELON_SLICE, "Glistering Melon Slices", Potions.HEALING);'''
CONCENTRATE_RECIPES = '''        HEALING("minecraft:healing", "Healing", Items.GLISTERING_MELON_SLICE, "Glistering Melon Slices", Potions.HEALING),
        STRONG_STRENGTH("minecraft:strong_strength", "Strength II", Items.GLOWSTONE_DUST, "Glowstone Dust",
            Items.GLOWSTONE_DUST, Potions.STRENGTH, "Potions of Strength", Potions.STRONG_STRENGTH),
        LONG_STRENGTH("minecraft:long_strength", "Extended Strength", Items.REDSTONE, "Redstone Dust",
            Items.REDSTONE, Potions.STRENGTH, "Potions of Strength", Potions.LONG_STRENGTH),
        STRONG_HEALING("minecraft:strong_healing", "Instant Health II", Items.GLOWSTONE_DUST, "Glowstone Dust",
            Items.GLOWSTONE_DUST, Potions.HEALING, "Potions of Healing", Potions.STRONG_HEALING),
        STRONG_SWIFTNESS("minecraft:strong_swiftness", "Swiftness II", Items.GLOWSTONE_DUST, "Glowstone Dust",
            Items.GLOWSTONE_DUST, Potions.SWIFTNESS, "Potions of Swiftness", Potions.STRONG_SWIFTNESS),
        LONG_SWIFTNESS("minecraft:long_swiftness", "Extended Swiftness", Items.REDSTONE, "Redstone Dust",
            Items.REDSTONE, Potions.SWIFTNESS, "Potions of Swiftness", Potions.LONG_SWIFTNESS),
        LONG_NIGHT_VISION("minecraft:long_night_vision", "Extended Night Vision", Items.REDSTONE, "Redstone Dust",
            Items.REDSTONE, Potions.NIGHT_VISION, "Potions of Night Vision", Potions.LONG_NIGHT_VISION);'''


def digest(data):
    return sha256(data).hexdigest()


def file_hash(path):
    return digest(path.read_bytes())


def replace_once(text, old, new):
    require(text.count(old) == 1, "Reviewed catalog marker changed: " + old.strip()[:60])
    return text.replace(old, new, 1)


def select_parent():
    """Bind the four Integrated.205 variants and return the shared 0.1.9 JAR and its pinned dependencies."""
    baseline = run_path(str(PRIOR / "build.py"))
    dependencies = baseline["PINNED"] | baseline["REACTOR"]["EXTRA"]
    require(file_hash(FIELD) == FIELD_PIN, "Frozen Field Draughts API differs")
    for path, expected in dependencies.items():
        require(file_hash(path) == expected, path.name)
    profiles, parent = {}, None
    for suffix in SUFFIXES:
        receipt = json.loads((ROOT / BASELINE_RECEIPT.format(suffix=suffix)).read_bytes())
        folder = ROOT / receipt["archive_directory"]
        for filename, pin in receipt["archive_sha256"].items():
            require(file_hash(folder / filename) == pin, filename)
        with ZipFile(folder / "ATM10-Expanded-Server.zip") as server, \
                ZipFile(folder / "ATM10-Expanded-Client.zip") as client:
            prefix = "overrides/atm10-expanded/"
            raw_lock = server.read("release-lock.json")
            require(raw_lock == client.read(prefix + "release-lock.json")
                    and digest(raw_lock) == receipt["shared_lock_sha256"], receipt["version"])
            inventory = locked_jars(json.loads(raw_lock))
            for path, pin in dependencies.items():
                if path.parent.name == "mods" or path.name in inventory:
                    require(inventory.get(path.name) == pin, "Dependency pin moved: " + path.name)
            require(inventory[FIELD.name] == FIELD_PIN and inventory[PARENT_JAR] == PARENT_SHA,
                    "Brewing dependency pins differ")
            member = "overlay/mods/" + PARENT_JAR
            candidate = server.read(member)
            require(digest(candidate) == PARENT_SHA and prefix + member not in client.namelist(),
                    "Server-only 0.1.9 parent differs in " + receipt["version"])
            require(parent is None or candidate == parent, "Brewing parent differs between variants")
            parent = candidate
        profiles[receipt["version"]] = {"archives_sha256": receipt["archive_sha256"],
                                        "lock_sha256": receipt["shared_lock_sha256"]}
    return parent, profiles, baseline, dependencies


def compile_source(work, name, text, classpath, extra_sources=()):
    """Compile one generated controller source into work/name and return the class folder."""
    folder = work / name
    classes = folder / "classes"
    classes.mkdir(parents=True)
    java = folder / "IndustrialBrewing.java"
    java.write_text(text, encoding="utf-8", newline="\n")
    sources = [java, *extra_sources]
    args = folder / "compile.args"
    args.write_text("\n".join([
        "--release 21", "-proc:none", "-encoding UTF-8", f'-d "{classes.as_posix()}"',
        f'-classpath "{classpath}"', *(f'"{path.as_posix()}"' for path in sources)
    ]) + "\n", encoding="utf-8")
    run("javac", "@" + str(args), cwd=folder)
    return classes


def build(work, parent, baseline, dependencies):
    raw = (PRIOR / "IndustrialBrewing.java").read_bytes()
    require(digest(raw) == PRIOR_SOURCE_PIN, "Frozen base controller source differs")
    inherited = FIELD_INDUSTRIAL["update"](raw.decode().replace("\r\n", "\n"))
    shipped_text = replace_once(inherited, NATIVE_BREWS_MARKER, NATIVE_BREWS_RECIPES)
    concentrate_text = replace_once(shipped_text, CONCENTRATE_MARKER, CONCENTRATE_RECIPES)

    parent_path = work / PARENT_JAR
    parent_path.write_bytes(parent)
    libraries = baseline["PREVIOUS"]["manifest"]()
    classpath = os.pathsep.join(
        path.as_posix() for path in (FIELD, parent_path, baseline["MEK"], *dependencies, *libraries))
    with ZipFile(BytesIO(parent)) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}

    # Stage 1: the regenerated 0.1.9 source must compile back to every shipped controller class.
    shipped = compile_source(work, "shipped", shipped_text, classpath)
    for path in shipped.rglob("IndustrialBrewing*.class"):
        member = path.relative_to(shipped).as_posix()
        require(path.read_bytes() == files[member], "Regenerated 0.1.9 source differs at " + member)

    # Stage 2: the concentrate catalog changes only the RecipeChoice enum.
    fixture_source = SOURCE / "ConcentrateFixture.java"
    concentrate = compile_source(work, "concentrate", concentrate_text, classpath, [fixture_source])
    for path in concentrate.rglob("IndustrialBrewing*.class"):
        member = path.relative_to(concentrate).as_posix()
        if member != RECIPE_ENUM:
            require(path.read_bytes() == files[member], "Unexpected controller change: " + member)
    require(files[META].count(b'version="0.1.9"') == 1, "Unexpected predecessor version")
    files[META] = files[META].replace(b'version="0.1.9"', b'version="0.1.10"')
    files[RECIPE_ENUM] = (concentrate / RECIPE_ENUM).read_bytes()
    candidate = work / ARTIFACT
    write_zip(candidate, files)

    # Detached fixture against the vanilla registry and the packaged enum.
    field_base = NATIVE_BREWS["PREVIOUS"]["BASE"]
    vanilla = field_base["VANILLA"]
    assets = vanilla.with_name(vanilla.name.replace("-srg.jar", "-extra.jar"))
    fixture_dir = work / "fixture"
    fixture_class = "dev/atmx/industrialbrewing/ConcentrateFixture.class"
    (fixture_dir / fixture_class).parent.mkdir(parents=True)
    (fixture_dir / fixture_class).write_bytes((concentrate / fixture_class).read_bytes())
    fixture_cp = os.pathsep.join([str(fixture_dir), str(candidate), str(vanilla), str(assets), classpath])
    result = subprocess.run([field_base["BASE"]["JAVA"], "-cp", fixture_cp,
                             "dev.atmx.industrialbrewing.ConcentrateFixture"],
                            cwd=work, capture_output=True, encoding="utf-8", errors="replace", timeout=60)
    require(result.returncode == 0, result.stdout + result.stderr)
    fixture = next(line[line.index("PASS "):] for line in result.stdout.splitlines() if "PASS " in line)
    return candidate.read_bytes(), fixture, concentrate_text


def main():
    parent, profiles, baseline, dependencies = select_parent()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="brew-", dir=OUT) as folder:
        artifact, fixture, generated = build(Path(folder), parent, baseline, dependencies)
    report = {
        "requirements": ["ALCH-01", "QUEST-04"],
        "side": "DEDICATED_SERVER",
        "artifact": ARTIFACT,
        "artifact_sha256": digest(artifact),
        "replaced": PARENT_JAR,
        "replaced_sha256": PARENT_SHA,
        "exact_profiles": profiles,
        "changed_jar_members": [META, RECIPE_ENUM],
        "regenerated_parent_classes": "identical to the shipped 0.1.9 controller classes",
        "generated_source_sha256": digest(generated.encode()),
        "source_sha256": {
            path.relative_to(SOURCE).as_posix(): file_hash(path)
            for path in sorted(SOURCE.rglob("*")) if path.is_file()
        },
        "proposed_shared_guide": GUIDE,
        "detached_fixture": fixture,
        "live_acceptance": "NOT RUN",
    }
    publish(OUT / ARTIFACT, artifact)
    publish(OUT / "verification.json", (json.dumps(report, indent=2, sort_keys=True) + "\n").encode())
    print(ARTIFACT, report["artifact_sha256"], fixture)


if __name__ == "__main__":
    main()
