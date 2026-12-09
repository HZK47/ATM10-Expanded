"""Build the XP-01 MGU Sink Tank whole-lot settlement companion against the exact Integrated.205 pair.

Offline only: pins inputs, verifies native bytecode, compiles, runs a detached FluidTank fixture and writes the JAR
and receipt under testing/claude-wave-mob-industry/mgu-sink-tank-settlement.
"""
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[3]
NATIVE = run_path(str(ROOT / "development/experiments/hnn-natural-warden-mastery/build.py"))
BASE, REFERENCE = NATIVE["BASE"], NATIVE["REFERENCE"]
BUILD = ROOT / "testing/claude-wave-mob-industry/mgu-sink-tank-settlement"
OUTPUT = BUILD / "atmx-mgu-sink-tank-settlement-0.1.0.jar"
MIXINS = "atmxsinktank.mixins.json"
FIXTURE = "dev.atmx.sinktank.SinkTankFixture"
RELEASE = "0.1.0-dev.integrated.205"
PAIR = ROOT / "testing/packaged-candidates" / RELEASE
ARCHIVES = {
    "ATM10-Expanded-Client.zip": "e4a7e19b1822c54b9524439bb92ec5a14a530c43e313f8428c9f2058e3e2cce5",
    "ATM10-Expanded-Server.zip": "ba953289d315d19d580bf2c5c9397b482a3c28959f65cdd8b42208312dadd4f4",
}
LOCK = "3b70c3e6aa445e9bf36bae5021a4a062ae75b8eab17bdefa379e1869f5cccd90"
MGU = "mob_grinding_utils-1.1.10+mc1.21.1.jar"
MGU_SHA = "9781e7a5cffc53a9b2879160aef0d39a7e416d7f4b5805240ca03eaff5f4ed06"
MGU_PATH = ROOT / "testing/release-server-0.1.0-dev.integrated.21/mods" / MGU
SINK = "mob_grinding_utils.tile.TileEntitySinkTank"
# Fixture-only: vanilla data assets (language file) needed by Bootstrap. Never packaged.
EXTRA = ROOT / "testing/release-server-0.1.0-dev.integrated.21/libraries/net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-extra.jar"
EXTRA_SHA = "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd"


def digest(raw):
    return sha256(raw).hexdigest()


def require(flag, message):
    if not flag:
        raise ValueError(message)


def exact_inputs():
    for name, pin in ARCHIVES.items():
        with (PAIR / name).open("rb") as stream:
            require(file_digest(stream, "sha256").hexdigest() == pin, "Changed exact Integrated.205 " + name)
    prefix = "overrides/atm10-expanded/"
    with ZipFile(PAIR / "ATM10-Expanded-Server.zip") as server, ZipFile(PAIR / "ATM10-Expanded-Client.zip") as client:
        raw = server.read("release-lock.json")
        lock = json.loads(raw)
        require(digest(raw) == LOCK and raw == client.read(prefix + "release-lock.json")
                and (lock["version"], lock["minecraft"], lock["neoforge"]) == (RELEASE, "1.21.1", "21.1.266"),
                "Changed exact Integrated.205 release lock")
        require(BASE["OLD"]["locked_jars"](lock).get(MGU) == MGU_SHA, "Changed selected Mob Grinding Utils")
        jars = [name for name in server.namelist() if name.startswith("overlay/mods/") and name.endswith(".jar")]
        require(not any(name.endswith(OUTPUT.name) for name in jars), "This companion is already packaged")
        # No packaged companion may already patch the Sink Tank (checked on decompressed class bytes).
        for name in jars:
            with ZipFile(__import__("io").BytesIO(server.read(name))) as jar:
                require(not any(b"TileEntitySinkTank" in jar.read(member) for member in jar.namelist()
                                if member.endswith(".class")), "Another companion targets the Sink Tank: " + name)
    return BASE["pin"](MGU_PATH, MGU_SHA)


