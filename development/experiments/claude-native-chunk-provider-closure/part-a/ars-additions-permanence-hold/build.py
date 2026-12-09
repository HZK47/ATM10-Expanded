"""Compile and verify the dedicated Ars Additions Ritual of Arcane Permanence hold (CHUNK-01, CHUNK-02, CHUNK-04..06)."""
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

MOD = "atmxarspermhold"
ARTIFACT = "atmx-ars-additions-permanence-hold-0.1.0.jar"
OUT = hb.OUT_ROOT / "ars-additions-permanence-hold"
PROVIDER = hb.MODS / "ars_additions-1.21.1-21.3.0.jar"
PROVIDER_SHA = "e634a3f0c39cd38007608cce1974a7c9bbad7d8202bfb6c75f17c2901f362c9b"
NOUVEAU = hb.MODS / "ars_nouveau-1.21.1-5.13.5.jar"
NOUVEAU_SHA = "f2cf7ea99cf4cb3db1aa4e02c9ef3cdc8aff6ee65eb992f7b560e99741c0b904"
DATA = "com.github.jarva.arsadditions.server.storage.ChunkLoadingData"
RITUAL = "com.github.jarva.arsadditions.common.ritual.RitualChunkLoading"
EVENTS = "com.github.jarva.arsadditions.event.ChunkLoadingEvents"
BRAZIER = "com.hollingsworth.arsnouveau.common.block.tile.RitualBrazierTile"
UUID_TICKET = "TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;IIZZ)Z"
PACKAGE = "dev/atmx/arspermhold"
MIXINS = ["ChunkLoadingDataHold", "PermanenceRitualHold"]
CLASSES = ("SavedTickets", *(f"mixin/{name}" for name in MIXINS))
FIXTURE = "dev.atmx.arspermhold.ArsPermanenceFixture"
RESULT = "PASS Ars Additions release-only flags, dropped migration add, partition retirement and owner isolation"


def call(code, flag):
    return re.search(rf"{flag}\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+" + re.escape(UUID_TICKET), code)


def inspect_native():
    meta = hb.mod_metadata(PROVIDER)
    hb.require((meta["modId"], meta["version"]) == ("ars_additions", "1.21.1-21.3.0"), "Ars Additions metadata differs")
    hb.require(hb.ticket_users(PROVIDER) == [DATA.replace(".", "/")], "A new Ars Additions ticket authority exists")
    data = hb.inspect(PROVIDER, DATA)
    update = hb.method(data, "public static boolean updateChunk(")
    login = hb.method(data, "public static void loadChunks(")
    validate = hb.method(data, "private static void validateTickets(")
    hb.require(data.count(UUID_TICKET) == 3 and update.count(UUID_TICKET) == 1 and call(update, "iload_3")
               and login.count(UUID_TICKET) == 1 and call(login, "iload_2")
               and validate.count(UUID_TICKET) == 1 and call(validate, "iconst_1"),
               "The three native ticket adds changed")
    hb.require(re.search(r"iconst_0\s+\d+: invokevirtual[^\n]+ServerLevel\.setChunkForced:\(IIZ\)Z", validate)
               and data.count("setChunkForced:") == 1 and len(re.findall(r"\d+: return\b", validate)) == 1
               and "getEntityTickets:" in validate and "removeAllTickets:(Ljava/util/UUID;)V" in validate
               and "String chunk_loading" in data,
               "Native validator shape (single return, vanilla release, ledger-owner keep) changed")
    ledger = hb.method(data, "public boolean updateChunk(java.util.UUID")
    hb.require("Set.add:" in ledger and "Set.remove:" in ledger and "Map.remove:" in ledger,
               "Ledger add/remove branch changed")
    with ZipFile(PROVIDER) as archive:
        callers = sorted(name.removesuffix(".class") for name in archive.namelist() if name.endswith(".class")
                         and (b"updateChunk" in archive.read(name) or b"loadChunks" in archive.read(name)))
    hb.require(callers == [RITUAL.replace(".", "/"), EVENTS.replace(".", "/"), DATA.replace(".", "/")],
               f"Another class now drives the ritual ledger: {callers}")
    ritual = hb.inspect(os.pathsep.join((PROVIDER.as_posix(), NOUVEAU.as_posix())), RITUAL)
    hb.require("ChunkLoadingData.updateChunk:" in hb.method(ritual, "private void setChunkLoaded(")
               and "Method setChunkLoaded:(Z)V" in hb.method(ritual, "public void onEnd(")
               and "ChunkLoadingData.countChunks:" in hb.method(ritual, "public boolean canStart(")
               and "protected void tick();" in ritual, "Ritual start, end or release path changed")
    events = hb.inspect(PROVIDER, EVENTS)
    hb.require(events.count("ChunkLoadingData.loadChunks:") == 2, "Login/logout replay changed")
    brazier = hb.method(hb.inspect(NOUVEAU, BRAZIER), "public void tick();")
    hb.require(brazier.index("RitualContext.isDone:") < brazier.index("AbstractRitual.onEnd:")
               < brazier.index("SourceUtil.takeSourceMultipleWithParticles:") < brazier.index("AbstractRitual.tryTick:"),
               "Brazier no longer ends a finished ritual before taking Source")
    return {
        "controller": "ars_additions:chunk_loading",
        "adds": [f"{DATA}.updateChunk(ServerLevel,UUID,ChunkPos,boolean) (ritual tick/status)",
                 f"{DATA}.loadChunks(MinecraftServer,UUID,boolean) (owner login replay)",
                 f"{DATA}.validateTickets version-0 migration add"],
        "release": "the same methods with add=false, RitualChunkLoading.onEnd and owner logout",
        "startup": "native validator keeps every owner still listed in the saved ledger",
        "charge": "the ritual draws Source while running (chunkloading_has_cost)",
        "native_footprint": {"ticket": "ticking UUID tickets over the ritual radius", "force_ticks": True},
    }


