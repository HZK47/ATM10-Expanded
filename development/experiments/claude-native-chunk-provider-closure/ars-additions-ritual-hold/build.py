"""Compile and verify the Ars Additions Ritual of Arcane Permanence chunk hold (CHUNK-03..CHUNK-06).

Offline only: verifies the four Integrated.209 package pairs and provider pins, asserts the native bytecode facts
with javap, compiles against the pinned NeoForge 21.1.266 profile, checks the compiled Mixin annotations, runs the
detached fixture and writes the receipt under testing/claude-native-chunk-provider-closure/. Minecraft is never run.
"""
from hashlib import sha256
import os
from pathlib import Path
import re
import sys
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import closure_build as cb  # noqa: E402

NAME = "ars-additions-ritual-hold"
MOD = "atmxarsaddchunkhold"
ARTIFACT = "atmx-ars-additions-ritual-hold-0.1.0.jar"
ADDITIONS = cb.MODS / "ars_additions-1.21.1-21.3.0.jar"
ADDITIONS_SHA = "e634a3f0c39cd38007608cce1974a7c9bbad7d8202bfb6c75f17c2901f362c9b"
NOUVEAU = cb.MODS / "ars_nouveau-1.21.1-5.13.5.jar"
NOUVEAU_SHA = "f2cf7ea99cf4cb3db1aa4e02c9ef3cdc8aff6ee65eb992f7b560e99741c0b904"
# Fixture-only: RitualBrazierTile implements GeoBlockEntity, so the detached run needs the pinned GeckoLib.
GECKOLIB = cb.MODS / "geckolib-neoforge-1.21.1-4.9.3.jar"
GECKOLIB_SHA = "20a1995e4074f387ff549e2c57ea79dd7d41ee83c6afb9dd6a6e840e592d1c47"
FML = cb.LIBRARIES / "net/neoforged/fancymodloader/loader/4.0.45/loader-4.0.45.jar"
# Sibling part-a hold with overlapping hooks (its @Redirect would collide with ours); the two must never ship together.
CONFLICTING_MOD = "atmxarspermhold"
DATA = "com.github.jarva.arsadditions.server.storage.ChunkLoadingData"
RITUAL = "com.github.jarva.arsadditions.common.ritual.RitualChunkLoading"
EVENTS = "com.github.jarva.arsadditions.event.ChunkLoadingEvents"
ABSTRACT = "com.hollingsworth.arsnouveau.api.ritual.AbstractRitual"
BRAZIER = "com.hollingsworth.arsnouveau.common.block.tile.RitualBrazierTile"
BRAZIER_BLOCK = "com.hollingsworth.arsnouveau.common.block.RitualBrazierBlock"
FORCE = "TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;IIZZ)Z"
UPDATE = "updateChunk(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;Lnet/minecraft/world/level/ChunkPos;Z)Z"
LOAD = "loadChunks(Lnet/minecraft/server/MinecraftServer;Ljava/util/UUID;Z)V"
VALIDATE = ("validateTickets(Lnet/minecraft/server/level/ServerLevel;"
            "Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V")
MIXINS = {"ChunkLoadingDataMixin": 4, "RitualChunkLoadingMixin": 3}
JAVA = ("RitualChunkHold.java", *(f"{name}.java" for name in MIXINS), "ArsAdditionsRitualHoldFixture.java")
TEXT = (*JAVA, f"{MOD}.mixins.json", "neoforge.mods.toml", "README.md", "build.py")
FIXTURE = "dev.atmx.arsaddchunkhold.ArsAdditionsRitualHoldFixture"
RESULT = ("PASS compiled add refusals, release pass-through, migration drop, partition retirement,"
          " owner isolation and server ritual finish")


def flagged_add(code, flag):
    return re.search(rf"{flag}\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+" + re.escape(FORCE), code)


