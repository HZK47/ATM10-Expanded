"""Build and verify the dedicated .210 Mobility rail fluid custody successor."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DRAFT = run_path(str(HERE.parent / "claude-wave-machinery/rail-fluid-dock-custody/build.py"))
TOOLS, CREATE, RAILWAYS = (DRAFT[name] for name in ("TOOLS", "CREATE", "RAILWAYS"))
require, file_hash, section, java, run, args, native = (
    DRAFT[name] for name in ("require", "digest", "section", "java", "run", "args", "native")
)
OUT = ROOT / "testing/verify-goety-rail-211/rail-fluid-build"
BASE = DRAFT["BUILD"] / DRAFT["MOD"]
BASE_SHA = "4e718d07c2d27d7d1f0babe398c0ffb22f6601c999149034cfe162a6d4505e39"
BASE_RECEIPT_SHA = "b6184b42cf3d4456bd4cbe47e9c00b99ea84996df7f0806e8285657d69199c68"
VERSION = "0.1.1"
MOD_ID = DRAFT["MOD_ID"]
ARTIFACT = f"atmx-rail-fluid-dock-custody-{VERSION}.jar"
PACKAGE = DRAFT["PACKAGE"]
CLASS = DRAFT["CLASS_ROOT"]
CONFIG, META = DRAFT["CONFIG"], DRAFT["META"]
ARCHIVE = "0.1.0-dev.integrated.210-mobility.1"
ARCHIVE_PINS = {
    "ATM10-Expanded-Client.zip": "7a619820a84ba5541f9f5e23e846d0395f51eac1cf1d7dde9574fc073bf745d6",
    "ATM10-Expanded-Server.zip": "c1db848c6bfccac60600b5a1a46b1135054d1e1661a313e61a4dbc52027f6ab4",
}
LOCK_SHA = "2423356c7042fd5276fadb9294dcfcafb9b133047bc005ad0294971493bf872e"
ENTRY_CHANGES = {META, CLASS + "RailFluidDockBooking.class", CLASS + "LinkedFluidHandler.class"}
FIXTURE = ("PASS exact native fluid handler, live-alias negative control, Survival modes, "
           "native capacity and keepalive, stale and closed views")


def digest(payload):
    return sha256(payload).hexdigest()


def before():
    require(file_hash(BASE) == BASE_SHA and file_hash(BASE.with_name(DRAFT["AUDIT"])) == BASE_RECEIPT_SHA,
            "Exact immutable original companion and receipt")
    evidence = json.loads(BASE.with_name(DRAFT["AUDIT"]).read_text(encoding="utf-8"))
    with ZipFile(BASE) as jar:
        contents = {name: jar.read(name) for name in jar.namelist()}
    require(jar_entries(contents) == evidence["entries"], "Exact original JAR resource and class bytes")
    return contents


def jar_entries(entries):
    return {name: digest(raw) for name, raw in entries.items()}


def exact_package():
    folder = ROOT / "testing/packaged-candidates" / ARCHIVE
    for name, pin in ARCHIVE_PINS.items():
        require(file_hash(folder / name) == pin, f"Exact packaged {name}")
    with ZipFile(folder / "ATM10-Expanded-Server.zip") as server, ZipFile(folder / "ATM10-Expanded-Client.zip") as client:
        raw = server.read("release-lock.json")
        require(digest(raw) == LOCK_SHA and client.read("overrides/atm10-expanded/release-lock.json") == raw,
                "Exact shared Mobility lock")
        lock = json.loads(raw)
        require((lock["version"], lock["minecraft"], lock["neoforge"]) == (ARCHIVE, "1.21.1", "21.1.266"),
                "Exact Mobility game and loader")
        additions = {row["mod_id"]: row for row in lock["additions"]}
        baseline = {row["path"]: row["sha256"] for row in lock["baseline_server_jars"]}
        pins = {"mods/" + CREATE.name: DRAFT["CREATE_PIN"], **DRAFT["FTB"]}
        require(all(baseline.get(name) == pin and file_hash(CREATE.parents[1] / name) == pin
                    for name, pin in pins.items()), "Exact selected native pinned dependencies")
        for mod, path in DRAFT["ADDONS"].items():
            installed = additions[mod]
            require(path.name == installed["filename"] and file_hash(path) == installed["sha256"],
                    "Exact selected addon " + mod)
            pins[mod] = installed["sha256"]
        item = additions["atmxrailitemcustody"]
        member = "overlay/mods/" + item["filename"]
        require(MOD_ID not in additions and item["server"] and not item["client"] and item["release_version"] == "0.1.1"
                and digest(server.read(member)) == item["sha256"] == DRAFT["ITEM_BOOKING_PIN"]
                and "overrides/atm10-expanded/" + member not in client.namelist(), "Exact server-only rail item seam")
        pins["atmxrailitemcustody"] = item["sha256"]

        touches = {}
        for bundle in server.namelist():
            if not bundle.startswith("overlay/mods/") or not bundle.endswith(".jar"):
                continue
            with ZipFile(BytesIO(server.read(bundle))) as provider:
                matches = sorted(name for name in provider.namelist()
                                 if "/mixin/" in name and name.endswith(".class")
                                 and any(symbol in provider.read(name) for symbol in (
                                     b"PortableStorageInterfaceMovement", b"PortableFluidInterfaceBlockEntity")))
                if matches:
                    touches[bundle] = matches
        require(touches == {member: ["dev/atmx/railitemcustody/mixin/RailItemApproachMixin.class"]},
                "Another selected project overlay touches native fluid or shared movement")
    return pins, touches


def check_fuel(work):
    fuel_name = "com.railwayteam.railways.content.fuel.psi.PortableFuelInterfaceBlockEntity"
    fuel = native(RAILWAYS, fuel_name, work)
    handler = native(RAILWAYS, fuel_name + "$InterfaceFluidHandler", work)
    selection = native(RAILWAYS, "com.railwayteam.railways.mixin.MixinMountedStorageManager", work)
    require("extends com.simibubi.create.content.contraptions.actors.psi.PortableStorageInterfaceBlockEntity" in fuel
            and "IContraptionFuel.railways$getFluidFuels:" in fuel and "PortableFluidInterfaceBlockEntity" not in fuel
            and "isInstanceOfFuelTankMountedStorageType:" in selection
            and "canTransfer:" in handler and "getFluidInTank:" in handler,
            "Separate native fuel endpoint/storage family changed")
    return {"mod_id": "railways", "sha256": DRAFT["RAILWAYS_PIN"], "class": fuel_name,
            "separate_fuel_storage": "MixinMountedStorageManager.railways$getFluidFuels",
            "status": "Open separate claim/inspection boundary, no access to ordinary native cargo tanks"}


def normalized_version(contents):
    old = contents[META]
    needle = b'version="0.1.0"'
    require(old.count(needle) == 1, "Exact original version field")
    return old.replace(needle, f'version="{VERSION}"'.encode(), 1)


def disassemble(path, classname, work):
    return run([java.with_name("javap.exe"), "-p", "-c", "-s", "-classpath", path, classname], work)


def verify_artifact(jar, old, entries, work):
    with ZipFile(jar) as raw:
        require(raw.testzip() is None and {name: raw.read(name) for name in raw.namelist()} == entries, "JAR readback")
    require(set(old) == set(entries) and {name for name in old if old[name] != entries[name]} == ENTRY_CHANGES,
            "Only the two changed classes and the version move")
    config = json.loads(entries[CONFIG])
    meta = tomllib.loads(entries[META].decode())
    old_meta = tomllib.loads(old[META].decode())
    old_meta["mods"][0]["version"] = VERSION
    require(meta == old_meta and config["server"] == DRAFT["MIXINS"], "Exact inherited dedicated metadata and mixins")
    booking = native(jar, PACKAGE + "RailFluidDockBooking", work)
    allowed = section(booking, "boolean validBookingMode(net.minecraft.world.level.GameType);")
    authentication = section(booking, "boolean authenticated(net.minecraft.server.level.ServerPlayer, net.minecraft.server.level.ServerLevel);")
    require("GameType.SURVIVAL:" in allowed and "validBookingMode:" in authentication
            and all(token in authentication for token in ("getGameModeForPlayer:", "usesAuthentication:",
                                                           "isAcceptingMessages:", "isSameThread:")),
            "Compiled Survival bound to the inherited live authenticated gate")
    facade = native(jar, PACKAGE + "LinkedFluidHandler", work)
    old_facade = native(BASE, PACKAGE + "LinkedFluidHandler", work)
    reads = section(facade, "FluidStack getFluidInTank(int);")
    require(reads.index("Predicate.test:") < reads.index("IFluidHandler.getFluidInTank:") < reads.index("FluidStack.copy:"),
            "Only the permitted native inspection result is copied")
    for signature in ("int fill(net.neoforged.neoforge.fluids.FluidStack, net.neoforged.neoforge.fluids.capability.IFluidHandler$FluidAction);",
                      "FluidStack drain(net.neoforged.neoforge.fluids.FluidStack, net.neoforged.neoforge.fluids.capability.IFluidHandler$FluidAction);",
                      "FluidStack drain(int, net.neoforged.neoforge.fluids.capability.IFluidHandler$FluidAction);"):
        previous = section(old_facade, signature)
        body = section(facade, signature)
        operations = [" ".join(line.partition("//")[0].strip().split()[1:2])
                      for line in body.splitlines() if line.strip().partition(":")[0].isdigit()]
        original = [" ".join(line.partition("//")[0].strip().split()[1:2])
                    for line in previous.splitlines() if line.strip().partition(":")[0].isdigit()]
        require(original == operations and ("IFluidHandler.fill:" in body or "IFluidHandler.drain:" in body),
                "Transfer execution and simulation keep native delegates")


def compile_java(classpath, directory, sources, work, options):
    flags = ("--release", "21", "-proc:none", "-encoding", "UTF-8")
    rows = [*flags, "-classpath", f'"{classpath}"', "-d", f'"{directory.as_posix()}"',
            *(f'"{source.as_posix()}"' for source in sources)]
    run([java.with_name("javac.exe"), args(work / options, rows)], work)


def main():
    original, (pins, mixins) = before(), exact_package()
    OUT.mkdir(exist_ok=True)
    require(OUT.resolve() == OUT, "Use only the owned build directory")
    with TemporaryDirectory(prefix="rail-fluid-", dir=OUT) as temp:
        work = Path(temp)
        DRAFT["check_native"](work)
        held_fuel = check_fuel(work)
        cp = os.pathsep.join(path.as_posix() for path in (BASE, *TOOLS["classpath"](work)))
        classes, fixtures = work / "classes", work / "fixtures"
        classes.mkdir()
        fixtures.mkdir()
        compile_java(cp, classes, [HERE / "LinkedFluidHandler.java", HERE / "RailFluidDockBooking.java"],
                     work, "compile.args")
        edits = {path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")}
        for name in set(edits) - ENTRY_CHANGES:
            classname = name.removesuffix(".class").replace("/", ".")
            require(disassemble(classes, classname, work) == disassemble(BASE, classname, work),
                    "Inherited inner executable members remain exact")
            edits.pop(name)
        entries = original | edits | {META: normalized_version(original)}
        payload = TOOLS["BASE"]["PINS"]["ARCHIVE"](entries)
        candidate = work / ARTIFACT
        candidate.write_bytes(payload)
        verify_artifact(candidate, original, entries, work)
        detached_cp = os.pathsep.join((candidate.as_posix(), cp))
        compile_java(detached_cp, fixtures, [HERE / "NativeCustodyFixture.java"], work, "fixture.args")
        result = run([java, "-Xmx384m", "-cp", os.pathsep.join((fixtures.as_posix(), detached_cp)),
                      PACKAGE + "NativeCustodyFixture"], work)
        require(FIXTURE in result.splitlines(), "Complete affirmative and negative native fixture")

    evidence = {
        "side": "SERVER", "requirements": ["VEH-01", "MP-02"],
        "artifact": ARTIFACT, "mod_id": MOD_ID, "version": VERSION, "sha256": digest(payload),
        "predecessor_sha256": BASE_SHA, "predecessor_receipt_sha256": BASE_RECEIPT_SHA, "parent_archive": ARCHIVE,
        "parent_lock_sha256": LOCK_SHA, "archive_sha256": ARCHIVE_PINS, "provider_sha256": pins,
        "selected_project_mixin_targets": mixins, "changed_entries": sorted(ENTRY_CHANGES),
        "held_fuel_path": held_fuel, "detached_fixture": FIXTURE, "minecraft_launched": False,
        "runtime_mixin_applied": False, "entries": jar_entries(entries),
        "source_sha256": {p.name: file_hash(p) for p in sorted(HERE.iterdir()) if p.is_file()},
    }
    receipt = (json.dumps(evidence, indent=2, sort_keys=True) + "\n").encode()
    for name, raw in ((ARTIFACT, payload), ("verification.json", receipt)):
        path = OUT / name
        require(path.resolve() == path, "Write only to the isolated build directory")
        if path.exists():
            require(path.read_bytes() == raw, "Preserve the frozen build and receipt")
        else:
            with path.open("xb") as output:
                output.write(raw)
        print(name, digest(raw))
    print(FIXTURE)


if __name__ == "__main__":
    main()
