"""Build the dedicated rail Portable Fluid Interface custody and claimed booking companion offline.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-wave-machinery/rail-fluid-dock-custody/build.py

It reuses the pinned helper chain of the packaged item booking (rail-claimed-item-booking 0.1.1,
which loads rail-portable-item-custody and its parents) for javap, the compile classpath and the
deterministic archive writer. It verifies the exact Integrated.205 mobility pair, re-reads the native
Create 6.0.10 fluid interface and movement call sites, compiles, runs the detached fixture and writes
the JAR and audit to testing/claude-wave-machinery/rail-fluid-dock-custody-build/. It does not start
Minecraft, a server or a Mixin runtime.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[3]
BUILD = ROOT / "testing/claude-wave-machinery/rail-fluid-dock-custody-build"
BOOKING = run_path(str(ROOT / "development/experiments/rail-claimed-item-booking/build.py"))
ITEM = BOOKING["PREVIOUS"]
TOOLS, CREATE, RAILWAYS, PARENT = (ITEM[name] for name in ("TOOLS", "CREATE", "RAILWAYS", "PARENT"))
require, digest, section, java, run, args = (ITEM[name] for name in ("require", "digest", "section", "java", "run", "args"))
native = ITEM["native"]

MOD_ID, VERSION = "atmxrailfluidcustody", "0.1.0"
MOD = "atmx-rail-fluid-dock-custody-0.1.0.jar"
AUDIT = "rail-fluid-dock-custody-0.1.0-audit.json"
PACKAGE = "dev.atmx.railfluidcustody."
CLASS_ROOT = PACKAGE.replace(".", "/")
CONFIG, META = MOD_ID + ".mixins.json", "META-INF/neoforge.mods.toml"
MIXINS = ["PortableFluidPublicationMixin", "RailFluidApproachMixin"]
NATIVE = "com.simibubi.create.content.contraptions.actors.psi."
FIXTURE = ("PASS exact native fluid handler interface, measured simulated and real transfers, "
           "and stale carrier rejection")

ARCHIVE = "0.1.0-dev.integrated.205-mobility.1"
RECEIPT = ROOT / "reference/audits/integrated-development-candidate-205-mobility-1.json"
LOCK_PIN = "35897888f3ea84a9bfb1543a44928445647593a4227e2c787c8433d82590bdf3"
ITEM_BOOKING_JAR = BOOKING["BUILD"] / BOOKING["MOD"]
ITEM_BOOKING_PIN = "bf3b934e184909ef9173f6c27f31c5fa6de31e1a91244fa36f95dfe5eaab5cde"
CREATE_PIN = "ef87fe5709f1ba1f5b8bb20a2925b5afb4669e178fd6d8bf10c167759eefe37a"
RAILWAYS_PIN = "b7636c8b1b0352ed1a130dfe67f8bb574e2fc08803ed1cda4d3ea00505193914"
FTB = {
    "mods/ftb-chunks-neoforge-2101.1.24.jar": "4fd569936a0dc966e114d92d98277baec6c9b8337b215a30648b63f9cb860a1f",
    "mods/ftb-teams-neoforge-2101.1.12.jar": "b3f33436070b7ae4a706280561f1d2f1d1eb1a089cb13ec9851e99646165aed2",
    "mods/ftb-library-neoforge-2101.1.39.jar": "ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95",
}
ADDONS = {  # selected mobility providers whose Mixins must not already rewrite the fluid interface
    "railways": RAILWAYS,
    "create_factory_logistics": ROOT / "downloads/candidates/create_factory_logistics-1.21.1-1.6.1-all.jar",
    "sable": ROOT / "downloads/candidates/sable-neoforge-1.21.1-2.0.6.jar",
    "aeronautics_bundled": ROOT / "downloads/candidates/create-aeronautics-bundled-1.21.1-1.3.3.jar",
    "highseas": ROOT / "downloads/candidates/highseas-0.2.2.jar",
}


def check_pair():
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))
    directory = ROOT / "testing/packaged-candidates" / ARCHIVE
    server, client = (directory / f"ATM10-Expanded-{side}.zip" for side in ("Server", "Client"))
    require(receipt["version"] == ARCHIVE
            and digest(server) == receipt["archive_sha256"]["ATM10-Expanded-Server.zip"]
            and digest(client) == receipt["archive_sha256"]["ATM10-Expanded-Client.zip"],
            "Exact Integrated.205 mobility pair changed")
    with ZipFile(server) as backend, ZipFile(client) as frontend:
        payload = backend.read("release-lock.json")
        require(sha256(payload).hexdigest() == LOCK_PIN
                and frontend.read("overrides/atm10-expanded/release-lock.json") == payload,
                "Exact Integrated.205 mobility release lock changed")
        lock = json.loads(payload)
        mods = {row["mod_id"]: row for row in lock["additions"]}
        baseline = {row["path"]: row["sha256"] for row in lock["baseline_server_jars"]}
        booked = mods["atmxrailitemcustody"]
        require(lock["minecraft"] == "1.21.1" and lock["neoforge"] == "21.1.266"
                and baseline["mods/" + CREATE.name] == CREATE_PIN == digest(CREATE)
                and all(baseline[path] == pin for path, pin in FTB.items())
                and mods["railways"]["sha256"] == RAILWAYS_PIN == digest(RAILWAYS)
                and booked["sha256"] == ITEM_BOOKING_PIN == digest(ITEM_BOOKING_JAR)
                and booked["server"] and not booked["client"]
                and sha256(backend.read("overlay/mods/" + booked["filename"])).hexdigest() == ITEM_BOOKING_PIN
                and MOD_ID not in mods, "Selected Create, FTB, Railways or item booking provider changed")
        for mod_id, jar in ADDONS.items():
            require(mods[mod_id]["sha256"] == digest(jar), "Selected addon changed: " + mod_id)
    print("PASS exact Integrated.205 mobility pair, Create/FTB/Railways pins and packaged item booking 0.1.1")


def check_native(work):
    signature = "void startTransferringTo(com.simibubi.create.content.contraptions.Contraption, float);"
    fluid = native(CREATE, NATIVE + "PortableFluidInterfaceBlockEntity", work)
    start = section(fluid, signature)
    steps = ("MountedStorageManager.getFluids:", "InterfaceFluidHandler.\"<init>\"", "Field capability:",
             "invalidateCapability:", "PortableStorageInterfaceBlockEntity.startTransferringTo:")
    require(all(step in start for step in steps)
            and [start.index(step) for step in steps] == sorted(start.index(step) for step in steps)
            and "updateNeighborsAt" not in start and start.count("Field capability:") == 1
            and start.count("invalidateCapability:") == 1,
            "Native fluid publication order changed")
    stop = section(fluid, "void stopTransferring();")
    require("createEmptyHandler:" in stop and "Field capability:" in stop, "Native fluid release changed")
    require("IFluidHandler capability;" in fluid and "lambda$registerCapabilities$0" in fluid,
            "Exact fluid capability publication root changed")
    raw = native(CREATE, NATIVE + "PortableFluidInterfaceBlockEntity$InterfaceFluidHandler", work)
    for method in ("FluidStack drain(net.neoforged.neoforge.fluids.FluidStack, net.neoforged.neoforge.fluids.capability.IFluidHandler$FluidAction);",
                   "FluidStack drain(int, net.neoforged.neoforge.fluids.capability.IFluidHandler$FluidAction);"):
        require("canTransfer:" in section(raw, method), "Native drain gate changed")
    require("isConnected:" in section(raw, "int fill(net.neoforged.neoforge.fluids.FluidStack, net.neoforged.neoforge.fluids.capability.IFluidHandler$FluidAction);")
            and "Field capability:" not in raw, "Upstream already binds the cached fluid wrapper")
    base = section(native(CREATE, NATIVE + "PortableStorageInterfaceBlockEntity", work), signature)
    require("connectedEntity:" in base and "startConnecting:" in base, "Parent carrier binding changed")
    # Re-run the packaged item booking's native movement checks: the same two call sites are wrapped.
    BOOKING["check_native"](work)
    approach = native(ITEM_BOOKING_JAR, "dev.atmx.railitemcustody.mixin.RailItemApproachMixin", work)
    require("AllBlocks.PORTABLE_STORAGE_INTERFACE:" in approach and "PORTABLE_FLUID_INTERFACE" not in approach
            and approach.count("Operation.call:") >= 2,
            "Packaged item booking no longer passes fluid interfaces through")
    # The wrapper replaces the published object, so every `instanceof InterfaceFluidHandler` must be
    # shown not to depend on the published handler. In Create 6.0.10 the only such check outside the
    # interface is FluidNetwork.keepPortableFluidInterfaceEngaged. It tests `source`, which is a
    # Create ICapabilityProvider wrapper and never the handler itself, so that path is already
    # unreachable natively. Native fill/drain still call keepAlive on execute through the wrapper.
    network = native(CREATE, "com.simibubi.create.content.fluids.FluidNetwork", work)
    keep = section(network, "void keepPortableFluidInterfaceEngaged();")
    provider = native(CREATE, "com.simibubi.create.foundation.ICapabilityProvider", work)
    require("Field source:Lcom/simibubi/create/foundation/ICapabilityProvider;" in keep
            and "instanceof" in keep and "InterfaceFluidHandler" in keep
            and "public interface com.simibubi.create.foundation.ICapabilityProvider" in provider
            and "InterfaceFluidHandler implements net.neoforged.neoforge.fluids.capability.IFluidHandler\n" in raw
            and "interfaces: 1," in raw,
            "Create's pipe keepalive no longer reads an ICapabilityProvider source")
    with ZipFile(CREATE) as container:
        users = sorted(name for name in container.namelist() if name.endswith(".class")
                       and b"PortableFluidInterfaceBlockEntity$InterfaceFluidHandler" in container.read(name))
    require(users == ["com/simibubi/create/content/contraptions/actors/psi/PortableFluidInterfaceBlockEntity$InterfaceFluidHandler.class",
                      "com/simibubi/create/content/contraptions/actors/psi/PortableFluidInterfaceBlockEntity.class",
                      "com/simibubi/create/content/fluids/FluidNetwork.class"],
            "Another Create class now depends on the concrete fluid handler: " + ", ".join(users))
    expected_addon_mixins = {"railways": ["com/railwayteam/railways/neoforge/mixin/FluidNetworkMixin.class"]}
    for mod_id, jar in ADDONS.items():
        with ZipFile(jar) as container:
            touching = sorted(name for name in container.namelist() if "/mixin/" in name and name.endswith(".class")
                              and b"PortableFluidInterfaceBlockEntity" in container.read(name))
        require(touching == expected_addon_mixins.get(mod_id, []),
                "Pinned addon Mixin touches the native fluid interface: " + mod_id + " " + ", ".join(touching))
    railways = native(RAILWAYS, "com.railwayteam.railways.neoforge.mixin.FluidNetworkMixin", work)
    require("Field source:Lcom/simibubi/create/foundation/ICapabilityProvider;" in railways
            and "PortableFluidInterfaceBlockEntity.capability" not in railways
            and "startTransferringTo" not in railways and "PortableStorageInterfaceMovement" not in railways,
            "Railways FluidNetworkMixin now reaches the published fluid capability")
    print("PASS native fluid publication order, drain/fill gates, shared movement call sites, "
          "unreachable pipe keepalive and Railways FluidNetwork scope")


def build():
    check_pair()
    BUILD.mkdir(parents=True, exist_ok=True)
    require(BUILD.resolve() == BUILD, "Use an unlinked scoped output directory")
    with TemporaryDirectory(prefix="fluid-dock-", dir=BUILD) as temporary:
        work = Path(temporary).resolve()
        require(work.parent == BUILD, "Temporary output escaped")
        check_native(work)
        cp = os.pathsep.join(path.as_posix() for path in TOOLS["classpath"](work))
        classes = work / "classes"
        classes.mkdir()
        run([java.with_name("javac.exe"), args(work / "compile.args", ["--release", "21", "-proc:none", "-encoding",
            "UTF-8", "-classpath", f'"{cp}"', "-d", f'"{classes.as_posix()}"',
            *(f'"{path.as_posix()}"' for path in sorted(SOURCE.glob("*.java")))])], work)
        witness = run([java, "-Xmx768m", "-cp", os.pathsep.join((classes.as_posix(), cp)),
                       PACKAGE + "RailFluidCustodyCheck"], work).strip()
        require(FIXTURE in witness, "Detached fluid handler fixture failed")
        print(FIXTURE)

        names = ("LinkedFluidHandler", "RailFluidDockBooking", "RailFluidDockBooking$Booking", "RailFluidDockCommands",
                 *("mixin." + name for name in MIXINS))
        files = [CLASS_ROOT + name.replace(".", "/") + ".class" for name in names]
        entries = {name: (classes / name).read_bytes() for name in files}
        entries.update({CONFIG: (SOURCE / CONFIG).read_bytes(), META: (SOURCE / "neoforge.mods.toml").read_bytes()})
        config, metadata = json.loads(entries[CONFIG]), tomllib.loads(entries[META].decode())
        require(config["required"] and config["server"] == MIXINS and "client" not in config and "mixins" not in config
                and config["package"] == PACKAGE + "mixin"
                and metadata["mods"][0]["modId"] == MOD_ID and metadata["mods"][0]["version"] == VERSION
                and all(row["side"] == "SERVER" for row in metadata["dependencies"][MOD_ID]),
                "Dedicated metadata changed")
        payload = TOOLS["BASE"]["PINS"]["ARCHIVE"](entries)
        artifact = work / MOD
        artifact.write_bytes(payload)
        with ZipFile(artifact) as jar:
            require(jar.testzip() is None and set(jar.namelist()) == set(entries), "Dedicated JAR readback changed")
        facade, booking, commands, publication, approach = (native(artifact, PACKAGE + name, work) for name in
            ("LinkedFluidHandler", "RailFluidDockBooking", "RailFluidDockCommands", *("mixin." + name for name in MIXINS)))
        require(all(token in publication for token in ("opcode=181", "value=\"RETURN\"", "Field connectedEntity:",
                    "Field capability:", "isSameThread:", "invalidateCapability:", "RailFluidDockBooking.permits:"))
                and "updateNeighborsAt" not in publication
                and all(token in facade for token in ("Predicate.test:", "FluidStack.EMPTY:", "IFluidHandler.fill:",
                                                      "IFluidHandler.drain:"))
                and all(token in booking for token in ("ChunkMap.getChunkToSend:", "ClaimedChunkManager.getChunk:",
                        "Train.owner:", "Train.getCurrentStation:", "BLOCK_EDIT_MODE", "canInteractWithBlock:",
                        "usesAuthentication:", "AllBlocks.PORTABLE_FLUID_INTERFACE:"))
                and all(token in approach for token in ("AllBlocks.PORTABLE_FLUID_INTERFACE:", "getStationaryInterfaceAt",
                        "findStationaryInterface", "RailFluidDockBooking.permits:", "BlockPos.relative:", "Operation.call:"))
                and "PORTABLE_STORAGE_INTERFACE" not in approach
                and "CommandSourceStack.source:" in commands and "RailFluidDockBooking.book:" in commands,
                "Compiled path lost a custody, claim or scope gate")
        compiled = facade + booking + commands + publication + approach
        require(all(token not in compiled for token in ("addRegionTicket:", "Level.setBlock:", "setChunkForced:")),
                "Compiled path adds world writes or chunk tickets")
    print("PASS dedicated fluid view, exact train/claim booking and fluid-only movement scope")
    record = {
        "requirements": ["VEH-01", "VEH-02", "MP-02", "CHUNK-03"],
        "mod_id": MOD_ID, "version": VERSION, "artifact": MOD, "sha256": sha256(payload).hexdigest(),
        "parent_archive": ARCHIVE, "parent_lock_sha256": LOCK_PIN, "create_sha256": CREATE_PIN,
        "railways_sha256": RAILWAYS_PIN, "ftb_sha256": FTB, "item_booking_sha256": ITEM_BOOKING_PIN,
        "addon_sha256": {mod_id: digest(jar) for mod_id, jar in ADDONS.items()},
        "detached_fixture": witness, "minecraft_client_or_server_launched": False, "runtime_mixin_applied": False,
        "sources": {path.name: digest(path) for path in sorted(SOURCE.iterdir()) if path.is_file()},
        "entries": {name: sha256(value).hexdigest() for name, value in sorted(entries.items())},
    }
    for name, value in ((MOD, payload), (AUDIT, (json.dumps(record, indent=2) + "\n").encode())):
        output = BUILD / name
        require(output.resolve() == output, "Scoped output escaped")
        if output.exists():
            require(output.read_bytes() == value, "Preserve exact previous artifact: " + name)
        else:
            with output.open("xb") as file:
                file.write(value)
        print(output, "SHA-256", digest(output))


if __name__ == "__main__":
    build()
