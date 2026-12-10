"""Build the optional dedicated personal Schematic Table review without a game launch."""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))

from build_release import sha256, write_zip
from smoke_server import JAVA, LOADER_ARGS

PROFILE = ROOT / "testing/server-0.1.0-dev.integrated.219"
LIBRARIES = PROFILE / "libraries"
BUILD = ROOT / "testing/construction-personal-upload-build"
OUTPUT = BUILD / "atmx-personal-schematic-review-0.1.2.jar"
CREATE = ROOT / "downloads/ServerFiles-8.6/mods/create-1.21.1-6.0.10.jar"
PONDER_NAME = "ponder-neoforge-1.0.82+mc1.21.1.jar"
PONDER_SHA256 = "0cf4611ad853042b689ac386184c5bbe02950efcffddb49e5f604e82baddb0dc"
PINNED = {
    CREATE: "ef87fe5709f1ba1f5b8bb20a2925b5afb4669e178fd6d8bf10c167759eefe37a",
    PROFILE / "mods/ftb-chunks-neoforge-2101.1.24.jar":
        "4fd569936a0dc966e114d92d98277baec6c9b8337b215a30648b63f9cb860a1f",
    PROFILE / "mods/ftb-library-neoforge-2101.1.39.jar":
        "ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95",
    PROFILE / "mods/ftb-teams-neoforge-2101.1.12.jar":
        "b3f33436070b7ae4a706280561f1d2f1d1eb1a089cb13ec9851e99646165aed2",
    LIBRARIES / "net/fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/sponge-mixin-0.16.4+mixin.0.8.7.jar":
        "921a2ca066d82d15d2939efd5eb22754e308db74b1e4277130a76625c3638dfd",
    LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-server.jar":
        "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar":
        "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar":
        "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
}


def main():
    if BUILD.resolve() != BUILD or OUTPUT.resolve() != OUTPUT:
        raise ValueError("Use the unlinked local build paths")
    for jar, expected in PINNED.items():
        if sha256(jar) != expected:
            raise ValueError(f"Unexpected compile dependency: {jar.name}")
    classpath_prefix = "-DlegacyClassPath="
    legacy = next(line.removeprefix(classpath_prefix)
                  for line in (PROFILE / LOADER_ARGS).read_text(encoding="utf-8").splitlines()
                  if line.startswith(classpath_prefix))
    libraries = [(PROFILE / path).resolve(strict=True) for path in legacy.split(os.pathsep)]
    if any(not jar.is_relative_to(LIBRARIES) or jar.suffix != ".jar" for jar in libraries):
        raise ValueError("Unexpected prepared runtime layout")
    marker_api = LIBRARIES / "net/neoforged/mergetool/2.0.0/mergetool-2.0.0-api.jar"
    BUILD.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="compiler-", dir=BUILD) as temporary:
        scratch = Path(temporary)
        ponder = scratch / PONDER_NAME
        with ZipFile(CREATE) as create:
            ponder.write_bytes(create.read(f"META-INF/jarjar/{PONDER_NAME}"))
        if sha256(ponder) != PONDER_SHA256:
            raise ValueError("Unexpected embedded Ponder API")
        classes = scratch / "classes"
        classes.mkdir()
        args = scratch / "javac.args"
        classpath = os.pathsep.join(jar.as_posix() for jar in [*PINNED, *libraries, marker_api, ponder])
        inputs = "\n".join(f'"{path.as_posix()}"' for path in sorted(SOURCE.glob("*.java")))
        args.write_text(f'--release 21\n-proc:none\n-encoding UTF-8\n-d "{classes.as_posix()}"\n'
                        f'-classpath "{classpath}"\n{inputs}\n', encoding="utf-8")
        subprocess.run([JAVA.with_name("javac.exe"), f"@{args}"], cwd=scratch, check=True, timeout=60)

        entries = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
        entries["META-INF/neoforge.mods.toml"] = (SOURCE / "neoforge.mods.toml").read_bytes()
        config = "atmxpersonalschematicreview.mixins.json"
        entries[config] = (SOURCE / config).read_bytes()
        archive = scratch / OUTPUT.name
        write_zip(archive, entries)
        digest = sha256(archive)
        try:
            archive.rename(OUTPUT)
        except FileExistsError:
            if not OUTPUT.is_file() or sha256(OUTPUT) != digest:
                raise ValueError("The existing versioned artifact has different bytes") from None
    print(f"{OUTPUT} SHA-256 {digest}")


if __name__ == "__main__":
    main()
