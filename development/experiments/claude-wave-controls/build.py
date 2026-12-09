"""Build and statically verify the CraftOS machine-control companion against the exact Integrated.205 pairs.

Usage: py -3.13 -B development/experiments/claude-wave-controls/build.py
Output: testing/claude-wave-controls/atmx-machine-control-0.1.0.jar and its audit JSON.
No Minecraft or CraftOS instance is launched. Every input is pinned by SHA-256.
"""
from hashlib import sha256
from io import BytesIO
import json
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
OUT = ROOT / "testing/claude-wave-controls"
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
JAVAC_VERSION = "javac 21.0.13.1"
MOD_ID = "atmxmachinecontrol"
VERSION = "0.1.0"
ARTIFACT = f"atmx-machine-control-{VERSION}.jar"
AUDIT = f"atmx-machine-control-{VERSION}-audit.json"
META = "META-INF/neoforge.mods.toml"
PACKAGE = "dev/atmx/machinecontrol/"
ROM = "data/computercraft/lua/rom/"
ROM_FILES = {
    "programs/atmx_machine_watch.lua": "rom/programs/atmx_machine_watch.lua",
    "programs/atmx_machine_mode.lua": "rom/programs/atmx_machine_mode.lua",
    "programs/atmx_machine_guard.lua": "rom/programs/atmx_machine_guard.lua",
    "modules/main/atmx/machine.lua": "rom/modules/main/atmx/machine.lua",
    "help/atmx_machine.txt": "rom/help/atmx_machine.txt",
}

