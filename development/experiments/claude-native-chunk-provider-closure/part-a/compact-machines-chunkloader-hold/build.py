"""Compile and verify the dedicated Compact Machines chunkloader-upgrade hold (CHUNK-01, CHUNK-04..06)."""
from hashlib import sha256
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parent))
import hold_build as hb  # noqa: E402

MOD = "atmxcmchunkhold"
ARTIFACT = "atmx-compact-machines-chunkloader-hold-0.1.0.jar"
OUT = hb.OUT_ROOT / "compact-machines-chunkloader-hold"
PROVIDER = hb.MODS / "compactmachines-neoforge-7.0.81.jar"
PROVIDER_SHA = "3518f73228c6eae5829ac087e8644a8b06c8a3b494b9f411958b8d33771eade5"
# Jar-in-jar API (RoomUpgradeInstance, CompactMachines.upgradeManager). Needed only by the detached fixture.
NESTED_API = "META-INF/jarjar/dev.compactmods.compactmachines.core-api-7.0.81.jar"
NESTED_API_SHA = "8994854c6fc898e7fdf7a7da79efe131c7dd085f378784544646a5222388ea9f"
UPGRADE = "dev.compactmods.machines.room.upgrade.example.ChunkLoaderUpgradeComponent"
APPLIED = UPGRADE + "$AppliedHandler"
REMOVED = UPGRADE + "$RemovedHandler"
REPLAY = UPGRADE + "$1"
HELPER = "dev.compactmods.machines.room.upgrade.RoomUpgradeHelper"
SERVER = "dev.compactmods.machines.server.CompactMachinesServer"
UUID_TICKET = ("TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;IIZZ)Z")
PACKAGE = "dev/atmx/cmchunkhold"
CLASSES = ("mixin/ChunkloaderUpgradeHold",)
FIXTURE = "dev.atmx.cmchunkhold.CompactChunkloaderFixture"
RESULT = "PASS native Compact Machines retirement after manager setup, repeat restart and owner isolation"


def ticket_call(code, add):
    return re.search(rf"iconst_{add}\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+" + re.escape(UUID_TICKET), code)


def inspect_native(api):
    meta = hb.mod_metadata(PROVIDER)
    hb.require((meta["modId"], meta["version"]) == ("compactmachines", "7.0.81"), "Compact Machines metadata differs")
    hb.require(hb.ticket_users(PROVIDER) == [APPLIED.replace(".", "/"), REMOVED.replace(".", "/")],
               "A new Compact Machines ticket authority exists")
    applied = hb.inspect(PROVIDER, APPLIED)
    removed = hb.inspect(PROVIDER, REMOVED)
    hb.require(applied.count(UUID_TICKET) == 1 and ticket_call(applied, 1)
               and len(re.findall(r"^  public void handle\(", applied, re.M)) == 1,
               "AppliedHandler.handle is no longer the sole ticking room add")
    hb.require(removed.count(UUID_TICKET) == 1 and ticket_call(removed, 0), "Native room release changed")
    replay = hb.method(hb.inspect(PROVIDER, REPLAY), "public void handle(dev.compactmods.machines.api.room.upgrade"
                       ".RoomUpgradeInstance, net.neoforged.neoforge.event.server.ServerStartedEvent)")
    hb.require("AppliedHandler.handle:" in replay, "ServerStarted replay no longer enters AppliedHandler.handle")
    helper = hb.inspect(PROVIDER, HELPER, "-v")
    verify = hb.method(hb.inspect(PROVIDER, HELPER), "public static void verifyChunkloaderUpgrades(")
    hb.require("CompactMachines.upgradeManager:" in verify and "ifnonnull" in verify
               and "getEntityTickets:" in verify and "Set.forEach:" in verify and "getBlockTickets:" not in verify
               and "REF_invokeVirtual net/neoforged/neoforge/common/world/chunk/TicketHelper.removeAllTickets:"
                   "(Ljava/util/UUID;)V" in helper,
               "Native startup no longer retires every saved room owner")
    server = hb.inspect(PROVIDER, SERVER)
    hb.require("RoomUpgradeHelper.verifyChunkloaderUpgrades:" in server and "String chunkloader_upgrade" in server
               and "CompactMachines.reloadServices:" in hb.method(server, "private static void serverAboutToStart("),
               "Controller registration or ServerAboutToStart service reload changed")
    reload = hb.method(hb.inspect(api, "dev.compactmods.machines.api.CompactMachines"),
                       "public static void reloadServices(")
    hb.require("putstatic" in reload and "Field UPGRADE_MANAGER:" in reload,
               "Upgrade manager is no longer set by the ServerAboutToStart reload")
    return {
        "controller": "compactmachines:chunkloader_upgrade",
        "add": f"{APPLIED}.handle (insert and ServerStartedEvent replay via {REPLAY}) UUID ticking forceTicks",
        "release": f"{REMOVED}.handle is outside the hold",
        "startup": f"{HELPER}.verifyChunkloaderUpgrades removes every saved entity owner once UPGRADE_MANAGER is set "
                   "by CompactMachines.reloadServices on ServerAboutToStartEvent (before levels load)",
        "native_footprint": {"ticket": "one ticking UUID ticket per inner room chunk", "force_ticks": True},
    }


def build(scratch, api):
    dependency_path = hb.classpath(PROVIDER)
    sources = [*sorted(SOURCE.glob("*.java")), hb.FIXTURE_SOURCE]
    classes = hb.compile_sources(scratch, sources, dependency_path)
    detached = hb.run_fixture(scratch, classes, os.pathsep.join((dependency_path, api.as_posix())), FIXTURE, RESULT)
    artifact = hb.package(scratch, SOURCE, ARTIFACT, MOD, PACKAGE, classes, CLASSES, ["ChunkloaderUpgradeHold"])
    compiled = hb.inspect(artifact, "dev.atmx.cmchunkhold.mixin.ChunkloaderUpgradeHold", "-v")
    hb.strict_selectors(compiled, 1)
    hb.require("cancellable=true" in compiled and 'value="HEAD"' in compiled and "CallbackInfo.cancel:" in compiled
               and "RoomUpgradeInstance;)V" in compiled, "Compiled room hold changed")
    return artifact.read_bytes(), detached


def main():
    hb.check(PROVIDER, PROVIDER_SHA)
    platform = hb.verify_platform()
    profiles = hb.verify_candidates(PROVIDER, PROVIDER_SHA, MOD)
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="cm-chunkloader-", dir=OUT) as folder:
        scratch = Path(folder)
        api = scratch / "cm-core-api.jar"
        with ZipFile(PROVIDER) as archive:
            api.write_bytes(archive.read(NESTED_API))
        hb.check(api, NESTED_API_SHA)
        hooks = inspect_native(api)
        payload, detached = build(scratch, api)
    receipt = {
        "requirements": ["CHUNK-01", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(), "dedicated_server_only": True,
        "profiles": profiles,
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, NESTED_API: NESTED_API_SHA, **platform},
        "native_hooks": hooks,
        "hold": ["HEAD AppliedHandler.handle -> cancel (insert and server-start replay)"],
        "detached": detached,
        "editable_source_sha256_lf": hb.source_pins(SOURCE),
        "minecraft_runtime": "NOT RUN",
    }
    hb.finish(OUT, ARTIFACT, payload, receipt)


if __name__ == "__main__":
    main()
