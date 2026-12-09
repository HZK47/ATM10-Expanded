"""Build and verify the dedicated PneumaticCraft chunk-loading hold (offline; Minecraft is never launched)."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import closure_build as cb  # noqa: E402

NAME = "pneumaticcraft-chunkloader-hold"
MOD = "atmxpncchunkhold"
ARTIFACT = "atmx-pneumaticcraft-chunkloader-hold-0.1.0.jar"
MIXIN_CONFIG = f"{MOD}.mixins.json"
MIXINS = ("DroneEntityMixin", "DynamicChunkLoaderMixin", "ForcedChunksMixin", "ProgrammableControllerMixin")
PACKAGE = "dev.atmx.pncchunkhold"
FIXTURE = f"{PACKAGE}.PneumaticCraftChunkHoldFixture"
PROVIDER = cb.MODS / "pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar"
PROVIDER_SHA = "03fa26883002b4252ec669a277b6fecf3367284e333a2165178fd236056f0b15"
BASE = "me/desht/pneumaticcraft"
FORCED = "me.desht.pneumaticcraft.common.util.chunkloading.ForcedChunks"
LOADER = "me.desht.pneumaticcraft.common.util.chunkloading.DynamicChunkLoader"
DRONE = "me.desht.pneumaticcraft.common.entity.drone.DroneEntity"
PCBE = "me.desht.pneumaticcraft.common.block.entity.drone.ProgrammableControllerBlockEntity"
MAIN = "me.desht.pneumaticcraft.PneumaticCraftRepressurized"
CONFIG = "me.desht.pneumaticcraft.common.config.CommonConfig"
EVENT = "net/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent"
CONTROLLER = "net/neoforged/neoforge/common/world/chunk/TicketController"
REGISTER = f"L{EVENT};register(L{CONTROLLER};)V"
SHOULD_LOAD = "shouldLoadChunk(Lnet/minecraft/server/MinecraftServer;Lnet/minecraft/world/level/ChunkPos;)Z"
CHUNKLOADER = f"L{BASE}/common/upgrades/ModUpgrades;CHUNKLOADER:Ljava/util/function/Supplier;"
DRONE_AIR = f"L{BASE}/common/capabilities/BasicAirHandler;addAir(I)V"
PC_FLAG = f"L{BASE}/common/block/entity/drone/ProgrammableControllerBlockEntity;chunkloadWorkingChunk3x3:Z"
PC_AIR = f"L{BASE}/common/block/entity/drone/ProgrammableControllerBlockEntity;addAir(I)V"
PC_AI = (f"L{BASE}/common/block/entity/drone/ProgrammableControllerBlockEntity;getActiveAIManager()"
         f"L{BASE}/common/drone/ai/DroneAIManager;")
JAVA = ("RetireAll.java", "PncChunkHold.java", *(f"{name}.java" for name in MIXINS), "PneumaticCraftChunkHoldFixture.java")
TEXT = (*JAVA, MIXIN_CONFIG, "neoforge.mods.toml", "README.md", "build.py")
RESULT = ("PASS PneumaticCraft retiring controllers, pre-reinstatement cleanup, no resurrection, "
          "foreign and vanilla retained")
require = cb.require


def entry(name):
    return name.replace(".", "/") + ".class"


def scan(jar, needles):
    found = {needle: [] for needle in needles}
    with ZipFile(jar) as archive:
        for name in archive.namelist():
            if name.endswith(".class"):
                data = archive.read(name)
                for needle in needles:
                    if needle.encode() in data:
                        found[needle].append(name)
    return {needle: sorted(names) for needle, names in found.items()}


def addair_amounts(body, call):
    """Return the bipush/iconst constant (or None) immediately feeding each call in order."""
    return [int(m.group(1)) if m.group(1) else None
            for m in re.finditer(r"(?:bipush\s+(-?\d+)\s+\d+: )?invokevirtual\s+#\d+\s+// Method " + re.escape(call), body)]


def inspect_native():
    mod = cb.mod_metadata(PROVIDER)
    require((mod["modId"], mod["version"]) == ("pneumaticcraft", "8.2.24"), "PneumaticCraft metadata differs")
    users = scan(PROVIDER, ("forceChunk", "TicketController", "LoadingValidationCallback", "getPcController",
                            "getDroneController"))
    require(users["forceChunk"] == [entry(LOADER)] and not users["LoadingValidationCallback"]
            and users["TicketController"] == sorted(map(entry, (FORCED, LOADER, MAIN)))
            and users["getPcController"] == users["getDroneController"] == sorted(map(entry, (FORCED, LOADER))),
            "A second native PneumaticCraft ticket authority exists")
    main = cb.inspect(PROVIDER, MAIN)
    require(f'{CONTROLLER}."<init>"' not in main and f"{EVENT}.register:" not in main,
            "Main class constructs or registers a controller")

    forced = cb.inspect(PROVIDER, FORCED)
    register = cb.method(forced, "public void registerTicketController(")
    require(register.count(f'Method {CONTROLLER}."<init>":(Lnet/minecraft/resources/ResourceLocation;)V') == 2
            and "String programmable_controller" in register and "String drone_controller" in register
            and register.count("PneumaticRegistry.RL:") == 2
            and register.index("String programmable_controller") < register.index("putfield") < register.index("String drone_controller")
            and "Field pcController:" in register and "Field droneController:" in register
            and register.count(f"Method {EVENT}.register:") == 2, "Native controller registration changed")

    loader = cb.inspect(PROVIDER, LOADER)
    update = cb.method(loader, "public void updateLoadedChunks(")
    require(update.count("Method shouldLoadChunk:(Lnet/minecraft/server/MinecraftServer;Lnet/minecraft/world/level/ChunkPos;)Z") == 2
            and update.count("Set.add:") == 1 and update.count("Method setChunkLoaded:") == 1
            and update.count("Iterator.remove:") == 1
            and update.index("Set.add:") < update.index("Method setChunkLoaded:") < update.index("Iterator.remove:"),
            "Native 3x3 add/release loop changed")
    should = cb.method(loader, "private boolean shouldLoadChunk(")
    require("descriptor: (Lnet/minecraft/server/MinecraftServer;Lnet/minecraft/world/level/ChunkPos;)Z" in should
            and "isPlayerLoggedOutTooLong:" in should and "Predicate.test:" in should, "shouldLoadChunk changed")
    for suffix, owner in (("2(", "Lnet/minecraft/core/BlockPos;"), ("1(", "Lnet/minecraft/world/entity/Entity;")):
        body = cb.method(loader, f"private java.lang.Boolean lambda$setChunkLoaded${suffix}")
        require(re.search(r"iload_3\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+TicketController\.forceChunk:\(Lnet/minecraft/server/level/ServerLevel;"
                          + re.escape(owner), body), "Native forceChunk lambda changed")
    require("CompoundTag" not in loader and "HashSet" in cb.method(loader, "private me.desht.pneumaticcraft.common.util.chunkloading.DynamicChunkLoader("),
            "loadedChunks is no longer in-memory only")

    drone = cb.inspect(PROVIDER, DRONE)
    tick = cb.method(drone, "public void tick()")
    field = "Field me/desht/pneumaticcraft/common/upgrades/ModUpgrades.CHUNKLOADER:Ljava/util/function/Supplier;"
    air = "me/desht/pneumaticcraft/common/capabilities/BasicAirHandler.addAir:(I)V"
    require(tick.count(field) == 1 and re.search(r"getstatic\s+#\d+\s+// " + re.escape(field), tick), "CHUNKLOADER read count changed")
    after = tick[tick.index(field):]
    require(re.search(r"bipush\s+-5\s+\d+: aload_0\s+\d+: getstatic\s+#\d+\s+// " + re.escape(field), tick)
            and after.index("imul") < after.index(air) and after.index(air) < after.index("Method handleDebugTick:"),
            "Drone chunk-loader air drain changed")

    pc = cb.inspect(PROVIDER, PCBE)
    server = cb.method(pc, "public void tickServer()")
    flag = "Field chunkloadWorkingChunk3x3:Z"
    require(server.count(flag) == 1 and server.count("Method getActiveAIManager:") == 2, "Controller slice anchors changed")
    before, rest = server.split(flag, 1)
    inside = rest.split("Method getActiveAIManager:", 1)[0]
    require(addair_amounts(before, "addAir:(I)V") == [-10] and addair_amounts(inside, "addAir:(I)V") == [-30, -10, -10]
            and "addAir:(I)V" not in rest.split("Method getActiveAIManager:", 1)[1]
            and inside.index("Field chunkloadWorkingChunk:Z") < inside.index("Field chunkloadSelf:Z"),
            "Programmable Controller chunk-loading air charges changed")
    require("CHUNKLOADER" not in pc, "Programmable Controller gained a chunk-loader upgrade charge")

    config = cb.inspect(PROVIDER, CONFIG)
    keys = set(re.findall(r"// String ([a-z_]*chunk[a-z_]*)$", config, flags=re.M))
    require(keys == {"chunkload_offline_time", "allow_navigate_to_unloaded_chunks"}, f"Chunk config keys changed: {keys}")
    return {
        "drone_air": "DroneEntity.tick: addAir(-5 * getUpgrades(CHUNKLOADER)) every tick",
        "programmable_controller_air": "tickServer: -30 (chunkloadWorkingChunk3x3) or -10 (chunkloadWorkingChunk) while "
                                       "not idle, plus -10 (chunkloadSelf); the separate -10 work charge is untouched",
        "config": "only chunkload_offline_time (no disable switch); allow_navigate_to_unloaded_chunks is navigation only",
    }


def inspect_neoforge():
    neo = cb.inspect(cb.NEO, "net.neoforged.neoforge.common.world.chunk.ForcedChunkManager")
    restore = cb.method(neo, "public static void reinstatePersistentChunks(")
    require(restore.index("gatherTicketsById") < restore.index("List.forEach") < restore.index("Method reinstatePersistentChunks:")
            and "LoadingValidationCallback.validateTickets:" in neo
            and "TicketController.callback:" in cb.method(neo, "private static boolean lambda$reinstatePersistentChunks$5("),
            "Native validation no longer precedes reinstatement for controllers with callbacks")
    controller = cb.inspect(cb.NEO, "net.neoforged.neoforge.common.world.chunk.TicketController")
    for owner in ("net.minecraft.core.BlockPos", "net.minecraft.world.entity.Entity", "java.util.UUID"):
        body = cb.method(controller, f"public boolean forceChunk(net.minecraft.server.level.ServerLevel, {owner},")
        require("callback" not in body and ("Field id:" in body or "Method id:" in body
                                            or "Method forceChunk:(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;" in body),
                "forceChunk uses more than the controller id")


def verify_compiled(artifact):
    expectations = {
        "ForcedChunksMixin": ("Redirect(", "require=2", "allow=2", REGISTER, "RetireAll.register:"),
        "DynamicChunkLoaderMixin": ("Inject(", 'value="HEAD"', "cancellable=true", "require=1", "allow=1", SHOULD_LOAD,
                                    "PncChunkHold.admit:", "CallbackInfoReturnable.setReturnValue:"),
        "DroneEntityMixin": ("ModifyArg(", "Slice(", "tick()V", CHUNKLOADER, "opcode=178", DRONE_AIR, "ordinal=0",
                             "index=0", "require=1", "allow=1", "PncChunkHold.chunkloadAir:"),
        "ProgrammableControllerMixin": ("ModifyArg(", "Slice(", "tickServer()V", PC_FLAG, "opcode=180", PC_AI, PC_AIR,
                                        "require=3", "allow=3", "PncChunkHold.chunkloadAir:"),
    }
    for mixin, needles in expectations.items():
        compiled = cb.inspect(artifact, f"{PACKAGE}.mixin.{mixin}", "-v")
        missing = [needle for needle in needles if needle not in compiled]
        require(not missing and "remap=true" not in compiled and compiled.count("remap=false") >= 3,
                f"Compiled selector changed: {mixin} {missing}")
    with ZipFile(artifact) as archive:
        names = set(archive.namelist())
    require(not any("Fixture" in name for name in names)
            and f"{PACKAGE.replace('.', '/')}/RetireAll.class" in names, "Unexpected JAR contents")


def main():
    cb.verify_pairs({PROVIDER.name: PROVIDER_SHA}, MOD)
    cb.check(PROVIDER, PROVIDER_SHA)
    native = inspect_native()
    inspect_neoforge()
    with cb.scratch_dir(NAME) as folder:
        artifact, classes, cp = cb.compile_package(SOURCE, folder, JAVA, MOD, ARTIFACT, (PROVIDER,))
        verify_compiled(artifact)
        result = cb.run_fixture(folder, artifact, classes, cp, FIXTURE, RESULT)
        payload = Path(artifact).read_bytes()
    receipt = {
        "requirements": ["CHUNK-03", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "mod_id": MOD, "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(),
        "dedicated_server_only": True,
        "native_provider": {"jar": PROVIDER.name, "sha256": PROVIDER_SHA, "mod_id": "pneumaticcraft", "version": "8.2.24"},
        "controllers": ["pneumaticcraft:programmable_controller", "pneumaticcraft:drone_controller"],
        "hooks": {
            f"DynamicChunkLoader.{SHOULD_LOAD}": "Inject HEAD cancellable -> false (native loop adds none, releases in-session)",
            "ForcedChunks.registerTicketController": "Redirect both RegisterTicketControllersEvent.register (require=2, allow=2) -> "
                                                     "new TicketController(controller.id(), RetireAll.callback())",
            "DroneEntity.tick()V": "ModifyArg BasicAirHandler.addAir(I)V ordinal 0 after the CHUNKLOADER getstatic -> 0",
            "ProgrammableControllerBlockEntity.tickServer()V": "ModifyArg addAir(I)V between the chunkloadWorkingChunk3x3 getfield "
                                                              "and the first getActiveAIManager (require=3, allow=3) -> 0",
        },
        "native_facts": native,
        "deviation": "ProgrammableControllerBlockEntity does charge air for its chunkload flags; a fourth hook removes those charges",
        "editable_source_sha256_lf": {name: sha256(cb.normalized(SOURCE, name)).hexdigest() for name in TEXT},
        "detached": result.splitlines()[-1],
        "detached_cases": [
            "native ForcedChunks.registerTicketController registers two callback-less controllers stored in its fields",
            "adapter registration keeps both ids and adds retiring validators",
            "real ForcedChunkManager.reinstatePersistentChunks(null, data) retires block and entity owners of both controllers",
            "second save/load and reinstatement does not resurrect; vanilla force-load retained",
            "foreign controller block and entity tickets retained by the validators",
        ],
    }
    cb.write_outputs(NAME, {ARTIFACT: payload}, receipt)
    print(RESULT)


if __name__ == "__main__":
    main()