PROFILE = "testing/release-server-0.1.0-dev.integrated.21/"
CC = "cc-tweaked-1.21.1-forge-1.120.2.jar"
MEKANISM = "Mekanism-1.21.1-10.7.19.85.jar"
FTB = ("ftb-chunks-neoforge-2101.1.24.jar", "ftb-teams-neoforge-2101.1.12.jar", "ftb-library-neoforge-2101.1.39.jar")
NEOFORGE_SERVER = PROFILE + "libraries/net/neoforged/neoforge/21.1.266/neoforge-21.1.266-server.jar"
# Same compile inputs as the packaged CraftOS adapters (assembly-control/authorized-peripheral/build-lock.json),
# without OC2, plus the selected CC: Tweaked and Mekanism providers.
CLASSPATH = {
    PROFILE + "mods/" + CC: "e8651fe24b384e925e563c9ad077644744474e2e7c0adb8e6d5b4757598dce9f",
    PROFILE + "mods/" + MEKANISM: "004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43",
    PROFILE + "mods/architectury-13.0.12-neoforge.jar": "aa558d884c9d35399bf5471e042d6be30c32e4a1cf0a5d06a4480ad49dba3ac0",
    PROFILE + "mods/" + FTB[0]: "4fd569936a0dc966e114d92d98277baec6c9b8337b215a30648b63f9cb860a1f",
    PROFILE + "mods/" + FTB[1]: "b3f33436070b7ae4a706280561f1d2f1d1eb1a089cb13ec9851e99646165aed2",
    PROFILE + "mods/" + FTB[2]: "ca64bd1b5f335406900f74eeafacea5a3580a3933d61de6b6600a64eb12a9a95",
    PROFILE + "libraries/com/mojang/brigadier/1.3.10/brigadier-1.3.10.jar": "c8ee4136e474ac7723ca2b432ec8d1a2bc88ef7d1ec57c314ba9e33cdc83dd75",
    PROFILE + "libraries/com/mojang/datafixerupper/8.0.16/datafixerupper-8.0.16.jar": "ffc138bc2596c291781b0d5e211ccac51f0f2345f27fc2742f335cedf7e2870d",
    PROFILE + "libraries/com/google/code/gson/gson/2.10.1/gson-2.10.1.jar": "4241c14a7727c34feea6507ec801318a3d4a90f070e4525681079fb94ee4c593",
    PROFILE + "libraries/it/unimi/dsi/fastutil/8.5.12/fastutil-8.5.12.jar": "b5543ee08d062d551cf0a5c9bc0fb70588b0382079029ba48941fa9c9be8a5d4",
    PROFILE + "libraries/net/neoforged/bus/8.0.5/bus-8.0.5.jar": "705e24f37752809499a5cd0c7dd31eaabf3d933c5d3b2060168e94e9ef62593a",
    PROFILE + "libraries/net/neoforged/fancymodloader/loader/4.0.45/loader-4.0.45.jar": "8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4",
    PROFILE + "libraries/net/neoforged/mergetool/2.0.0/mergetool-2.0.0-api.jar": "0260881294d8b218afe3d673f084d3745a55c28b35205d07d5e62d7f22202a00",
    NEOFORGE_SERVER: "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    PROFILE + "libraries/net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar": "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    PROFILE + "libraries/net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar": "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
}
COBALT = "META-INF/jarjar/cobalt-0.9.9.jar"
COBALT_SHA = "aca9fe1a2cab3ea7e296a72a1a6f667e29ddfdbab7af7cee35420bc2cc6e6929"
# version -> (release-lock.json, server ZIP, client ZIP) from reference/audits/integrated-development-candidate-205*.json
PARENTS = {
    "205": ("3b70c3e6aa445e9bf36bae5021a4a062ae75b8eab17bdefa379e1869f5cccd90",
            "ba953289d315d19d580bf2c5c9397b482a3c28959f65cdd8b42208312dadd4f4",
            "e4a7e19b1822c54b9524439bb92ec5a14a530c43e313f8428c9f2058e3e2cce5"),
    "205-mobility.1": ("35897888f3ea84a9bfb1543a44928445647593a4227e2c787c8433d82590bdf3",
                       "5ef2e779dcdfed67712676ca0725c0692bc4a11415829a6a60e7202dd07dade6",
                       "4ba51ba74be03ee051cc5863d810ba5e2e5d2670f1a6a1efc4232543484cac4b"),
    "205-skyfall.1": ("6187ecb54204e43627c1850a75dc3e6e0db4ff587871c6c43210008f014d85f6",
                      "b6bbabe22d37f41f6d5ab9aa2702671172b9e24dd4bd7cec4fd45139c517a22f",
                      "910a44bf5c1b146e29579289ce18ce8b225387daebe208d3d6c822c6a1754b0e"),
    "205-stellar.1": ("20f3cdb7813c33fb717283a115e4cf4832903ef7bbf6e929c795796be7198588",
                      "ca1061d54185eea69b7b65ccf9fdf61759f1926703d393cd7557cd0166a20781",
                      "d0e5defa27825f4178841d84ef2b20dfe2d5c001a7b0bd3900795650a5f7ce06"),
}
DEP_VERSIONS = {
    "minecraft": "1.21.1", "neoforge": "21.1.266", "computercraft": "1.120.2", "mekanism": "10.7.19",
    "ftbchunks": "2101.1.24", "ftbteams": "2101.1.12", "ftblibrary": "2101.1.39",
}


def require(condition, message):
    if not condition:
        raise SystemExit("FAIL " + message)


def digest(path_or_bytes):
    data = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    return sha256(data).hexdigest()


def run(command, cwd):
    result = subprocess.run([str(part) for part in command], cwd=cwd, capture_output=True, text=True)
    require(result.returncode == 0, f"{Path(str(command[0])).name} failed:\n{result.stdout}\n{result.stderr}")
    return result.stdout + result.stderr


def javap(jar, classname, work, private=False):
    flags = ["-c", "-p"] if private else ["-c"]
    return run([JDK / "javap.exe", *flags, "-classpath", jar, classname], work)


def section(text, signature):
    """One member's disassembly: from its signature to the next member header (two-space indent).
    A blank line alone is not a boundary because javap prints blank lines inside tableswitch blocks."""
    start = text.index(signature)
    following = re.search(r"\n\s*\n  (?! )", text[start:])
    return text[start:] if following is None else text[start:start + following.start()]


