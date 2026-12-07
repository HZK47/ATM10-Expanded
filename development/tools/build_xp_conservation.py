"""Build the exact-version XP conservation experiments."""
import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from smoke_server import JAVA, ROOT
from stage_server import sha256

RUNTIME = ROOT / "server/runtime"
SOURCE = ROOT / "development/experiments/xp-conservation"
BUILD = ROOT / "testing/xp-conservation"
ARTIFACT = BUILD / "atm10-xp-conservation-0.1.0.jar"
ROUTER_ARTIFACT = BUILD / "atm10-xp-conservation-0.2.0.jar"
HOPPER_ARTIFACT = BUILD / "atm10-xp-conservation-0.4.0.jar"
ROUTER_MODS = {"modularrouters": ("modular-routers-13.2.7+mc1.21.1.jar", "13.2.7"),
               "sophisticatedcore": ("sophisticatedcore-1.21.1-1.5.35.2473.jar", "1.5.35")}
HOPPER_MOD = ("mob_grinding_utils-1.1.10+mc1.21.1.jar", "1.1.10+mc1.21.1")
CLUMPS_MOD = ("Clumps-neoforge-1.21.1-19.0.0.1.jar", "19.0.0.1")
ENDER_IO = "enderio-8.2.13-beta.jar"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--router-ratios", action="store_true", help="Build the additional pinned router correction")
    parser.add_argument("--hopper-transfer", action="store_true", help="Add the pinned hopper correction to the router build")
    args = parser.parse_args()
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    expected = {Path(entry["path"]).name: entry["sha256"] for entry in lock["baseline_server_jars"]}
    required = [ENDER_IO]
    sources = [SOURCE / "XPObeliskMixin.java"]
    metadata = (SOURCE / "neoforge.mods.toml").read_text(encoding="utf-8")
    mixins = json.loads((SOURCE / "atmxpconservation.mixins.json").read_text(encoding="utf-8"))
    artifact = ARTIFACT
    dependencies = {}
    if args.router_ratios or args.hopper_transfer:
        artifact = ROUTER_ARTIFACT
        dependencies.update(ROUTER_MODS)
        sources.append(SOURCE / "XPVacuumRatioMixin.java")
        mixins["mixins"].append("XPVacuumRatioMixin")
    if args.hopper_transfer:
        artifact = HOPPER_ARTIFACT
        dependencies.update(mob_grinding_utils=HOPPER_MOD, clumps=CLUMPS_MOD)
        sources.append(SOURCE / "XPAbsorptionHopperMixin.java")
        mixins["mixins"].append("XPAbsorptionHopperMixin")
    if dependencies:
        metadata = metadata.replace('version="0.1.0"', f'version="{artifact.stem.rsplit("-", 1)[1]}"', 1)
    for modid, (name, version) in dependencies.items():
        required.append(name)
        metadata += ('\n[[dependencies.atmxpconservation]]\n'
                     f'modId="{modid}"\ntype="required"\nversionRange="[{version}]"\n'
                     'ordering="AFTER"\nside="BOTH"\n')
    pinned = [RUNTIME / "mods" / name for name in required]
    if (lock["minecraft"], lock["neoforge"]) != ("1.21.1", "21.1.266") or any(
        sha256(path) != expected[path.name] for path in pinned
    ):
        raise ValueError("Expected the exact locked Minecraft, NeoForge and XP dependencies")
    if BUILD.resolve() != BUILD:
        raise ValueError("Compiler output must remain in the workspace testing directory")
    BUILD.mkdir(exist_ok=True)
    libraries = RUNTIME / "libraries"
    loader = libraries / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-server.jar"
    classpath = ";".join(path.as_posix() for path in (
        loader, *pinned, *sorted(set(libraries.rglob("*.jar")) - {loader})
    ))
    with TemporaryDirectory(prefix="classes-", dir=BUILD) as work_dir:
        classes = Path(work_dir).resolve(strict=True)
        if classes.parent != BUILD:
            raise ValueError("Compiler work directory must stay under the XP test build")
        javac_args = BUILD / f"javac-{artifact.stem}.args"
        source_args = "\n".join(f'"{source.as_posix()}"' for source in sources)
        javac_args.write_text(f'--release 21\n-proc:none\n-encoding UTF-8\n-d\n"{classes.as_posix()}"\n'
                              f'-cp\n"{classpath}"\n{source_args}\n', encoding="utf-8")
        subprocess.run([JAVA.with_name("javac.exe"), f"@{javac_args}"], check=True)
        config = {
            "META-INF/neoforge.mods.toml": metadata.encode(),
            "atmxpconservation.mixins.json": (json.dumps(mixins, indent=2) + "\n").encode(),
        }
        if artifact == ARTIFACT:
            config = {name: (SOURCE / Path(name).name).read_bytes() for name in config}
        with ZipFile(artifact, "w") as jar:
            for path in sorted(classes.rglob("*.class")):
                jar.writestr(ZipInfo(path.relative_to(classes).as_posix()), path.read_bytes(), compress_type=ZIP_DEFLATED)
            for name, data in config.items():
                jar.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    with ZipFile(artifact) as jar:
        if jar.testzip() is not None:
            raise ValueError("The isolated JAR failed CRC verification")
    print(f"{artifact.name} SHA-256 {sha256(artifact)}")


if __name__ == "__main__":
    main()