def verify_native(entries):
    cp = os.pathsep.join(str(path) for path in entries)
    javap, body, ordered = (REFERENCE[name] for name in ("javap", "body", "ordered"))
    sink = javap(cp, SINK)
    capture = body(sink, "public boolean captureDroppedXP(")
    ordered(capture, "Method getPlayerXP", "FluidTank.getFluidAmount", "FluidTank.getCapacity",
            "ModBlocks.FLUID_XP", "bipush        20", "FluidAction.EXECUTE", "FluidTank.fill", "pop",
            "iconst_m1", "Method addPlayerXP")
    require(capture.count("FluidTank.fill:") == 1 and capture.count("Method addPlayerXP:") == 1
            and "FluidAction.SIMULATE" not in capture, "The native one-lot Sink Tank capture changed")
    tank = javap(cp, "mob_grinding_utils.tile.TileEntityTank")
    require("sipush        32000" in tank and 'FluidTank."<init>":(I)V' in tank,
            "The native unvalidated 32,000 mB tank changed")
    return {"captureDroppedXP": "one 20 mB EXECUTE fill with popped result, then addPlayerXP(player, -1)",
            "tank": "new FluidTank(32000) without a fluid validator"}


def main():
    BUILD.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="sinktank-", dir=BUILD) as folder:
        work = Path(folder)
        mgu = exact_inputs()
        base = BASE["classpath"](work)
        extras = work / NATIVE["MIXIN_EXTRAS"]
        with ZipFile(next(path for path in base if path.name == "neoforge-21.1.266-universal.jar")) as jar:
            raw = jar.read("META-INF/jarjar/" + extras.name)
        require(digest(raw) == NATIVE["MIXIN_EXTRAS_SHA"], "Native embedded MixinExtras changed")
        extras.write_bytes(raw)
        entries = (mgu, extras, *base)
        native = verify_native(entries)
        classes = BASE["compile_sources"](work, entries, sorted(SOURCE.glob("*.java")))
        cp = os.pathsep.join(str(path) for path in (classes, *entries, BASE["pin"](EXTRA, EXTRA_SHA)))
        fixture = subprocess.run([BASE["JAVA"], "-classpath", cp, FIXTURE], cwd=work,
                                 capture_output=True, text=True, timeout=120)
        require(fixture.returncode == 0 and "PASS" in fixture.stdout, fixture.stdout + "\n" + fixture.stderr)
        files = {path.relative_to(classes).as_posix(): path.read_bytes() for path in sorted(classes.rglob("*.class"))
                 if not path.name.startswith("SinkTankFixture")}
        files["META-INF/neoforge.mods.toml"] = (SOURCE / "neoforge.mods.toml").read_bytes()
        files[MIXINS] = (SOURCE / MIXINS).read_bytes()
        candidate = work / OUTPUT.name
        BASE["OLD"]["write_zip"](candidate, files)
        checksum = digest(candidate.read_bytes())
        require(not OUTPUT.exists() or digest(OUTPUT.read_bytes()) == checksum,
                "A different existing artifact is preserved; bump the version instead")
        if not OUTPUT.exists():
            candidate.replace(OUTPUT)
        pass_line = next(line for line in fixture.stdout.splitlines() if line.startswith("PASS"))
        evidence = {
            "release": RELEASE, "paired_archive_sha256": ARCHIVES, "paired_lock_sha256": LOCK,
            "provider": MGU, "provider_sha256": MGU_SHA, "native_checks": native,
            "source_sha256": {path.name: digest(path.read_bytes()) for path in sorted(SOURCE.iterdir()) if path.is_file()},
            "jar_members": sorted(files), "artifact": OUTPUT.name, "artifact_sha256": checksum,
            "fixture": pass_line, "minecraft_launched": False, "mixin_applied_in_game": False,
        }
        (BUILD / "verification.json").write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n",
                                                 encoding="utf-8", newline="\n")
    print(f"{OUTPUT} SHA-256 {checksum}")
    print(pass_line)


if __name__ == "__main__":
    main()