def check_parents():
    """Each exact 205 pair selects the pinned providers, retires CC 1.113.1 and has no competing module or ROM path."""
    names = {Path(path).name: pin for path, pin in CLASSPATH.items() if Path(path).name in (CC, MEKANISM, *FTB)}
    rom_paths = {ROM + target for target in ROM_FILES}
    for label, (lock_pin, server_pin, client_pin) in PARENTS.items():
        pair = ROOT / "testing/packaged-candidates" / ("0.1.0-dev.integrated." + label)
        server, client = (pair / f"ATM10-Expanded-{side}.zip" for side in ("Server", "Client"))
        require((digest(server), digest(client)) == (server_pin, client_pin), "Changed parent pair " + label)
        with ZipFile(server) as backend, ZipFile(client) as frontend:
            raw = backend.read("release-lock.json")
            require(digest(raw) == lock_pin and raw == frontend.read("overrides/atm10-expanded/release-lock.json"),
                    "Mismatched release lock " + label)
            lock = json.loads(raw)
            require(lock["minecraft"] == "1.21.1" and lock["neoforge"] == "21.1.266", "Changed loader " + label)
            baseline = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
            selection = next(row for row in lock["baseline_provider_selections"] if row["mod_id"] == "computercraft")
            require(selection["selected"]["filename"] == CC and selection["selected"]["sha256"] == names[CC]
                    and selection["retired"]["filename"] == "cc-tweaked-1.21.1-forge-1.113.1.jar",
                    "CC: Tweaked selection changed " + label)
            require(all(baseline.get(name) == pin for name, pin in names.items()), "Native provider changed " + label)
            rows = (*lock["additions"], *lock.get("replacements", []))
            require(not any(row.get("mod_id") == MOD_ID or row.get("filename") == ARTIFACT for row in rows),
                    "Machine control is already selected in " + label)
            require(not any(name.lower().endswith(tuple(ROM_FILES)) for archive in (backend, frontend)
                            for name in archive.namelist()), "Overlay competes with a ROM path in " + label)
            # Project companion JARs must not ship the same ROM paths either.
            for row in rows:
                path = "overlay/mods/" + row.get("filename", "")
                if row.get("server") and path in backend.NameToInfo:
                    with ZipFile(BytesIO(backend.read(path))) as nested:
                        require(not rom_paths.intersection(nested.namelist()), "ROM collision in " + row["filename"])
        print(f"PASS exact Integrated.{label}: CC 1.120.2, Mekanism, FTB pinned; no competing module or ROM path")


def check_native(paths, work):
    """The native behavior the adapter relies on, read from the exact provider bytecode."""
    jars = {path.name: path for path in paths}
    mek, cc = jars[MEKANISM], jars[CC]
    tile = javap(mek, "mekanism.common.tile.base.TileEntityMekanism", work, private=True)
    setter = section(tile, "public void setControlType(")
    require("supportsRedstone:" in setter and "supportedOrNextType:" in setter
            and setter.index("putfield") < setter.index("markForSave:"), "Native mode change no longer marks for save")
    require("control_type" in section(tile, "void writeSustainedData(")
            and "control_type" in section(tile, "void readSustainedData("), "Native mode save/load changed")
    for name in ("public boolean canFunction();", "public boolean isPowered();", "public boolean getActive();",
                 "public final java.util.List<mekanism.api.energy.IEnergyContainer> getEnergyContainers(net.minecraft.core.Direction);",
                 "public final boolean supportsRedstone();"):
        require(name in tile, "Missing native machine member " + name)
    security = javap(mek, "mekanism.api.security.IBlockSecurityUtils", work)
    require("boolean canAccess(net.minecraft.world.entity.player.Player, net.minecraft.world.level.Level, "
            "net.minecraft.core.BlockPos, net.minecraft.world.level.block.state.BlockState, "
            "net.minecraft.world.level.block.entity.BlockEntity);" in security, "Native security API changed")
    for kind in ("mekanism.common.tile.prefab.TileEntityRecipeMachine", "mekanism.common.tile.factory.TileEntityFactory"):
        require("extends mekanism.common.tile.prefab.TileEntityConfigurableMachine" in javap(mek, kind, work),
                "Machine family moved: " + kind)
    computer = javap(cc, "dan200.computercraft.shared.computer.blocks.ComputerBlockEntity", work)
    require("public net.minecraft.core.Direction getDirection();" in computer, "Computer facing API changed")
    api = javap(cc, "dan200.computercraft.api.ComputerCraftAPI", work)
    require("registerAPIFactory(dan200.computercraft.api.lua.ILuaAPIFactory)" in api, "CC API factory changed")
    with ZipFile(cc) as provider:
        require_path = provider.read(ROM + "modules/main/cc/require.lua").decode()
        require("/rom/modules/main/?.lua" in require_path, "CraftOS module search path changed")
        require(digest(provider.read(COBALT)) == COBALT_SHA, "Embedded Cobalt changed")
        (work / "cobalt.jar").write_bytes(provider.read(COBALT))
    # CraftOS mounts rom/ from every data pack's computercraft:lua/rom, so the mod's data/ files join the ROM.
    executor = javap(cc, "dan200.computercraft.core.computer.ComputerExecutor", work, private=True)
    require(all(name in executor for name in ("String computercraft", "String lua/rom", "createResourceMount:")),
            "Data-pack ROM mount changed")
    chunk = section(javap(jars[Path(NEOFORGE_SERVER).name], "net.minecraft.server.level.ChunkMap", work),
                    "LevelChunk getChunkToSend(long);")
    require("getVisibleChunkIfPresent:" in chunk and not any(symbol in chunk for symbol in
            ("addRegionTicket", "getChunkFuture", "join:")), "Chunk lookup may load chunks")
    print("PASS native Mekanism mode/save/security, CC API, ROM module path and no-load chunk lookup")


