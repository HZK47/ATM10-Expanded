"""Read exact merged gem resources and exercise the native pinned registry in a detached JVM."""
from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
EXPERIMENTS = HERE.parents[1]
IO = run_path(str(EXPERIMENTS / "paid-water-separator/build.py"))
ROOT = IO["ROOT"]
DEFAULT = ROOT / "testing/goety-apotheosis-gem-compat-build/overlay/kubejs/data/apotheosis/gems"
PREFIX = "data/apotheosis/gems/"
BASE = "downloads/ServerFiles-8.6/mods/"
PINS = {
    "apotheosis": (BASE + "Apotheosis-1.21.1-8.9.0.jar", "23a8b4a21d0d8744f097c77c8a96fcba14c4b95f3b1bb542412f40dab272872e"),
    "placebo": (BASE + "Placebo-1.21.1-9.9.4.jar", "d8952c019d6e54befe37155bc9876985ec57bf73dd33872115c7a65ac6bceba0"),
    "attributes": (BASE + "ApothicAttributes-1.21.1-2.11.0.jar", "17c42bb6dd5c0d820fe090e1bb5959578cd5ab7b70caf98a2a59b319fcc7e1ba"),
    "enchanting": (BASE + "ApothicEnchanting-1.21.1-1.6.4.jar", "aff9837f45c1c981d47a9e60b780c37a151ef881937faf5f72092895104c8bbb"),
    "goety": ("downloads/candidates/goety-3.2.3.jar", "aac7ab93f540d0c2994e90abdda9da71c652d110adae527bccfb7ea61142cb79"),
}
EXCLUDED = {"type": "neoforge:not", "value": ["goety_apotheosis:dark_wand"]}
require = IO["require"]


def check_documents(paths, folder):
    audit = json.loads((ROOT / "reference/audits/packaged-data-overlap-0.1.0-dev.integrated.205.json").read_bytes())
    review = {
        row["resource"].removeprefix(PREFIX): {owner["owner"]: owner["sha256"] for owner in row["owners"]}
        for row in audit["review"] if row["resource"].startswith(PREFIX)
    }
    results = list(folder.rglob("*.json"))
    require({path.relative_to(folder).as_posix() for path in results} == set(review) and len(results) == 21,
            "Input must be the 21 reviewed merged gem definitions")
    with ZipFile(paths["apotheosis"]) as apoth, ZipFile(paths["goety"]) as goety:
        for path in results:
            name = path.relative_to(folder).as_posix()
            raw_apoth, raw_goety = (archive.read(PREFIX + name) for archive in (apoth, goety))
            require(review[name] == {Path(archive.filename).name: sha256(raw).hexdigest()
                                     for archive, raw in ((apoth, raw_apoth), (goety, raw_goety))},
                    f"Original collision differs for {name}")
            original, compat = (json.loads(raw) for raw in (raw_apoth, raw_goety))
            merged = json.loads(path.read_bytes())
            expected = deepcopy(original)
            if name == "the_end/endersurge.json":
                category = expected["bonuses"][0]["gem_class"]
                require(category == {"key": "anything", "types": {"type": "neoforge:any"}},
                        "Stock Endersurge class changed")
                new_category = merged["bonuses"][0]["gem_class"]
                require(new_category == {"key": "anything_except_dark_wand", "types": EXCLUDED},
                        "Endersurge must use the future-compatible native complement")
                category.update(new_category)
            wand, = [entry for entry in compat["bonuses"]
                     if entry.get("gem_class", {}) == {"key": "dark_wand", "types": ["goety_apotheosis:dark_wand"]}]
            expected["bonuses"].append(wand)
            require(merged == expected, f"Unexpected gameplay or condition change in {name}")
    print("PASS exact Integrated.205 source/member hashes, preserved original values/conditions, and 21 wand additions", flush=True)


def run_native(work, paths, folder):
    local = IO["classpath"](work)
    transformer = EXPERIMENTS / "knightmetal-sword-refit/DetachedTextColorTransform.java"
    IO["check"](transformer, "505fd1a5fa5bd8c10d39fa68a453dde5e6bb99701195cfa4ff45626dbbe3eeb7")
    engine = IO["LIBRARIES"] / "net/neoforged/accesstransformers/10.0.1/accesstransformers-10.0.1.jar"
    IO["check"](engine, "89fb0dc3d68f8a5961f309ee110dad7d2c1094ba204595602b71e02e104838a1")
    with ZipFile(paths["placebo"]) as provider:
        transforms = provider.read("META-INF/accesstransformer.cfg")
    config = work / "placebo-at.cfg"
    config.write_bytes(transforms)
    transformed = work / "classes"
    game = next(Path(path) for path in local.split(os.pathsep) if path.endswith("-srg.jar"))
    classpath = os.pathsep.join((local, engine.as_posix(), *(path.as_posix() for path in paths.values())))
    transform = work / "transform.args"
    transform.write_text(f'-Xmx128m --class-path "{classpath}" "{transformer.as_posix()}" "{game.as_posix()}" '
                         f'"{config.as_posix()}" "{transformed.as_posix()}"\n', encoding="utf-8")
    IO["invoke"]("java", "@" + str(transform), cwd=work)
    args = work / "fixture.args"
    args.write_text(f'-Xmx256m\n--class-path "{transformed.as_posix()}{os.pathsep}{classpath}"\n'
                    f'"{(HERE / "NativeGemMergeFixture.java").as_posix()}"\n"{folder.as_posix()}"\n', encoding="utf-8")
    output = IO["invoke"]("java", "@" + str(args), cwd=work)
    require("PASS native Gem.CODEC decoded 21 merged gems" in output, output)
    print(output.strip(), flush=True)


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument("merged_gems", type=Path, nargs="?", default=DEFAULT)
    folder = args.parse_args().merged_gems.resolve(strict=True)
    require(folder.is_relative_to(ROOT), "Use an isolated project workspace payload")
    paths = {key: ROOT / path for key, (path, _) in PINS.items()}
    for key, path in paths.items():
        IO["check"](path, PINS[key][1])
    check_documents(paths, folder)
    with TemporaryDirectory(dir=HERE, prefix="gem-fixture-") as directory:
        run_native(Path(directory), paths, folder)


if __name__ == "__main__":
    main()
