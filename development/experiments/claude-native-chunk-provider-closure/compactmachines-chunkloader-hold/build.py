"""Build and verify the dedicated Compact Machines chunkloader-upgrade hold (CHUNK-03..CHUNK-06). Minecraft is never launched."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import closure_build as cb  # noqa: E402

NAME = "compactmachines-chunkloader-hold"
MOD = "atmxcmchunkhold"
ARTIFACT = "atmx-compactmachines-chunkloader-hold-0.1.0.jar"
PROVIDER = cb.MODS / "compactmachines-neoforge-7.0.81.jar"
PROVIDER_SHA = "3518f73228c6eae5829ac087e8644a8b06c8a3b494b9f411958b8d33771eade5"
API = "dev.compactmods.compactmachines.core-api-7.0.81.jar"
# Jar-in-jar libraries put on the compile and fixture classpath (ui/rendering are not needed).
NESTED = {
    API: "8994854c6fc898e7fdf7a7da79efe131c7dd085f378784544646a5222388ea9f",
    "core-0.2.32.jar": "b0c40a638872e69f164a91f1d3a98f6e8cb1312ccf8aeaf78e8e1248c4263463",
    "levels-0.2.32.jar": "240e3bb75b8e02b0d7e3465b1ca900adcf70c21d59e4609bc11dae420b746822",
    "spatial-0.2.1.jar": "816334705a791a8a4225557b98131b42f06ac7454f770f42e7f738eca3ffaf8c",
    "feather-0.1.8.jar": "4b469b3639f2f36c50bb21d64b19e7eeabd9b4116b38e3ab86e5dc5fb1ae223a",
    "jnanoid-2.0.0.jar": "ec5b1c07b70d3f1e9f31443a138f1dfa6c4df8480563744b09e6f3dcf664024d",
}
ALL_NESTED = sorted([*NESTED, "ui-0.2.32.jar", "rendering-0.2.32.jar"])
UPGRADE = "dev.compactmods.machines.room.upgrade.example.ChunkLoaderUpgradeComponent"
APPLIED = UPGRADE + "$AppliedHandler"
REMOVED = UPGRADE + "$RemovedHandler"
REPLAY = UPGRADE + "$1"
HELPER = "dev.compactmods.machines.room.upgrade.RoomUpgradeHelper"
SERVER = "dev.compactmods.machines.server.CompactMachinesServer"
MIXIN = "dev.atmx.cmchunkhold.mixin.ChunkLoaderUpgradeTicketMixin"
FIXTURE = "dev.atmx.cmchunkhold.ChunkLoaderUpgradeTicketFixture"
HANDLE = "handle(Ldev/compactmods/machines/api/room/upgrade/RoomUpgradeInstance;)V"
UUID_TICKET = "TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;IIZZ)Z"
JAVA = ("ChunkLoaderUpgradeTicketMixin.java", "ChunkLoaderUpgradeTicketFixture.java")
TEXT = (*JAVA, f"{MOD}.mixins.json", "neoforge.mods.toml", "README.md", "build.py")
RESULT = ("PASS compiled Compact Machines applied-handler hold, native room-ticket retirement before reattach, "
          "repeat restart and owner isolation")


def class_users(jar, *needles):
    with ZipFile(jar) as archive:
        return sorted(name.removesuffix(".class") for name in archive.namelist() if name.endswith(".class")
                      and all(needle in archive.read(name) for needle in needles))


def flag_call(code, add):
    return re.search(rf"iconst_{add}\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+" + re.escape(UUID_TICKET), code)


def inspect_native(libraries):
    api = libraries[0]
    meta = cb.mod_metadata(PROVIDER)
    cb.require((meta["modId"], meta["version"]) == ("compactmachines", "7.0.81"), "Compact Machines metadata differs")
    with ZipFile(PROVIDER) as archive:
        nested = sorted(name.removeprefix("META-INF/jarjar/") for name in archive.namelist()
                        if name.startswith("META-INF/jarjar/") and name.endswith(".jar"))
        pack = json.loads(archive.read("data/compactmachines/datapacks/room_upgrades/pack.mcmeta"))
    cb.require(nested == ALL_NESTED, f"Nested libraries differ: {nested}")
    for path in libraries:
        cb.check(path, NESTED[path.name])
    # Ticket authorities in the provider and every nested library.
    cb.require(class_users(PROVIDER, b"TicketController", b"forceChunk") == [APPLIED.replace(".", "/"),
                                                                            REMOVED.replace(".", "/")],
               "A new Compact Machines ticket authority exists")
    for jar in (PROVIDER, *libraries):
        cb.require(not class_users(jar, b"setChunkForced") and not class_users(jar, b"addRegionTicket"),
                   f"Vanilla force-load or raw region ticket user in {jar.name}")
        if jar != PROVIDER:
            cb.require(not class_users(jar, b"TicketController"), f"Ticket controller user in {jar.name}")
    applied = cb.inspect(PROVIDER, APPLIED)
    removed = cb.inspect(PROVIDER, REMOVED)
    cb.require(len(re.findall(r"^  public void handle\(", applied, re.M)) == 1 and "descriptor: (Ldev/compactmods/machines/api/room/upgrade/RoomUpgradeInstance;)V" in applied
               and applied.count(UUID_TICKET) == 1 and flag_call(applied, 1)
               and "IRoomBoundaries.innerChunkPositions:" in applied and "RoomUpgradeInstance.upgradeID:" in applied
               and "Field dev/compactmods/machines/server/CompactMachinesServer.CHUNK_TICKET_CONTROLLER:" in applied,
               "AppliedHandler.handle is no longer the sole ticking room add over inner chunks")
    cb.require(removed.count(UUID_TICKET) == 1 and flag_call(removed, 0), "Native room release changed")
    cb.require(re.search(r"^\s+public static #\d+= #\d+ of #\d+;\s+// AppliedHandler=class "
                         + re.escape(APPLIED.replace(".", "/")), cb.inspect(PROVIDER, APPLIED, "-v"), re.M),
               "AppliedHandler is no longer a public static nested class")
    replay = cb.method(cb.inspect(PROVIDER, REPLAY), "public void handle(dev.compactmods.machines.api.room.upgrade."
                       "RoomUpgradeInstance, net.neoforged.neoforge.event.server.ServerStartedEvent)")
    cb.require("Field dev/compactmods/machines/room/upgrade/example/ChunkLoaderUpgradeComponent.appliedHandler:" in replay
               and "AppliedHandler.handle:" in replay, "ServerStarted replay no longer enters AppliedHandler.handle")
    inventory = cb.inspect(api, "dev.compactmods.machines.api.room.upgrade.inventory.RoomUpgradeInventory")
    cb.require("Method onUpgradeApplied:" in cb.method(inventory, "protected void onContentsChanged(")
               and "UpgradeAppliedEventListener.handle:" in inventory,
               "Upgrade insertion no longer dispatches UpgradeAppliedEventListener.handle")
    # No ongoing cost: the chunkloader component and its handlers touch no energy, fluid or item consumption.
    for name in (UPGRADE, APPLIED, REMOVED, REPLAY):
        code = cb.inspect(PROVIDER, name)
        cb.require(not re.search(r"Energy|extract|shrink|Fluid|consume|ItemStack", code),
                   f"Chunkloader upgrade gained an ongoing cost: {name}")
    # Native validator: retires every entity owner of its partition once the upgrade manager exists.
    verify = cb.method(cb.inspect(PROVIDER, HELPER), "public static void verifyChunkloaderUpgrades(")
    helper_v = cb.inspect(PROVIDER, HELPER, "-v")
    cb.require("CompactMachines.upgradeManager:" in verify and "ifnonnull" in verify and "getEntityTickets:" in verify
               and "Map.keySet:" in verify and "Set.forEach:" in verify and "getBlockTickets:" not in verify
               and "REF_invokeVirtual net/neoforged/neoforge/common/world/chunk/TicketHelper.removeAllTickets:"
                   "(Ljava/util/UUID;)V" in helper_v,
               "Native startup no longer retires every saved room owner")
    server = cb.inspect(PROVIDER, SERVER)
    server_v = cb.inspect(PROVIDER, SERVER, "-v")
    static = cb.method(server, "static {}")
    cb.require("String chunkloader_upgrade" in static and "CompactMachines.modRL:" in static
               and "LoadingValidationCallback;)V" in static
               and "RoomUpgradeHelper.verifyChunkloaderUpgrades:" in cb.method(server, "private static void lambda$static$0(")
               and "CompactMachines.reloadServices:" in cb.method(server, "private static void serverAboutToStart(")
               and "REF_invokeStatic dev/compactmods/machines/server/CompactMachinesServer.serverAboutToStart:"
                   "(Lnet/neoforged/neoforge/event/server/ServerAboutToStartEvent;)V" in server_v,
               "Controller registration or ServerAboutToStart service reload changed")
    cb.require('String compactmachines' in cb.inspect(api, "dev.compactmods.machines.api.CompactMachines"),
               "Compact Machines namespace differs")
    reload = cb.method(cb.inspect(api, "dev.compactmods.machines.api.CompactMachines"), "public static void reloadServices(")
    cb.require("putstatic" in reload and "Field UPGRADE_MANAGER:" in reload,
               "Upgrade manager is no longer set by reloadServices")
    # Platform order: ServerAboutToStart, then level load with saved-ticket validation, then ServerStarted.
    dedicated = cb.method(cb.inspect(cb.PATCHED, "net.minecraft.server.dedicated.DedicatedServer"), "public boolean initServer(")
    cb.require(dedicated.index("ServerLifecycleHooks.handleServerAboutToStart:") < dedicated.index("Method loadLevel:"),
               "ServerAboutToStart no longer precedes level load")
    minecraft = cb.inspect(cb.PATCHED, "net.minecraft.server.MinecraftServer")
    cb.require("Method prepareLevels:" in cb.method(minecraft, "protected void loadLevel(")
               and "ForcedChunkManager.reinstatePersistentChunks:" in cb.method(minecraft, "private void prepareLevels(")
               and "ServerLifecycleHooks.handleServerStarted:" in cb.method(minecraft, "protected void runServer("),
               "Saved-ticket reinstatement or ServerStarted placement changed")
    neo = cb.inspect(cb.NEO, "net.neoforged.neoforge.common.world.chunk.ForcedChunkManager")
    restore = cb.method(neo, "public static void reinstatePersistentChunks(")
    cb.require(restore.index("gatherTicketsById") < restore.index("List.forEach") < restore.index("Method reinstatePersistentChunks:"),
               "Native validation no longer precedes reattachment")
    # Feature gate: the upgrade component requires the optional compactmachines:room_upgrades feature pack.
    upgrades = cb.inspect(PROVIDER, "dev.compactmods.machines.room.upgrade.RoomUpgrades")
    packs = cb.inspect(PROVIDER, "dev.compactmods.machines.feature.CMFeaturePacks")
    cb.require(pack["features"]["enabled"] == ["compactmachines:room_upgrades"]
               and "String chunk_loader" in upgrades and "CMFeatureFlags.ROOM_UPGRADES:" in upgrades
               and "RoomUpgradeComponentType$Builder.requiredFeatures:" in upgrades
               and "String room_upgrades" in packs and "PackSource.FEATURE:" in packs,
               "Chunkloader feature gating changed")
    return {
        "controller": "compactmachines:chunkloader_upgrade (CompactMachinesServer.CHUNK_TICKET_CONTROLLER)",
        "add": f"{APPLIED}.{HANDLE} -> forceChunk(level, upgradeID, x, z, add=true, ticking=true) per inner room chunk",
        "add_callers": ["RoomUpgradeInventory.onContentsChanged -> onUpgradeApplied (core-api, upgrade insert)",
                        f"{REPLAY}.handle on ServerStartedEvent (replay for every applied upgrade)"],
        "release": f"{REMOVED}.{HANDLE} (add=false) is outside the hold",
        "startup": f"{HELPER}.verifyChunkloaderUpgrades removes every saved entity owner when "
                   "CompactMachines.upgradeManager() is non-null; reloadServices sets it on ServerAboutToStartEvent, "
                   "which DedicatedServer.initServer fires before loadLevel -> prepareLevels -> reinstatePersistentChunks",
        "cost": "none ongoing: the chunkloader component and handlers reference no energy, fluid or item consumption",
        "feature_gate": "chunk_loader component requires feature flag compactmachines:room_upgrades (optional FEATURE pack)",
    }


def main():
    cb.verify_pairs({PROVIDER.name: PROVIDER_SHA}, mod_id=MOD)
    cb.check(PROVIDER, PROVIDER_SHA)
    with cb.scratch_dir(NAME) as folder:
        scratch = Path(folder)
        libs_dir = scratch / "jarjar"
        libs_dir.mkdir()
        libraries = cb.nested(PROVIDER, list(NESTED), libs_dir)
        hooks = inspect_native(libraries)
        artifact, classes, cp = cb.compile_package(SOURCE, scratch, JAVA, MOD, ARTIFACT,
                                                   extra_classpath=(PROVIDER, *libraries))
        with ZipFile(artifact) as archive:
            names = sorted(archive.namelist())
        cb.require(names == sorted(["META-INF/neoforge.mods.toml", f"{MOD}.mixins.json",
                                    "dev/atmx/cmchunkhold/mixin/ChunkLoaderUpgradeTicketMixin.class"]),
                   f"Unexpected JAR content: {names}")
        compiled = cb.inspect(artifact, MIXIN, "-v")
        cb.require(compiled.count("require=1") == 1 and compiled.count("allow=1") == 1
                   and compiled.count("cancellable=true") == 1 and compiled.count('value="HEAD"') == 1
                   and compiled.count("remap=false") == 3 and HANDLE in compiled
                   and "CallbackInfo.cancel:" in compiled
                   and "ChunkLoaderUpgradeComponent$AppliedHandler;" in compiled,
                   "Compiled Compact Machines hold selector changed")
        detached = cb.run_fixture(scratch, artifact, classes, cp, FIXTURE, RESULT)
        payload = artifact.read_bytes()
    receipt = {
        "requirements": ["CHUNK-03", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "mod_id": MOD, "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(),
        "dedicated_server_only": True,
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, cb.COORDINATOR: cb.COORDINATOR_SHA,
                                   **{f"{PROVIDER.name}!/META-INF/jarjar/{k}": v for k, v in NESTED.items()}},
        "native_facts": hooks,
        "hooks": [f"{APPLIED}.{HANDLE} HEAD cancellable -> cancel (insert and ServerStarted replay)"],
        "saved_ticket_retirement": "native (RoomUpgradeHelper.verifyChunkloaderUpgrades), not changed by the adapter",
        "editable_source_sha256_lf": {name: sha256(cb.normalized(SOURCE, name)).hexdigest() for name in TEXT},
        "detached": detached,
        "detached_cases": [
            "compiled AppliedHandler.handle hold cancels; unheld native body dereferences the upgrade instance",
            "real controller compactmachines:chunkloader_upgrade with native callback",
            "native validator keeps tickets while the upgrade manager is null (documented ordering dependency)",
            "with the manager set, real ForcedChunkManager.reinstatePersistentChunks(null, ...) retires ticking and "
            "non-ticking room owners before reattachment; second save and restart replays nothing",
            "foreign controller block and entity tickets, vanilla forced chunk and another dimension retained",
        ],
    }
    cb.write_outputs(NAME, {ARTIFACT: payload}, receipt)
    print(RESULT)


if __name__ == "__main__":
    main()
