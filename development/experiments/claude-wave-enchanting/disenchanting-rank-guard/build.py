"""Compile the Dis-Enchanting rank guard against the exact Integrated.205 providers.

The two project providers are read from the Integrated.205 server archive itself and
checked by SHA-256, so the build binds to what that package actually ships. Minecraft,
NeoForge and the loader classpath come from the existing Integrated.21 profile, which
carries the same NeoForge 21.1.266 and Minecraft 1.21.1 libraries.
"""

import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[3]
sys.path.insert(0, str(ROOT / "development/tools"))

from build_release import sha256, write_zip
from smoke_server import JAVA, LOADER_ARGS


PROFILE = ROOT / "testing/release-server-0.1.0-dev.integrated.21"
LIBRARIES = PROFILE / "libraries"
PACKAGE = ROOT / "testing/packaged-candidates/0.1.0-dev.integrated.205/ATM10-Expanded-Server.zip"
PACKAGE_SHA256 = "ba953289d315d19d580bf2c5c9397b482a3c28959f65cdd8b42208312dadd4f4"
BUILD = ROOT / "testing/claude-wave-enchanting/disenchanting-rank-guard-build"
OUTPUT = BUILD / "atmx-disenchanting-rank-guard-0.1.0.jar"
PACKAGED = {
    "overlay/mods/atmx-exceptional-industrial-enchanting-0.2.1.jar":
        "a5b378800aa2d40b71921fa5670ff5da6724f4fceedf0677c3e4bd56c98a63f3",
    "overlay/mods/atm10-progressive-anvils-0.1.0.jar":
        "bad4dd87248e85b38ad7f8263e740a023038722bbaf2495ee9061e2a196018a1",
}
PINNED = {
    PROFILE / "mods/disenchanting_table-merged-1.21.1-5.0.2.jar":
        "bdb4f294f968b0e5bb75fe4b9bfe65563add01da2e34df81ba6c65fb7e77dc9c",
    LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar":
        "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-server.jar":
        "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar":
        "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
}
MIXINS = "atmxdisenchantguard.mixins.json"


def packaged_providers(directory):
    if sha256(PACKAGE) != PACKAGE_SHA256:
        raise ValueError("Unexpected Integrated.205 server archive")
    providers = []
    with ZipFile(PACKAGE) as package:
        for name, expected in PACKAGED.items():
            target = directory / Path(name).name
            target.write_bytes(package.read(name))
            if sha256(target) != expected:
                raise ValueError(f"Unexpected packaged provider: {name}")
            providers.append(target)
    return providers


def main():
    if BUILD.resolve() != BUILD or PROFILE.resolve(strict=True) != PROFILE:
        raise ValueError("Use unlinked project build and runtime paths")
    for jar, expected in PINNED.items():
        if sha256(jar) != expected:
            raise ValueError(f"Unexpected compile dependency: {jar.name}")

    flag = "-DlegacyClassPath="
    paths = next(line.removeprefix(flag) for line in
                 (PROFILE / LOADER_ARGS).read_text(encoding="utf-8").splitlines() if line.startswith(flag))
    libraries = [(PROFILE / path).resolve(strict=True) for path in paths.split(os.pathsep)]
    if any(not jar.is_relative_to(LIBRARIES) or jar.suffix != ".jar" for jar in libraries):
        raise ValueError("Unexpected prepared classpath entry")

    BUILD.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="classes-", dir=BUILD) as temporary:
        scratch = Path(temporary).resolve()
        if scratch.parent != BUILD:
            raise ValueError("Unexpected compiler scratch location")
        providers = packaged_providers(scratch)
        classes = scratch / "classes"
        classes.mkdir()
        sources = "\n".join(f'"{path.as_posix()}"' for path in sorted(SOURCE.glob("*.java")))
        classpath = os.pathsep.join(jar.as_posix() for jar in [*providers, *PINNED, *libraries])
        args = scratch / "javac.args"
        args.write_text(
            f'--release 21\n-proc:none\n-encoding UTF-8\n-d "{classes.as_posix()}"\n'
            f'-classpath "{classpath}"\n{sources}\n', encoding="utf-8",
        )
        subprocess.run([JAVA.with_name("javac.exe"), f"@{args}"], cwd=scratch, check=True, timeout=120)
        files = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
        files["META-INF/neoforge.mods.toml"] = (SOURCE / "neoforge.mods.toml").read_bytes()
        files[MIXINS] = (SOURCE / MIXINS).read_bytes()
        candidate = scratch / OUTPUT.name
        write_zip(candidate, files)
        digest = sha256(candidate)
        if not OUTPUT.exists():
            candidate.replace(OUTPUT)
        elif not OUTPUT.is_file() or sha256(OUTPUT) != digest:
            raise ValueError("Preserve the different existing versioned companion")
    print(f"{OUTPUT} SHA-256 {digest}")


if __name__ == "__main__":
    main()
