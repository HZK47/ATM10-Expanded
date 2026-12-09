"""Compile and verify the PneumaticCraft drone/controller chunkloader hold (CHUNK-01, CHUNK-04..06).

Reuses the accepted part-A build helper and detached harness read-only (../../part-a/hold_build.py).
"""
from hashlib import sha256
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parents[1] / "part-a"))
import hold_build as hb  # noqa: E402

MOD = "atmxpncdronehold"
ARTIFACT = "atmx-pneumaticcraft-drone-chunkload-hold-0.1.0.jar"
OUT = hb.ROOT / "testing/claude-native-chunk-provider-closure-c/pneumaticcraft-drone-chunkload-hold"
PROVIDER = hb.MODS / "pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar"
PROVIDER_SHA = "03fa26883002b4252ec669a277b6fecf3367284e333a2165178fd236056f0b15"
CONFIG = "config/pneumaticcraft-common.toml"
CONFIG_SHA = "a619019a9583d3167483ce166a0ecaf879a1db47e343cb611c2d0ecab87de899"
LOADER = "me.desht.pneumaticcraft.common.util.chunkloading.DynamicChunkLoader"
FORCED = "me.desht.pneumaticcraft.common.util.chunkloading.ForcedChunks"
DRONE = "me.desht.pneumaticcraft.common.entity.drone.DroneEntity"
CONTROLLER = "me.desht.pneumaticcraft.common.block.entity.drone.ProgrammableControllerBlockEntity"
GATE = "Method shouldLoadChunk:(Lnet/minecraft/server/MinecraftServer;Lnet/minecraft/world/level/ChunkPos;)Z"
REGISTER = "RegisterTicketControllersEvent.register:"
PACKAGE = "dev/atmx/pncdronehold"
MIXINS = ["DynamicChunkLoaderHold", "ForcedChunksRetirementHold"]
CLASSES = ("SavedTickets", *(f"mixin/{name}" for name in MIXINS))
FIXTURE = "dev.atmx.pncdronehold.DroneChunkloadFixture"
RESULT = "PASS PneumaticCraft drone and controller same-id retiring registration, repeat restart and owner isolation"


def verify_config():
    """No supported switch disables online chunk loading: only the offline grace and navigation exist."""
    with ZipFile(hb.ROOT / "downloads/ServerFiles-8.6.zip") as original:
        raw = original.read(CONFIG)
    hb.require(sha256(raw).hexdigest() == CONFIG_SHA, "Upstream PneumaticCraft config changed")
    keys = []

    def walk(table, prefix=""):
        for key, value in table.items():
            if isinstance(value, dict):
                walk(value, f"{prefix}{key}.")
            elif "chunk" in key.lower():
                keys.append(prefix + key)
    walk(tomllib.loads(raw.decode()))
    hb.require(sorted(keys) == ["drones.allow_navigate_to_unloaded_chunks", "drones.chunkload_offline_time"],
               f"PneumaticCraft chunk config keys changed: {keys}")
    return keys


