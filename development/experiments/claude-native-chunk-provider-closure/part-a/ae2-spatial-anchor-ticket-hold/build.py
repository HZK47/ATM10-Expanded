"""Compile and verify the dedicated AE2 Spatial Anchor ticket-add hold (CHUNK-01, CHUNK-04..06)."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parent))
import hold_build as hb  # noqa: E402

MOD = "atmxae2anchorhold"
ARTIFACT = "atmx-ae2-spatial-anchor-ticket-hold-0.1.0.jar"
OUT = hb.OUT_ROOT / "ae2-spatial-anchor-ticket-hold"
PROVIDER = hb.MODS / "appliedenergistics2-19.2.19.jar"
PROVIDER_SHA = "7db959595ca8734acccac51c963567460e7db9f31b145b23dea72778b692777b"
SERVICE = "appeng.server.services.ChunkLoadingService"
ANCHOR = "appeng.blockentity.spatial.SpatialAnchorBlockEntity"
LEGACY = "appeng/server/services/ChunkLoadState"
BLOCK_TICKET = ("TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;"
                "Lnet/minecraft/core/BlockPos;IIZZ)Z")
PACKAGE = "dev/atmx/ae2anchorhold"
CLASSES = ("SavedTickets", "mixin/SpatialAnchorTicketHold")
FIXTURE = "dev.atmx.ae2anchorhold.Ae2AnchorTicketFixture"
RESULT = "PASS AE2 ae2:default retirement before reattach, repeat restart and owner isolation"


def inspect_native():
    hb.require(hb.mod_metadata(PROVIDER)["modId"] == "ae2" and hb.mod_metadata(PROVIDER)["version"] == "19.2.19",
               "AE2 metadata differs")
    hb.require(hb.ticket_users(PROVIDER) == [LEGACY, SERVICE.replace(".", "/"),
                                             "appeng/server/testworld/GameTestPlotAdapter"],
               "A new AE2 ticket authority exists")
    service = hb.inspect(PROVIDER, SERVICE)
    add = hb.method(service, "public boolean forceChunk(")
    release = hb.method(service, "public boolean releaseChunk(")
    validate = hb.method(service, "public void validateTickets(")
    keep = hb.method(service, "private static void lambda$validateTickets$0(")
    hb.require(add.count(BLOCK_TICKET) == 1 and re.search(r"iconst_1\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+"
                                                          + re.escape(BLOCK_TICKET), add),
               "The anchor's sole ticking add changed")
    hb.require(release.count(BLOCK_TICKET) == 1 and re.search(r"iconst_0\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+"
                                                              + re.escape(BLOCK_TICKET), release),
               "The anchor's native release changed")
    hb.require(service.count(BLOCK_TICKET) == 2 and "getBlockTickets:" in validate and "Map.forEach:" in validate
               and "getEntityTickets:" not in service
               and "ServerLevel.getBlockEntity:" in keep and "registerChunk:" in keep and "removeAllTickets:" in keep,
               "AE2's native validator no longer keeps present anchors")
    hb.require(re.findall(r"ChunkLoadState\.(\w+):", service) == ["get", "isForceLoaded"],
               "AE2 service now drives the legacy vanilla force-load state")
    with ZipFile(PROVIDER) as archive:
        legacy_users = sorted(name for name in archive.namelist() if name.endswith(".class")
                              and b"ChunkLoadState" in archive.read(name))
    hb.require(legacy_users == [LEGACY + ".class", SERVICE.replace(".", "/") + ".class"],
               "Legacy ChunkLoadState gained a caller")
    anchor = hb.inspect(PROVIDER, ANCHOR)
    force = hb.method(anchor, "private boolean force(")
    call = force.find("ChunkLoadingService.forceChunk:")
    hb.require(force.count("ChunkLoadingService.forceChunk:") == 1 and anchor.count("ChunkLoadingService.forceChunk:") == 1
               and call < force.index("ifeq", call) < force.index("Set.add:") < force.index("updatePowerConsumption:"),
               "The anchor no longer records chunks only after a successful add")
    return {
        "controller": "ae2:default",
        "add": f"{SERVICE}.forceChunk(ServerLevel,BlockPos,ChunkPos) ticking=true forceTicks=true",
        "release": f"{SERVICE}.releaseChunk is outside the hold",
        "startup": f"{SERVICE}.validateTickets keeps tickets of anchors that still exist",
        "legacy": f"{LEGACY} setChunkForced paths have no caller; isForceLoaded only feeds AE2's random-tick mixin",
        "native_footprint": {"ticket": "NeoForge block region ticket, ticking", "force_ticks": True},
    }


def build(scratch):
    dependency_path = hb.classpath(PROVIDER)
    sources = [*sorted(SOURCE.glob("*.java")), hb.FIXTURE_SOURCE]
    classes = hb.compile_sources(scratch, sources, dependency_path)
    detached = hb.run_fixture(scratch, classes, dependency_path, FIXTURE, RESULT)
    artifact = hb.package(scratch, SOURCE, ARTIFACT, MOD, PACKAGE, classes, CLASSES, ["SpatialAnchorTicketHold"])
    compiled = hb.inspect(artifact, "dev.atmx.ae2anchorhold.mixin.SpatialAnchorTicketHold", "-v")
    hb.strict_selectors(compiled, 2)
    hb.require(compiled.count("cancellable=true") == 2 and compiled.count('value="HEAD"') == 2
               and "CallbackInfoReturnable.setReturnValue:" in compiled and "CallbackInfo.cancel:" in compiled
               and "SavedTickets.retire:" in compiled, "Compiled anchor hold changed")
    return artifact.read_bytes(), detached


def main():
    hb.check(PROVIDER, PROVIDER_SHA)
    platform = hb.verify_platform()
    profiles = hb.verify_candidates(PROVIDER, PROVIDER_SHA, MOD)
    hooks = inspect_native()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="ae2-anchor-", dir=OUT) as folder:
        payload, detached = build(Path(folder))
    receipt = {
        "requirements": ["CHUNK-01", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(), "dedicated_server_only": True,
        "profiles": profiles,
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, **platform},
        "native_hooks": hooks,
        "hold": ["HEAD forceChunk -> false", "HEAD validateTickets -> retire every saved ae2:default owner, cancel"],
        "detached": detached,
        "editable_source_sha256_lf": hb.source_pins(SOURCE),
        "minecraft_runtime": "NOT RUN",
    }
    hb.finish(OUT, ARTIFACT, payload, receipt)


if __name__ == "__main__":
    main()
