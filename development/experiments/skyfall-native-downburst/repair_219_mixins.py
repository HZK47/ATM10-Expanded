"""Repair the boot-verified Mixin configuration and selector defects without touching upstream JARs."""

from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_candidate import encode_json, hash_bytes, load_plan
from build_release import sha256, write_zip

PARENT = "integrated-development-candidate-219-2"
PLAN = "integrated-development-candidate-219-3"
RUNTIME = ROOT / "testing/server-0.1.0-dev.integrated.219.2"
OUTPUT = ROOT / "testing/integrated-219-3-adapters"
EXTRAS_SHA = "f0c3e3c1ad835b80e70cb3f78359b71f107f74689523b4fb391f160ee487cfbf"


def require_mixinextras(entries, name, mixin):
    config = json.loads(entries[name])
    assert mixin in config["mixins"] and "mixinextras" not in config
    config["mixinextras"] = {"minVersion": "0.5.5"}
    entries[name] = encode_json(config)


def patch_skyfall(entries, parent):
    source = (HERE.parent / "skyfall-claim-safe-adapter/SkyfallUpdraftMixin.java").read_text(encoding="utf-8")
    replacements = {
        "import net.minecraft.server.level.ServerPlayer;\n": "",
        "import dev.atmx.skyfallclaims.SkyfallUpdraft;":
            "import dev.atmx.skyfallclaims.SkyfallUpdraft;\nimport dev.atmx.skyfallclaims.SkyfallDownburst;",
        "enchantment.equals(DOWNBURST_KEY) || enchantment.equals(ECLIPSE_KEY)":
            "enchantment.equals(ECLIPSE_KEY) || enchantment.equals(DOWNBURST_KEY) && !SkyfallDownburst.armed()",
        "Lnet/minecraft/server/level/ServerPlayer;isFallFlying()Z":
            "Lnet/minecraft/world/entity/player/Player;isFallFlying()Z",
        "atmx$recheckGlidePosition(ServerPlayer player": "atmx$recheckGlidePosition(Player player",
    }
    for old, new in replacements.items():
        assert source.count(old) == 1
        source = source.replace(old, new)

    java = Path(shutil.which("javac") or "")
    libraries = RUNTIME / "libraries"
    selected = [
        next(libraries.glob("net/neoforged/neoforge/*/*-universal.jar")),
        next(libraries.glob("net/neoforged/neoforge/*/*-server.jar")),
        next(libraries.glob("net/minecraft/server/*/*-srg.jar")),
        next(libraries.glob("net/fabricmc/sponge-mixin/*/*.jar")),
    ]
    args_path = RUNTIME / "libraries/net/neoforged/neoforge/21.1.266/win_args.txt"
    prefix = "-DlegacyClassPath="
    paths = next(line.removeprefix(prefix) for line in args_path.read_text(encoding="utf-8").splitlines()
                 if line.startswith(prefix))
    legacy = [(RUNTIME / relative).resolve(strict=True) for relative in paths.split(os.pathsep)]
    assert all(path.is_relative_to(libraries) for path in legacy)
    skyfall = RUNTIME / "mods/sky_fall-1.0.5.jar"
    with ZipFile(selected[0]) as archive:
        data = archive.read("META-INF/jarjar/mixinextras-neoforge-0.5.5.jar")
    assert hashlib.sha256(data).hexdigest() == EXTRAS_SHA
    with TemporaryDirectory(prefix="skyfall-glide-", dir=OUTPUT) as temp:
        work = Path(temp)
        extras = work / "mixinextras.jar"
        extras.write_bytes(data)
        java_source = work / "SkyfallUpdraftMixin.java"
        java_source.write_text(source, encoding="utf-8", newline="\n")
        cp = os.pathsep.join(str(path) for path in [*selected, *legacy, extras, parent, skyfall])
        args = work / "javac.args"
        args.write_text(f'--release 21\n-proc:none\n-encoding UTF-8\n-d "{work.as_posix()}"\n-cp "{cp.replace(chr(92), "/")}"\n"{java_source.as_posix()}"\n', encoding="utf-8")
        subprocess.run([str(java), "@" + str(args)], check=True, timeout=60)
        name = "dev/atmx/skyfallclaims/mixin/SkyfallUpdraftMixin.class"
        entries[name] = (work / name).read_bytes()


def main():
    loaded = load_plan(PARENT)
    replacements = {}
    OUTPUT.mkdir(exist_ok=True)
    for component, mod_id in (("laserio-energy-ingress", "atmxlaserfe"),
                              ("skyfall-claim-safe-adapter", "atmxskyfallclaims"),
                              ("finite-source-reservoir", "atmxpaidsource")):
        before = loaded["components"][component]
        after = deepcopy(before)
        row = next(item for item in after["compiled"] if item["mod_id"] == mod_id)
        source = ROOT / row["path"]
        assert sha256(source) == row["sha256"]
        with ZipFile(source) as archive:
            entries = {name: archive.read(name) for name in archive.namelist() if not name.endswith("/")}
        if mod_id == "atmxlaserfe":
            require_mixinextras(entries, "atmxlaserfe.mixins.json", "LaserPercentageLimitMixin")
        elif mod_id == "atmxpaidsource":
            require_mixinextras(entries, "atmxpaidsource.mixins.json", "SourceUtilPaymentMixin")
        else:
            patch_skyfall(entries, source)
        target = OUTPUT / source.name
        with TemporaryDirectory(dir=OUTPUT) as temp:
            candidate = Path(temp) / target.name
            write_zip(candidate, entries)
            if target.exists():
                assert sha256(candidate) == sha256(target)
            else:
                candidate.rename(target)
        row.update(path=target.relative_to(ROOT).as_posix(), sha256=sha256(target))
        replacements[component] = {"previous_sha256": hash_bytes(encode_json(before)), "definition": after}

    plan = {"name": "ATM10 Expanded Integrated.219.3", "parent": loaded["parent"],
            "plans": [PARENT], "component_replacements": replacements}
    destination = ROOT / "development/packaging/candidates" / (PLAN + ".json")
    data = json.dumps(plan, indent=2) + "\n"
    if destination.exists():
        assert destination.read_text(encoding="utf-8") == data
    else:
        with destination.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(data)


if __name__ == "__main__":
    main()
