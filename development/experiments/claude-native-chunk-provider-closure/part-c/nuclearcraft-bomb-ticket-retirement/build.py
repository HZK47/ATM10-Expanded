"""Compile and verify the NuclearCraft pu_239_bomb startup ticket retirement (CHUNK-01, CHUNK-05, CHUNK-06).

Reuses the accepted part-A build helper and detached harness read-only (../../part-a/hold_build.py).
"""
from hashlib import sha256
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parents[1] / "part-a"))
import hold_build as hb  # noqa: E402

MOD = "atmxncbombretire"
ARTIFACT = "atmx-nuclearcraft-bomb-ticket-retirement-0.1.0.jar"
OUT = hb.ROOT / "testing/claude-native-chunk-provider-closure-c/nuclearcraft-bomb-ticket-retirement"
PROVIDER = hb.ROOT / "downloads/candidates/NuclearCraft-1.21.1-1.3.14.jar"
PROVIDER_SHA = "d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f"
MAIN = "igentuman.nc.NuclearCraft"
BOMB = "igentuman.nc.setup.entries.Bomb"
BE = "igentuman.nc.block_entity.bomb.Pu239BombBE"
ENTITY = "igentuman.nc.entity.PrimedFissionBombEntity"
MULTITOOL = "igentuman.nc.item.MultitoolItem"
REGISTER = "RegisterTicketControllersEvent.register:"
PACKAGE = "dev/atmx/ncbombretire"
CLASSES = ("SavedTickets", "mixin/BombTicketRetirementHold")
FIXTURE = "dev.atmx.ncbombretire.BombTicketFixture"
RESULT = "PASS NuclearCraft pu_239_bomb same-id retiring registration, repeat restart and owner isolation"


def inspect_native():
    meta = hb.mod_metadata(PROVIDER)
    hb.require((meta["modId"], meta["version"]) == ("nuclearcraft", "1.3.14"), "NuclearCraft metadata differs")
    users = [BE, ENTITY, MULTITOOL]
    hb.require(hb.ticket_users(PROVIDER) == sorted(name.replace(".", "/") for name in users),
               "A new NuclearCraft ticket authority exists")
    for name in users:
        code = hb.inspect(PROVIDER, name)
        hb.require(re.findall(r"Field (\S+\.TICKET_CONTROLLER):", code) and
                   set(re.findall(r"Field (\S+\.TICKET_CONTROLLER):", code)) == {"igentuman/nc/setup/entries/Bomb.TICKET_CONTROLLER"},
                   f"{name} uses a controller other than Bomb.TICKET_CONTROLLER")
    bomb = hb.inspect(PROVIDER, BOMB)
    hb.require("String pu_239_bomb" in hb.method(bomb, "static {};")
               and 'TicketController."<init>":(Lnet/minecraft/resources/ResourceLocation;)V' in bomb
               and "LoadingValidationCallback" not in bomb, "pu_239_bomb now has a startup validator; review the hold")
    main = hb.inspect(PROVIDER, MAIN)
    hook = hb.method(main, "private void registerTicketControllers(")
    hb.require(main.count(REGISTER) == 1 and hook.count(REGISTER) == 1 and "Bomb.TICKET_CONTROLLER:" in hook,
               "Controller registration changed")
    be = hb.inspect(PROVIDER, BE)
    on_load = hb.method(be, "public void onLoad();")
    hb.require("Field armed:Z" in on_load and "Field chunkForced:Z" in on_load and "Method forceChunk:(Z)V" in on_load
               and "Method forceChunk:(Z)V" in hb.method(be, "public void setRemoved();"),
               "Armed bomb no longer re-forces on load and releases on removal")
    fields = hb.inspect(PROVIDER, BE, "-v")
    hb.require(re.search(r"public boolean armed;\s+descriptor: Z\s+flags: \(0x0001\) ACC_PUBLIC\s+"
                         r"RuntimeVisibleAnnotations:\s+0: #\d+\(\)\s+igentuman\.nc\.util\.NBTField", fields)
               and re.search(r"private boolean chunkForced;\s+descriptor: Z\s+flags: \(0x0002\) ACC_PRIVATE\s+\n", fields),
               "Saved armed state or in-memory chunkForced flag changed")
    entity = hb.inspect(PROVIDER, ENTITY)
    hb.require("Method releaseForcedChunks:()V" in hb.method(entity, "public void remove("),
               "Blast entity no longer releases on removal")
    return {
        "controller": "nuclearcraft:pu_239_bomb (Bomb.TICKET_CONTROLLER, no native validation callback)",
        "users": {"block": f"{BE} arm/serverTick/onLoad add, setRemoved release; armed is @NBTField, chunkForced is not saved",
                  "entity": f"{ENTITY} preForceEpicenter/startSimulation add, releaseForcedChunks on remove",
                  "multitool": f"{MULTITOOL}.tickTasks add, never released (part B lease replaces it)"},
        "startup": "same-id controller with retire-all callback; live adds and releases are unchanged",
    }


def build(scratch):
    dependency_path = hb.classpath(PROVIDER)
    sources = [*sorted(SOURCE.glob("*.java")), hb.FIXTURE_SOURCE]
    classes = hb.compile_sources(scratch, sources, dependency_path)
    detached = hb.run_fixture(scratch, classes, dependency_path, FIXTURE, RESULT)
    artifact = hb.package(scratch, SOURCE, ARTIFACT, MOD, PACKAGE, classes, CLASSES, ["BombTicketRetirementHold"])
    compiled = hb.inspect(artifact, "dev.atmx.ncbombretire.mixin.BombTicketRetirementHold", "-v")
    hb.strict_selectors(compiled, 1)
    hb.require("Redirect" in compiled and "RegisterTicketControllersEvent;register(" in compiled
               and "SavedTickets.register:" in compiled, "Compiled registration redirect changed")
    return artifact.read_bytes(), detached


def main():
    hb.check(PROVIDER, PROVIDER_SHA)
    platform = hb.verify_platform()
    profiles = hb.verify_candidates(PROVIDER, PROVIDER_SHA, MOD)
    hooks = inspect_native()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="nc-bomb-", dir=OUT) as folder:
        payload, detached = build(Path(folder))
    receipt = {
        "requirements": ["CHUNK-01", "CHUNK-05", "CHUNK-06"],
        "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(), "dedicated_server_only": True,
        "profiles": profiles,
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, **platform},
        "native_hooks": hooks,
        "hold": ["Redirect NuclearCraft.registerTicketControllers -> same id with retire-all startup callback"],
        "depends_on": "nuclearcraft-multitool-preload-lease (part B) stops new multitool leaks",
        "detached": detached,
        "editable_source_sha256_lf": hb.source_pins(SOURCE),
        "minecraft_runtime": "NOT RUN",
    }
    hb.finish(OUT, ARTIFACT, payload, receipt)


if __name__ == "__main__":
    main()
