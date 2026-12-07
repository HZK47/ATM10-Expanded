"""Build the isolated chunk activity module against the locked installed server."""
import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from smoke_server import JAVA, ROOT

EXPERIMENT = ROOT / "development/experiments/chunk-activity"
INSTANCE = ROOT / "server/runtime"
BUILD = ROOT / "testing/chunk-activity-native-integration"
ARTIFACT = BUILD / "atm10-native-lease-experiment-0.11.0.jar"


def main():
    lock = json.loads((INSTANCE / "release-lock.json").read_text(encoding="utf-8"))
    if (lock["minecraft"], lock["neoforge"]) != ("1.21.1", "21.1.266"):
        raise ValueError("Use the verified 1.21.1 and 21.1.266 server runtime")
    libraries = INSTANCE / "libraries"
    loader = libraries / "net/neoforged/neoforge/21.1.266"
    request_jars = ("Mekanism-1.21.1-10.7.19.85.jar", "ftb-chunks-neoforge-2101.1.24.jar",
                    "ftb-teams-neoforge-2101.1.12.jar", "ftb-library-neoforge-2101.1.39.jar")
    locked = {Path(entry["path"]).name: entry["sha256"] for entry in lock["baseline_server_jars"]}
    mod_jars = [INSTANCE / "mods" / jar for jar in request_jars]
    if any(hashlib.sha256(jar.read_bytes()).hexdigest() != locked[jar.name] for jar in mod_jars):
        raise ValueError("An installed activity dependency differs from the lock")
    first = [
        loader / "neoforge-21.1.266-server.jar",
        libraries / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar",
        loader / "neoforge-21.1.266-universal.jar",
        *mod_jars,
    ]
    if not all(path.is_file() for path in first):
        raise FileNotFoundError("Load the exact installed server libraries before compiling")
    build = BUILD.resolve()
    if build != BUILD or build.parent != ROOT / "testing":
        raise ValueError("Compile only in the project testing directory")
    build.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="classes-", dir=build) as temp:
        classes = Path(temp).resolve()
        if classes.parent != build:
            raise ValueError("Compiler scratch directory escaped the build path")
        classpath = ";".join(path.as_posix() for path in [*first, *sorted(set(libraries.rglob("*.jar")) - set(first))])
        sources = [*sorted((EXPERIMENT / "src").glob("*.java")), *sorted((EXPERIMENT / "native").glob("*.java"))]
        args = build / "javac.args"
        quoted = "\n".join(f'"{path.as_posix()}"' for path in sources)
        args.write_text(f'--release 21\n-proc:none\n-encoding UTF-8\n-d\n"{classes.as_posix()}"\n'
                        f'-cp\n"{classpath}"\n{quoted}\n', encoding="utf-8", newline="\n")
        subprocess.run([JAVA.with_name("javac.exe"), f"@{args}"], check=True)
        with ZipFile(ARTIFACT, "w", compression=ZIP_DEFLATED) as jar:
            for entry in sorted(classes.rglob("*.class")):
                jar.write(entry, entry.relative_to(classes).as_posix())
            jar.write(EXPERIMENT / "native/neoforge.mods.toml", "META-INF/neoforge.mods.toml")
            jar.write(EXPERIMENT / "native/atmxactivitylease.mixins.json", "atmxactivitylease.mixins.json")
    with ZipFile(ARTIFACT) as jar:
        if jar.testzip() is not None:
            raise ValueError("The experimental JAR failed CRC verification")
    print(f"Compiled {ARTIFACT.name} with SHA-256 {hashlib.sha256(ARTIFACT.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
