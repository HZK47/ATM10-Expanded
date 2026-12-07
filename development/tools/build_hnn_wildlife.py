"""Compile the HNN wildlife discovery check against exact installed versions."""
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from smoke_server import JAVA, ROOT
from stage_server import sha256

RUNTIME = ROOT / "server/runtime"
SOURCE = ROOT / "development/experiments/hnn-wildlife"
BUILD = ROOT / "testing/mod-builds/hnn-wildlife"
ARTIFACT = BUILD / "atm10-hnn-wildlife-0.1.0.jar"
HNN = "HostileNeuralNetworks-1.21.1-6.5.1.jar"


def main():
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    hnn = RUNTIME / "mods" / HNN
    expected = next(row["sha256"] for row in lock["baseline_server_jars"] if Path(row["path"]).name == HNN)
    if (lock["minecraft"], lock["neoforge"]) != ("1.21.1", "21.1.266") or sha256(hnn) != expected:
        raise ValueError("Expected locked Minecraft, NeoForge and HNN")
    if BUILD.resolve() != BUILD:
        raise ValueError("Compiler output must remain in the workspace")
    BUILD.mkdir(parents=True, exist_ok=True)
    libraries = RUNTIME / "libraries"
    loader = libraries / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-server.jar"
    paths = (loader, hnn, *sorted(set(libraries.rglob("*.jar")) - {loader}))
    classpath = ";".join(path.as_posix() for path in paths)
    with TemporaryDirectory(prefix="classes-", dir=BUILD) as temp:
        classes = Path(temp)
        args = BUILD / "javac.args"
        source = SOURCE / "WildlifeAttunement.java"
        args.write_text(f'--release 21\n-proc:none\n-encoding UTF-8\n-d\n"{classes.as_posix()}"\n'
                        f'-cp\n"{classpath}"\n"{source.as_posix()}"\n', encoding="utf-8")
        subprocess.run([JAVA.with_name("javac.exe"), f"@{args}"], check=True)
        output = classes / ARTIFACT.name
        with ZipFile(output, "x") as jar:
            for path in sorted(classes.rglob("*.class")):
                jar.writestr(ZipInfo(path.relative_to(classes).as_posix()), path.read_bytes(), compress_type=ZIP_DEFLATED)
            jar.writestr(ZipInfo("META-INF/neoforge.mods.toml"), (SOURCE / "neoforge.mods.toml").read_bytes(),
                         compress_type=ZIP_DEFLATED)
        with ZipFile(output) as jar:
            if jar.testzip() is not None:
                raise ValueError("The isolated JAR failed CRC verification")
        output.replace(ARTIFACT)
    print(f"{ARTIFACT.name} SHA-256 {sha256(ARTIFACT)}")


if __name__ == "__main__":
    main()