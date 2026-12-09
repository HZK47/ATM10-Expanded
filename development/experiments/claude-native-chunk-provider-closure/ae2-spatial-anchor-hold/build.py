"""Build and verify the dedicated AE2 Spatial Anchor ticket hold (CHUNK-03..CHUNK-06). Minecraft is never launched."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import closure_build as cb  # noqa: E402

NAME = "ae2-spatial-anchor-hold"
MOD = "atmxae2anchorhold"
ARTIFACT = "atmx-ae2-spatial-anchor-hold-0.1.0.jar"
PROVIDER = cb.MODS / "appliedenergistics2-19.2.19.jar"
PROVIDER_SHA = "7db959595ca8734acccac51c963567460e7db9f31b145b23dea72778b692777b"
SERVICE = "appeng.server.services.ChunkLoadingService"
ANCHOR = "appeng.blockentity.spatial.SpatialAnchorBlockEntity"
MIXIN = "dev.atmx.ae2anchorhold.mixin.SpatialAnchorTicketMixin"
FIXTURE = "dev.atmx.ae2anchorhold.SpatialAnchorTicketFixture"
ADD = ("forceChunk(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;"
       "Lnet/minecraft/world/level/ChunkPos;)Z")
VALIDATE = "validateTickets(Lnet/minecraft/server/level/ServerLevel;Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V"
BLOCK_TICKET = "TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;IIZZ)Z"
JAVA = ("SpatialAnchorTicketRetirement.java", "SpatialAnchorTicketMixin.java", "SpatialAnchorTicketFixture.java")
TEXT = (*JAVA, f"{MOD}.mixins.json", "neoforge.mods.toml", "README.md", "build.py")
RESULT = ("PASS compiled AE2 anchor add refusal, ae2:default retirement before reattach, repeat restart "
          "and owner isolation")


def class_users(jar, *needles):
    with ZipFile(jar) as archive:
        return sorted(name.removesuffix(".class") for name in archive.namelist() if name.endswith(".class")
                      and all(needle in archive.read(name) for needle in needles))


def flag_call(code, add):
    return re.search(rf"iconst_{add}\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+" + re.escape(BLOCK_TICKET), code)


def inspect_native():
    meta = cb.mod_metadata(PROVIDER)
    cb.require((meta["modId"], meta["version"]) == ("ae2", "19.2.19"), "AE2 metadata differs")
    cb.require("String MOD_ID = \"ae2\"" in cb.inspect(PROVIDER, "appeng.core.AppEng"), "AE2 namespace differs")
    service = cb.inspect(PROVIDER, SERVICE)
    init = cb.method(service, "public appeng.server.services.ChunkLoadingService(")
    cb.require(re.search(r"ldc\s+#\d+\s+// String default\s+\d+: invokestatic[^\n]+AppEng\.makeId:[^\n]+\s+\d+: aload_0\s+"
                         r"\d+: invokespecial[^\n]+TicketController\.\"<init>\":\(Lnet/minecraft/resources/ResourceLocation;"
                         r"Lnet/neoforged/neoforge/common/world/chunk/LoadingValidationCallback;\)V", init)
               and "implements net.neoforged.neoforge.common.world.chunk.LoadingValidationCallback" in service,
               "Controller ae2:default is no longer validated by the service itself")
    # Ticket authorities in the whole provider.
    cb.require(class_users(PROVIDER, b"TicketController", b"forceChunk") == [SERVICE.replace(".", "/")],
               "A second AE2 NeoForge ticket authority exists")
    cb.require(class_users(PROVIDER, b"setChunkForced") == ["appeng/server/services/ChunkLoadState",
                                                           "appeng/server/testworld/GameTestPlotAdapter"],
               "A new vanilla force-load user exists")
    add = cb.method(service, "public boolean forceChunk(")
    release = cb.method(service, "public boolean releaseChunk(")
    cb.require("descriptor: " + ADD.removeprefix("forceChunk") in add and add.count(BLOCK_TICKET) == 1
               and flag_call(add, 1) and release.count(BLOCK_TICKET) == 1 and flag_call(release, 0)
               and service.count(BLOCK_TICKET) == 2, "AE2 sole ticking add or native release changed")
    validate = cb.method(service, "public void validateTickets(")
    keep = cb.method(service, "private static void lambda$validateTickets$0(")
    cb.require("descriptor: " + VALIDATE.removeprefix("validateTickets") in validate
               and "TicketHelper.getBlockTickets:" in validate and "Map.forEach:" in validate
               and "getEntityTickets:" not in service and "ServerLevel.getBlockEntity:" in keep
               and "SpatialAnchorBlockEntity.registerChunk:" in keep
               and "TicketHelper.removeAllTickets:(Lnet/minecraft/core/BlockPos;)V" in keep,
               "AE2 native validator no longer keeps tickets of present anchors")
    cb.require(re.findall(r"Method appeng/server/services/ChunkLoadState\.(\w+):", service) == ["get", "isForceLoaded"],
               "AE2 service now drives the legacy ChunkLoadState")
    # Legacy ChunkLoadState.forceChunk/releaseChunk: no callers anywhere in the provider.
    legacy = [name for name in class_users(PROVIDER, b"ChunkLoadState")
              if re.search(r"ChunkLoadState\.(forceChunk|releaseChunk|releaseAll):",
                           cb.inspect(PROVIDER, name.replace("/", ".")))]
    cb.require(legacy == [], f"Legacy ChunkLoadState mutation gained a caller: {legacy}")
    # Only SpatialAnchorBlockEntity.force calls the service add.
    callers = {name: cb.inspect(PROVIDER, name.replace("/", ".")).count("ChunkLoadingService.forceChunk:")
               for name in class_users(PROVIDER, b"ChunkLoadingService")}
    cb.require({k: v for k, v in callers.items() if v} == {ANCHOR.replace(".", "/"): 1},
               f"ChunkLoadingService.forceChunk callers changed: {callers}")
    anchor = cb.inspect(PROVIDER, ANCHOR)
    force = cb.method(anchor, "private boolean force(")
    call = force.index("ChunkLoadingService.forceChunk:")
    cb.require(call < force.index("ifeq", call) < force.index("Set.add:") < force.index("Method updatePowerConsumption:"),
               "Anchor no longer records chunks and charges power only after a successful add")
    power = cb.method(anchor, "private void updatePowerConsumption(")
    cb.require("bipush        80" in power and "IManagedGridNode.setIdlePowerUsage:" in power
               and anchor.count("setIdlePowerUsage:") == 1, "Anchor power formula changed")
    charging = sorted(re.match(r"  [^(]*?(\w+)\(", block).group(1)
                      for block in re.split(r"(?=^  [^ \r\n])", anchor, flags=re.M)
                      if "Method updatePowerConsumption:" in block)
    cb.require(charging == ["force", "registerChunk", "release"], f"updatePowerConsumption callers changed: {charging}")
    cb.require("Method registerChunk:" not in anchor and service.count("SpatialAnchorBlockEntity.registerChunk:") == 1,
               "registerChunk gained a caller outside the native validator")
    # NeoForge: validators run before saved tickets are reattached; removeAllTickets edits only saved trackers.
    neo = cb.inspect(cb.NEO, "net.neoforged.neoforge.common.world.chunk.ForcedChunkManager")
    restore = cb.method(neo, "public static void reinstatePersistentChunks(")
    cb.require(restore.index("gatherTicketsById") < restore.index("List.forEach") < restore.index("Method reinstatePersistentChunks:")
               and "LoadingValidationCallback.validateTickets:" in neo, "Native validation no longer precedes reattachment")
    helper = cb.inspect(cb.NEO, "net.neoforged.neoforge.common.world.chunk.TicketHelper")
    remove = cb.method(helper, "private <T extends java.lang.Comparable<? super T>> void removeAllTickets(")
    cb.require("Field saveData:" in helper and "ServerLevel" not in helper and "TicketTracker.chunks:" in remove
               and "TicketTracker.tickingChunks:" in remove and "ForcedChunksSavedData.setDirty:" in remove,
               "TicketHelper.removeAllTickets no longer edits only saved data")
    return {
        "controller": "ae2:default (AppEng.makeId(\"default\"), callback = ChunkLoadingService itself)",
        "add": f"{SERVICE}.{ADD} -> TicketController.forceChunk(level, pos, x, z, add=true, ticking=true)",
        "add_callers": [f"{ANCHOR}.force(ChunkPos)"],
        "release": f"{SERVICE}.releaseChunk (add=false, ticking=true) is outside the hold",
        "startup": f"{SERVICE}.{VALIDATE} keeps tickets of anchors still present (getBlockEntity + registerChunk)",
        "power": "updatePowerConsumption (80 + n(n+1)/2 AE/t idle) is called only from force (after a true add), "
                 "release and registerChunk (native validator); with the hold none of them charge for loading",
        "legacy": "ChunkLoadState.forceChunk/releaseChunk/releaseAll have no callers; GameTestPlotAdapter "
                  "setChunkForced is GameTest-only",
    }


def main():
    cb.verify_pairs({PROVIDER.name: PROVIDER_SHA}, mod_id=MOD)
    cb.check(PROVIDER, PROVIDER_SHA)
    hooks = inspect_native()
    with cb.scratch_dir(NAME) as folder:
        scratch = Path(folder)
        artifact, classes, cp = cb.compile_package(SOURCE, scratch, JAVA, MOD, ARTIFACT, extra_classpath=(PROVIDER,))
        with ZipFile(artifact) as archive:
            names = sorted(archive.namelist())
        cb.require(names == sorted(["META-INF/neoforge.mods.toml", f"{MOD}.mixins.json",
                                    "dev/atmx/ae2anchorhold/SpatialAnchorTicketRetirement.class",
                                    "dev/atmx/ae2anchorhold/mixin/SpatialAnchorTicketMixin.class"]),
                   f"Unexpected JAR content: {names}")
        compiled = cb.inspect(artifact, MIXIN, "-v")
        cb.require(compiled.count("require=1") == 2 and compiled.count("allow=1") == 2
                   and compiled.count("cancellable=true") == 2 and compiled.count('value="HEAD"') == 2
                   and compiled.count("remap=false") == 5 and ADD in compiled and VALIDATE in compiled
                   and "CallbackInfoReturnable.setReturnValue:" in compiled and "CallbackInfo.cancel:" in compiled
                   and "SpatialAnchorTicketRetirement.retire:" in compiled
                   and "Lappeng/server/services/ChunkLoadingService;" in compiled,
                   "Compiled AE2 hold selectors changed")
        detached = cb.run_fixture(scratch, artifact, classes, cp, FIXTURE, RESULT)
        payload = artifact.read_bytes()
    receipt = {
        "requirements": ["CHUNK-03", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "mod_id": MOD, "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(),
        "dedicated_server_only": True,
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, cb.COORDINATOR: cb.COORDINATOR_SHA},
        "native_facts": hooks,
        "hooks": [f"{SERVICE}.{ADD} HEAD cancellable -> setReturnValue(false)",
                  f"{SERVICE}.{VALIDATE} HEAD cancellable -> retire every block and entity owner of ae2:default, cancel"],
        "editable_source_sha256_lf": {name: sha256(cb.normalized(SOURCE, name)).hexdigest() for name in TEXT},
        "detached": detached,
        "detached_cases": [
            "compiled forceChunk handler cancels with return value false",
            "unheld native validator dereferences the level for a saved anchor (keeps present anchors)",
            "real ForcedChunkManager.reinstatePersistentChunks(null, ...) with the compiled validator handler retires "
            "ticking and non-ticking block owners and an entity owner before reattachment",
            "second save, load and restart does not replay retired tickets",
            "foreign controller block and entity tickets, vanilla forced chunk and another dimension retained",
        ],
    }
    cb.write_outputs(NAME, {ARTIFACT: payload}, receipt)
    print(RESULT)


if __name__ == "__main__":
    main()