def inspect_native():
    meta = cb.mod_metadata(ADDITIONS)
    cb.require((meta["modId"], meta["version"]) == ("ars_additions", "1.21.1-21.3.0"), "Ars Additions metadata differs")
    with ZipFile(NOUVEAU) as archive:
        nouveau_meta = archive.read("META-INF/neoforge.mods.toml").decode()
        manifest = archive.read("META-INF/MANIFEST.MF").decode()
    cb.require('modId="ars_nouveau"' in nouveau_meta and 'version="${file.jarVersion}"' in nouveau_meta
               and "Implementation-Version: 5.13.5" in manifest.splitlines(),
               "Ars Nouveau version no longer resolves from Implementation-Version 5.13.5")
    fml = cb.inspect(FML, "net.neoforged.fml.loading.moddiscovery.ModFile")
    cb.require("Attributes$Name.IMPLEMENTATION_VERSION" in fml and "String jarVersion" in fml,
               "FML no longer substitutes ${file.jarVersion} from the manifest")
    with ZipFile(ADDITIONS) as archive:
        classes = {n: archive.read(n) for n in archive.namelist() if n.endswith(".class")}
    forcing = sorted(n for n, b in classes.items() if b"forceChunk" in b and b"TicketController" in b)
    cb.require(forcing == [DATA.replace(".", "/") + ".class"], f"A new Ars Additions ticket authority exists: {forcing}")
    callers = sorted(n for n, b in classes.items() if b"updateChunk" in b or b"loadChunks" in b)
    cb.require(callers == sorted(c.replace(".", "/") + ".class" for c in (RITUAL, EVENTS, DATA)),
               f"Another class now drives the ritual ledger: {callers}")

    data = cb.inspect(ADDITIONS, DATA)
    init = cb.method(data, "static {};")
    cb.require('String chunk_loading' in init and "ArsAdditions.prefix:" in init
               and "InvokeDynamic #" in init and "validateTickets:()Lnet/neoforged/neoforge/common/world/chunk/"
               "LoadingValidationCallback;" in init
               and 'TicketController."<init>":(Lnet/minecraft/resources/ResourceLocation;Lnet/neoforged/neoforge/'
                   'common/world/chunk/LoadingValidationCallback;)V' in init
               and "putstatic" in init and "Field TICKET_CONTROLLER:" in init,
               "TICKET_CONTROLLER is no longer ars_additions:chunk_loading with the native validator")
    update = cb.method(data, "public static boolean updateChunk(")
    cb.require("descriptor: (Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;Lnet/minecraft/world/level/"
               "ChunkPos;Z)Z" in update and update.count(FORCE) == 1 and flagged_add(update, "iload_3")
               and update.index("Method updateChunk:(Ljava/util/UUID;Lnet/minecraft/world/level/ChunkPos;Z)Z")
               < update.index(FORCE), "Static updateChunk no longer records the ledger before the ticket")
    load = cb.method(data, "public static void loadChunks(")
    cb.require("descriptor: (Lnet/minecraft/server/MinecraftServer;Ljava/util/UUID;Z)V" in load
               and load.count(FORCE) == 1 and flagged_add(load, "iload_2"), "loadChunks replay changed")
    validate = cb.method(data, "private static void validateTickets(")
    cb.require("descriptor: (Lnet/minecraft/server/level/ServerLevel;Lnet/neoforged/neoforge/common/world/chunk/"
               "TicketHelper;)V" in validate and validate.count(FORCE) == 1 and flagged_add(validate, "iconst_1")
               and re.search(r"iconst_0\s+\d+: invokevirtual[^\n]+ServerLevel\.setChunkForced:\(IIZ\)Z", validate)
               and validate.index("Field version:I") < validate.index("setChunkForced:") < validate.index(FORCE)
               < validate.index("putfield") < validate.index("Method setDirty:()V")
               < validate.index("TicketHelper.getEntityTickets:") < validate.index("Map.containsKey:")
               < validate.index("TicketHelper.removeAllTickets:(Ljava/util/UUID;)V")
               and "getBlockTickets:" not in validate
               and len(re.findall(r"\d+: return\b", validate)) == 1 and data.count(FORCE) == 3,
               "Native validator shape (migration, single return, ledger-owner keep) changed")
    events = cb.inspect(ADDITIONS, EVENTS)
    cb.require(events.count("ChunkLoadingData.loadChunks:") == 2, "Login/logout replay changed")

    both = os.pathsep.join((ADDITIONS.as_posix(), NOUVEAU.as_posix()))
    ritual = cb.inspect(both, RITUAL)
    cb.require(f"extends {ABSTRACT}" in ritual, "RitualChunkLoading no longer extends AbstractRitual")
    can_start = cb.method(ritual, "public boolean canStart(")
    on_start = cb.method(ritual, "public void onStart(")
    tick = cb.method(ritual, "protected void tick();")
    on_end = cb.method(ritual, "public void onEnd();")
    status = cb.method(ritual, "public void onStatusChanged(")
    destroy = cb.method(ritual, "public void onDestroy();")
    loaded = cb.method(ritual, "private void setChunkLoaded(")
    consumes = cb.method(ritual, "public boolean consumesSource();")
    cb.require("descriptor: (Lnet/minecraft/world/entity/player/Player;)Z" in can_start
               and "Level.isClientSide:Z" in can_start and "chunkloading_player_limit" in can_start
               and "ChunkLoadingData.countChunks:" in can_start, "Ritual start gate changed")
    cb.require("AbstractRitual.onStart:" in on_start and on_start.index("Method consumesSource:()Z")
               < on_start.index("Method setNeedsSource:(Z)V"), "Ritual start no longer requests Source")
    cb.require("descriptor: ()V" in tick and "Level.isClientSide:Z" in tick and "Method needsSourceNow:()Z" in tick
               and "Method setChunkLoaded:(Z)V" in tick and "Method consumesSource:()Z" in tick,
               "Ritual tick changed")
    cb.require(on_end.index("AbstractRitual.onEnd:") < on_end.index("iconst_0") < on_end.index("Method setChunkLoaded:(Z)V")
               and "Method setChunkLoaded:(Z)V" in status and "Method onEnd:()V" in destroy
               and "ChunkLoadingData.updateChunk:(Lnet/minecraft/server/level/ServerLevel;" in loaded
               and "Field activatedPlayer:" in loaded and "descriptor: ()Z" in consumes
               and "chunkloading_has_cost" in consumes and "Method getSourceCost:()I" not in consumes,
               "Ritual end, release or charge path changed")

    abstract = cb.inspect(NOUVEAU, ABSTRACT)
    try_tick = cb.method(abstract, "public void tryTick(")
    cb.require(try_tick.index("RitualContext.isDone:Z") < try_tick.index("Method tick:()V")
               and "RitualContext.isDone:Z" in cb.method(abstract, "public void setFinished();")
               and "RitualContext.isDone:Z" in cb.method(abstract, "public void onEnd();")
               and "Field tile:" in cb.method(abstract, "public net.minecraft.world.level.Level getWorld();"),
               "AbstractRitual tick/finish contract changed")
    brazier = cb.inspect(NOUVEAU, BRAZIER)
    btick = cb.method(brazier, "public void tick();")
    cb.require(btick.index("RitualContext.isDone:Z") < btick.index("AbstractRitual.onEnd:")
               < btick.index("AbstractRitual.consumesSource:") < btick.index("AbstractRitual.needsSourceNow:")
               < btick.index("SourceUtil.takeSourceMultipleWithParticles:") < btick.index("AbstractRitual.tryTick:"),
               "Brazier no longer ends a finished ritual before any Source check")
    start = cb.method(brazier, "public void startRitual(net.minecraft.world.entity.player.Player);")
    cb.require(start.index("AbstractRitual.canStart:") < start.index("AbstractRitual.onStart:"),
               "Brazier start no longer gates on canStart")
    set_ritual = cb.method(brazier, "public void setRitual(")
    block = cb.method(cb.inspect(NOUVEAU, BRAZIER_BLOCK), "public net.minecraft.world.level.block.state.BlockState "
                      "playerWillDestroy(")
    cb.require("ItemEntity" not in set_ritual
               and block.index("AbstractRitual.onDestroy:") < block.index("AbstractRitual.isRunning:")
               < block.index("AbstractRitual.isDone:") < block.index("RitualRegistry.getRitualItemMap:"),
               "Tablet return paths changed; review the placed-tablet finding")

    neo = cb.inspect(cb.NEO, "net.neoforged.neoforge.common.world.chunk.ForcedChunkManager")
    restore = cb.method(neo, "public static void reinstatePersistentChunks(")
    cb.require(restore.index("gatherTicketsById") < restore.index("List.forEach")
               < restore.index("Method reinstatePersistentChunks:") and "LoadingValidationCallback.validateTickets:" in neo,
               "Native validation no longer precedes saved attachment")
    helper = cb.inspect(cb.NEO, "net.neoforged.neoforge.common.world.chunk.TicketHelper")
    remove_all = cb.method(helper, "private <T extends java.lang.Comparable<? super T>> void removeAllTickets(")
    cb.require("TicketTracker.chunks:" in remove_all and "TicketTracker.tickingChunks:" in remove_all
               and "ForcedChunksSavedData.setDirty:(Z)V" in remove_all and "ServerChunkCache" not in helper
               and "Field blockTickets:" not in remove_all and "Field entityTickets:" not in remove_all,
               "TicketHelper.removeAllTickets no longer mutates only the saved trackers")
    return {
        "controller": "ars_additions:chunk_loading (ChunkLoadingData.TICKET_CONTROLLER, native validator callback)",
        "adds": [f"{DATA}.{UPDATE} (ritual tick/status; ledger then forceChunk(add, forceTicks=true))",
                 f"{DATA}.{LOAD} (owner login replay of the saved ledger)",
                 f"{DATA}.{VALIDATE} version-0 migration forceChunk(true, true)"],
        "release": "same static methods with add=false: RitualChunkLoading.onEnd/onDestroy/needsSourceNow, owner logout",
        "startup": "native validator keeps entity owners still listed in the saved ledger; single return",
        "charge": "RitualBrazierTile takes Source when consumesSource() (chunkloading_has_cost) and needsSourceNow()",
        "brazier_order": "isDone -> onEnd precedes consumesSource/needsSourceNow/takeSource/tryTick",
        "placed_tablet": "setRitual drops nothing; playerWillDestroy returns the tablet only if !isRunning && !isDone "
                         "after onDestroy, and RitualChunkLoading.onDestroy calls onEnd (sets isDone)",
        "ars_nouveau_version": "version=${file.jarVersion}; FML 4.0.45 ModFile reads Implementation-Version 5.13.5",
    }