def check_compiled(classes, work):
    control = javap(classes, "dev.atmx.machinecontrol.MachineControl", work, private=True)
    change = section(control, "private java.util.Map<java.lang.String, java.lang.Object> setRedstoneMode(")
    require(change.count("setControlType:") == 1
            and change.index("Method authorize:") < change.index("supportsMode:") < change.index("Method spend:")
            < change.index("setControlType:"), "Mode change no longer authorizes, validates, then spends once")
    authorize = section(control, "private dev.atmx.machinecontrol.MachineControl$Grant authorize(")
    require(all(marker in authorize for marker in ("isSameThread", "getMainThreadMonitor", "ComputerMenu",
                                                   "getComputer:", "MachineSite.find:", "Method realPlayer:")),
            "Authorization no longer re-checks thread, host, open terminal and fresh site")
    api = javap(classes, "dev.atmx.machinecontrol.MachineControl$MachineApi", work)
    require("implements dan200.computercraft.api.lua.ILuaAPI" in api
            and "public final java.util.Map<java.lang.String, java.lang.Object> read()" in api
            and "public final java.util.Map<java.lang.String, java.lang.Object> setRedstoneMode(java.lang.String)" in api,
            "Guest API shape changed")
    site = javap(classes, "dev.atmx.machinecontrol.MachineSite", work, private=True)
    require(all(marker in site for marker in ("IBlockSecurityUtils.canAccess", "shouldPreventInteraction",
                                              "BLOCK_EDIT_MODE", "getChunkToSend")), "Site checks changed")
    print("PASS compiled authority order: authorize, validate, spend, one native mode change")


def archive(entries):
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as jar:
        for name in sorted(entries):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            jar.writestr(info, entries[name])
    return buffer.getvalue()