def build(scratch):
    dependency_path = hb.classpath(PROVIDER, NOUVEAU)
    sources = [*sorted(SOURCE.glob("*.java")), hb.FIXTURE_SOURCE]
    classes = hb.compile_sources(scratch, sources, dependency_path)
    detached = hb.run_fixture(scratch, classes, dependency_path, FIXTURE, RESULT)
    artifact = hb.package(scratch, SOURCE, ARTIFACT, MOD, PACKAGE, classes, CLASSES, MIXINS)
    data = hb.inspect(artifact, "dev.atmx.arspermhold.mixin.ChunkLoadingDataHold", "-v")
    ritual = hb.inspect(artifact, "dev.atmx.arspermhold.mixin.PermanenceRitualHold", "-v")
    hb.strict_selectors(data, 4)
    hb.strict_selectors(ritual, 2)
    hb.require(data.count("argsOnly=true") == 2 and 'value="RETURN"' in data and "Redirect" in data
               and "SavedTickets.retire:" in data and "Method net/neoforged/neoforge/common/world/chunk/TicketController"
               ".forceChunk" not in data, "Compiled ledger hold changed")
    hb.require(ritual.count("cancellable=true") == 2 and "AbstractRitual.setFinished:" in ritual
               and "CallbackInfoReturnable.setReturnValue:" in ritual and "CallbackInfo.cancel:" in ritual,
               "Compiled ritual hold changed")
    return artifact.read_bytes(), detached


def main():
    hb.check(PROVIDER, PROVIDER_SHA)
    hb.check(NOUVEAU, NOUVEAU_SHA)
    platform = hb.verify_platform()
    profiles = hb.verify_candidates(PROVIDER, PROVIDER_SHA, MOD)
    hb.verify_candidates(NOUVEAU, NOUVEAU_SHA, MOD)
    hooks = inspect_native()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="ars-permanence-", dir=OUT) as folder:
        payload, detached = build(Path(folder))
    receipt = {
        "requirements": ["CHUNK-01", "CHUNK-02", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(), "dedicated_server_only": True,
        "profiles": profiles,
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, NOUVEAU.name: NOUVEAU_SHA, **platform},
        "native_hooks": hooks,
        "hold": ["HEAD static updateChunk add -> false (release + ledger removal)",
                 "HEAD loadChunks add -> false (login replay releases only)",
                 "Redirect validateTickets migration forceChunk -> false (not called)",
                 "RETURN validateTickets -> retire every remaining saved owner",
                 "HEAD RitualChunkLoading.canStart -> false; HEAD tick -> setFinished, cancel"],
        "detached": detached,
        "editable_source_sha256_lf": hb.source_pins(SOURCE),
        "minecraft_runtime": "NOT RUN",
    }
    hb.finish(OUT, ARTIFACT, payload, receipt)


if __name__ == "__main__":
    main()