def check_compiled(artifact):
    data = cb.inspect(artifact, "dev.atmx.arsaddchunkhold.mixin.ChunkLoadingDataMixin", "-v")
    ritual = cb.inspect(artifact, "dev.atmx.arsaddchunkhold.mixin.RitualChunkLoadingMixin", "-v")
    for code, count in ((data, MIXINS["ChunkLoadingDataMixin"]), (ritual, MIXINS["RitualChunkLoadingMixin"])):
        cb.require(code.count("require=1") == count and code.count("allow=1") == count
                   and code.count("remap=false") >= count + 1, "Compiled selectors are not strict")
    cb.require(data.count("cancellable=true") == 2 and data.count('value="HEAD"') == 2
               and data.count('value="RETURN"') == 1 and data.count('value="INVOKE"') == 1
               and all(f'"{target}"' in data for target in (UPDATE, LOAD, VALIDATE))
               and '"Lnet/neoforged/neoforge/common/world/chunk/TicketController;forceChunk(Lnet/minecraft/server/'
                   'level/ServerLevel;Ljava/util/UUID;IIZZ)Z"' in data
               and "Redirect" in data and "RitualChunkHold.retire:" in data and "RitualChunkHold.refusesAdd:" in data
               and "CallbackInfoReturnable.setReturnValue:" in data and "CallbackInfo.cancel:" in data
               and "TicketController.forceChunk:" not in data,
               "Compiled ChunkLoadingData hold changed")
    cb.require(ritual.count("cancellable=true") == 3 and ritual.count('value="HEAD"') == 3
               and all(f'"{target}"' in ritual for target in
                       ("canStart(Lnet/minecraft/world/entity/player/Player;)Z", "consumesSource()Z", "tick()V"))
               and "RitualChunkHold.onServer:" in ritual and "RitualChunkHold.finishOnServer:" in ritual
               and "AbstractRitual.getWorld:" in ritual and "CallbackInfo.cancel:" in ritual
               and ritual.count("CallbackInfoReturnable.setReturnValue:") >= 1,
               "Compiled ritual hold changed")