def inspect_native():
    meta = hb.mod_metadata(PROVIDER)
    hb.require((meta["modId"], meta["version"]) == ("pneumaticcraft", "8.2.24"), "PneumaticCraft metadata differs")
    hb.require(hb.ticket_users(PROVIDER) == [LOADER.replace(".", "/")], "A new PneumaticCraft ticket authority exists")
    loader = hb.inspect(PROVIDER, LOADER)
    update = hb.method(loader, "public void updateLoadedChunks(")
    first, second = (m.start() for m in re.finditer(re.escape(GATE), update))
    hb.require(loader.count(GATE) == 2 and update.count(GATE) == 2
               and first < update.index("Set.add:") < second < update.index("Method setChunkLoaded:")
               < update.index("Iterator.remove:"), "shouldLoadChunk is no longer the single admission test")
    adds = re.findall(r"iload_3\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+TicketController\.forceChunk:", loader)
    hb.require(len(adds) == 2 and loader.count("TicketController.forceChunk:") == 2
               and re.search(r"iconst_0\s+\d+: invokevirtual[^\n]+Method setChunkLoaded:",
                             hb.method(loader, "private void lambda$unloadAll$0(")),
               "Ticking add/release or unloadAll changed")
    for owner in (DRONE, CONTROLLER):
        code = hb.inspect(PROVIDER, owner)
        hb.require("DynamicChunkLoader.updateLoadedChunks:" in code and "DynamicChunkLoader.shouldLoadChunk" not in code,
                   f"{owner} no longer drives loading only through updateLoadedChunks")
    forced = hb.inspect(PROVIDER, FORCED)
    register = hb.method(forced, "public void registerTicketController(")
    hb.require(register.count(REGISTER) == 2 and forced.count(REGISTER) == 2
               and register.count('TicketController."<init>":(Lnet/minecraft/resources/ResourceLocation;)V') == 2
               and "String programmable_controller" in register and "String drone_controller" in register
               and "LoadingValidationCallback" not in forced, "PneumaticCraft controller registration changed")
    return {
        "controllers": ["pneumaticcraft:programmable_controller (block owner)", "pneumaticcraft:drone_controller (entity owner)"],
        "add": f"{LOADER}.updateLoadedChunks -> setChunkLoaded(true) for each 3x3 chunk accepted by shouldLoadChunk",
        "admission": "shouldLoadChunk = owner not logged out longer than chunkload_offline_time AND subject predicate",
        "release": "updateLoadedChunks rejects -> setChunkLoaded(false); unloadAll on removal",
        "startup": "neither controller has a validation callback: saved tickets are reattached on every start",
        "native_footprint": {"ticket": "ticking 3x3 per drone or controller", "force_ticks": True},
    }


def build(scratch):
    dependency_path = hb.classpath(PROVIDER)
    sources = [*sorted(SOURCE.glob("*.java")), hb.FIXTURE_SOURCE]
    classes = hb.compile_sources(scratch, sources, dependency_path)
    detached = hb.run_fixture(scratch, classes, dependency_path, FIXTURE, RESULT)
    artifact = hb.package(scratch, SOURCE, ARTIFACT, MOD, PACKAGE, classes, CLASSES, MIXINS)
    gate = hb.inspect(artifact, "dev.atmx.pncdronehold.mixin.DynamicChunkLoaderHold", "-v")
    hb.strict_selectors(gate, 1)
    hb.require("cancellable=true" in gate and 'value="HEAD"' in gate and "CallbackInfoReturnable.setReturnValue:" in gate,
               "Compiled admission hold changed")
    registration = hb.inspect(artifact, "dev.atmx.pncdronehold.mixin.ForcedChunksRetirementHold", "-v")
    hb.require(registration.count("require=2") == 1 and registration.count("allow=2") == 1 and "Redirect" in registration
               and "SavedTickets.register:" in registration, "Compiled registration redirect changed")
    return artifact.read_bytes(), detached


def main():
    hb.check(PROVIDER, PROVIDER_SHA)
    platform = hb.verify_platform()
    profiles = hb.verify_candidates(PROVIDER, PROVIDER_SHA, MOD)
    config_keys = verify_config()
    hooks = inspect_native()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="pnc-drone-", dir=OUT) as folder:
        payload, detached = build(Path(folder))
    receipt = {
        "requirements": ["CHUNK-01", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(), "dedicated_server_only": True,
        "profiles": profiles,
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, **platform},
        "upstream_config": {"path": CONFIG, "sha256": CONFIG_SHA, "chunk_keys": config_keys,
                            "online_switch": "none"},
        "native_hooks": hooks,
        "hold": ["HEAD DynamicChunkLoader.shouldLoadChunk -> false (release-only)",
                 "Redirect both ForcedChunks registrations -> same ids with retire-all startup callbacks"],
        "detached": detached,
        "editable_source_sha256_lf": hb.source_pins(SOURCE),
        "minecraft_runtime": "NOT RUN",
    }
    hb.finish(OUT, ARTIFACT, payload, receipt)


if __name__ == "__main__":
    main()