def build():
    require(run([JDK / "javac.exe", "-version"], ROOT).strip() == JAVAC_VERSION, "Unexpected Java compiler")
    paths = tuple(ROOT / relative for relative in CLASSPATH)
    for path in paths:
        require(path.is_file() and digest(path) == CLASSPATH[path.relative_to(ROOT).as_posix()],
                "Changed compile input " + path.name)
    check_parents()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="build-", dir=OUT) as temporary:
        work = Path(temporary)
        check_native(paths, work)
        classes = work / "classes"
        classes.mkdir()
        sources = sorted((SOURCE / "src").rglob("*.java"))
        classpath = ";".join(path.as_posix() for path in paths)
        run([JDK / "javac.exe", "--release", "21", "-proc:none", "-encoding", "UTF-8", "-Xlint:all,-processing",
             "-classpath", classpath, "-d", classes, *sources], work)
        check_compiled(classes, work)

        entries = {META: (SOURCE / "neoforge.mods.toml").read_bytes()}
        entries.update({path.relative_to(classes).as_posix(): path.read_bytes() for path in classes.rglob("*.class")})
        entries.update({ROM + target: (SOURCE / source).read_bytes() for target, source in ROM_FILES.items()})
        for name, data in entries.items():
            if name.startswith(ROM):
                require(b"\r" not in data and data.decode("utf-8") is not None, "ROM file must be UTF-8 with LF: " + name)
        payload = archive(entries)
        target = work / ARTIFACT
        target.write_bytes(payload)
        with ZipFile(target) as jar:
            metadata = tomllib.loads(jar.read(META).decode())
            deps = metadata["dependencies"][MOD_ID]
            require(jar.testzip() is None and set(jar.namelist()) == set(entries)
                    and all(name == META or name.startswith(ROM) or (name.startswith(PACKAGE) and name.endswith(".class"))
                            for name in entries)
                    and metadata["mods"][0]["modId"] == MOD_ID and metadata["mods"][0]["version"] == VERSION
                    and {dep["modId"] for dep in deps} == set(DEP_VERSIONS)
                    and all(dep["side"] == "SERVER" and dep["type"] == "required"
                            and dep["versionRange"] == "[" + DEP_VERSIONS[dep["modId"]] + "]" for dep in deps),
                    "Unexpected JAR layout or dependency range")
            packaged = work / "packaged"
            jar.extractall(packaged)

        # Fixtures run against the packaged bytes, not the working tree.
        budget = run([JDK / "java.exe", "--class-path", classes, SOURCE / "fixtures/BudgetFixture.java"], work)
        rom = packaged / ROM
        programs = run([JDK / "java.exe", "--class-path", work / "cobalt.jar", SOURCE / "fixtures/RunPrograms.java",
                        SOURCE / "fixtures/programs_fixture.lua", rom / "modules/main/atmx/machine.lua",
                        rom / "programs/atmx_machine_watch.lua", rom / "programs/atmx_machine_mode.lua",
                        rom / "programs/atmx_machine_guard.lua"], work)
        require("PASS operation budget cases:" in budget and "PASS exact Cobalt CraftOS program cases: 16" in programs,
                "Fixture output changed")
        print(budget.strip())
        print(programs.strip().splitlines()[-1])

    audit = {
        "component": "claude-wave-controls", "mod_id": MOD_ID, "version": VERSION, "requirements": ["COMP-01"],
        "artifact": ARTIFACT, "sha256": digest(payload),
        "entry_sha256": {name: digest(data) for name, data in sorted(entries.items())},
        "parent_pairs_lock_server_client": PARENTS, "compile_inputs_sha256": CLASSPATH,
        "embedded_cobalt_sha256": COBALT_SHA,
        "lua_api": {"name": "atmx_machine", "functions": ["read()", "setRedstoneMode(mode)"]},
        "commands": ["/atmxmachine arm <computer x y z>", "/atmxmachine stop"],
        "verified_offline": [
            "exact 205 pairs select CC 1.120.2, Mekanism 10.7.19.85 and FTB providers with no competing module or ROM path",
            "native setControlType marks for save; control_type saved and loaded",
            "native IBlockSecurityUtils.canAccess signature; RecipeMachine and Factory families",
            "physical chunk lookup does not load or ticket chunks",
            "compiled order: authorize, validate input, spend quota, one native mode change",
            "operation budget cases including tick wrap",
            "16 CraftOS program cases in the exact embedded Cobalt 0.9.9",
        ],
        "minecraft_or_guest_launched": False, "selected_in_parents": False,
    }
    for name, data in ((ARTIFACT, payload), (AUDIT, (json.dumps(audit, indent=2) + "\n").encode())):
        (OUT / name).write_bytes(data)
    print("PASS atmx-machine-control", audit["sha256"])


if __name__ == "__main__":
    sys.exit(build())