def main():
    locks = cb.verify_pairs({ADDITIONS.name: ADDITIONS_SHA, NOUVEAU.name: NOUVEAU_SHA,
                             GECKOLIB.name: GECKOLIB_SHA}, mod_id=MOD)
    for version, lock in locks.items():
        rows = (*lock["additions"], *lock.get("replacements", ()))
        cb.require(not any(row.get("mod_id") == CONFLICTING_MOD for row in rows),
                   f"Conflicting {CONFLICTING_MOD} already packaged: {version}")
    cb.check(ADDITIONS, ADDITIONS_SHA)
    cb.check(NOUVEAU, NOUVEAU_SHA)
    cb.check(GECKOLIB, GECKOLIB_SHA)
    hooks = inspect_native()
    with cb.scratch_dir(NAME) as folder:
        artifact, classes, cp = cb.compile_package(SOURCE, folder, JAVA, MOD, ARTIFACT,
                                                    (ADDITIONS, NOUVEAU, GECKOLIB))
        with ZipFile(artifact) as archive:
            names = sorted(archive.namelist())
        cb.require(names == sorted(["META-INF/neoforge.mods.toml", f"{MOD}.mixins.json",
                                    "dev/atmx/arsaddchunkhold/RitualChunkHold.class",
                                    *(f"dev/atmx/arsaddchunkhold/mixin/{n}.class" for n in MIXINS)]),
                   f"Unexpected archive entries: {names}")
        check_compiled(artifact)
        detached = cb.run_fixture(folder, artifact, classes, cp, FIXTURE, RESULT)
        payload = Path(artifact).read_bytes()
    receipt = {
        "requirements": ["CHUNK-03", "CHUNK-04", "CHUNK-05", "CHUNK-06", "no charge without capability"],
        "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(), "mod_id": MOD,
        "dedicated_server_only": True,
        "native_provider_sha256": {ADDITIONS.name: ADDITIONS_SHA, NOUVEAU.name: NOUVEAU_SHA,
                                   GECKOLIB.name: GECKOLIB_SHA, FML.name: cb.digest(FML), cb.COORDINATOR: cb.COORDINATOR_SHA},
        "native_hooks": hooks,
        "hold": [f"(a) HEAD {DATA}.{UPDATE}: add -> return false (no ledger entry, no ticket); release passes",
                 f"(b) HEAD {DATA}.{LOAD}: load -> cancel; logout release passes",
                 f"(c) Redirect the single {FORCE} in {DATA}.{VALIDATE} -> false (not called)",
                 f"(d) RETURN {DATA}.{VALIDATE}: retire every remaining entity and block owner of the partition",
                 f"(e) HEAD {RITUAL}.canStart(Player)Z: server -> false",
                 f"(f) HEAD {RITUAL}.consumesSource()Z -> false",
                 f"(g) HEAD {RITUAL}.tick()V: server -> setFinished(), cancel"],
        "conflicts_with": f"{CONFLICTING_MOD} (part-a ars-additions-permanence-hold): same targets, colliding @Redirect",
        "detached": detached,
        "detached_cases": [
            "compiled static handlers invoked directly: add refused with false, release and logout pass, "
            "login replay cancelled, migration redirect returns false with null controller and level",
            "real NeoForge reinstatePersistentChunks(null, ...) with the RETURN handler retires entity and block "
            "tickets of ars_additions:chunk_loading, including owners the native validator keeps; repeat restart clean",
            "foreign controller entity/block tickets, vanilla /forceload and another dimension retained",
            "validator view stays a copy; removal mutates saved trackers only",
            "real RitualChunkLoading: no world -> unchanged; server level -> setFinished, isDone, not running, "
            "native tryTick returns; client level not treated as server"],
        "editable_source_sha256_lf": {name: sha256(cb.normalized(SOURCE, name)).hexdigest() for name in TEXT},
    }
    cb.write_outputs(NAME, {ARTIFACT: payload}, receipt)
    print(detached.splitlines()[-1])


if __name__ == "__main__":
    main()
