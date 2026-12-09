"""Compile and verify the dedicated Steve's Carts chunk loader module hold (CHUNK-01, CHUNK-04..06)."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parent))
import hold_build as hb  # noqa: E402

MOD = "atmxsccarthold"
ARTIFACT = "atmx-steves-carts-chunk-loader-hold-0.1.0.jar"
OUT = hb.OUT_ROOT / "steves-carts-chunk-loader-hold"
PROVIDER = hb.MODS / "stevescarts-1.21-1.2.18-neoforge.jar"
PROVIDER_SHA = "43f3a051fcb6d3a51aa84ec506bdd2599c7760f7b3e3333e3c9e07a474ad250d"
CART = "vswe.stevescarts.entities.EntityMinecartModular"
MODULE = "vswe.stevescarts.modules.addons.ModuleChunkLoader"
HELPER = "vswe.stevescarts.helpers.ForceChunkHelper"
ENTITY_TICKET = ("TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;"
                 "Lnet/minecraft/world/entity/Entity;IIZZ)Z")
PACKAGE = "dev/atmx/sccarthold"
MIXINS = ["CartTicketHold", "ChunkLoaderModuleHold", "TicketControllerHold"]
CLASSES = ("SavedTickets", *(f"mixin/{name}" for name in MIXINS))
FIXTURE = "dev.atmx.sccarthold.CartTicketFixture"
RESULT = "PASS Steve's Carts same-id retiring registration, repeat restart and owner isolation"


def ticket_call(code, add):
    return re.search(rf"iconst_{add}\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+" + re.escape(ENTITY_TICKET), code)


def inspect_native():
    meta = hb.mod_metadata(PROVIDER)
    hb.require((meta["modId"], meta["version"]) == ("stevescarts", "1.2.18"), "Steve's Carts metadata differs")
    hb.require(hb.ticket_users(PROVIDER) == [CART.replace(".", "/")], "A new Steve's Carts ticket authority exists")
    cart = hb.inspect(PROVIDER, CART)
    gate = hb.method(cart, "public void updateTicket(boolean);")
    adds = [name for name in ("1", "2", "3")
            if ticket_call(hb.method(cart, f"private void lambda$updateTicket${name}("), 1)]
    releases = [name for name in ("1", "2", "3")
                if ticket_call(hb.method(cart, f"private void lambda$updateTicket${name}("), 0)]
    hb.require(cart.count(ENTITY_TICKET) == 3 and adds == ["2"] and releases == ["1", "3"]
               and re.search(r"iload_1\s+\d+: ifne", gate), "updateTicket(boolean) is no longer the sole add gate")
    hb.require(cart.count("Method updateTicket:(Z)V") == 3
               and "iconst_0" in hb.method(cart, "public void dropChunkLoading();"),
               "Cart ticket entry points changed")
    with ZipFile(PROVIDER) as archive:
        writers = sorted(name for name in archive.namelist() if name.endswith(".class")
                         and (b"updateTicket" in archive.read(name) or b"setChunkLoading" in archive.read(name)))
    hb.require(writers == [CART.replace(".", "/") + ".class", MODULE.replace(".", "/") + ".class"],
               "Another class now drives cart tickets or the module flag")
    module = hb.inspect(PROVIDER, MODULE)
    setter = hb.method(module, "public void setChunkLoading(boolean);")
    hb.require(module.count("EntityData.set:") == 1 and "EntityData.set:" in setter
               and "private final vswe.stevescarts.polylib.EntityData<java.lang.Boolean> loadingChunk;" in module
               and "iconst_5" in hb.method(module, "public int getConsumption(boolean);")
               and "Method setChunkLoading:(Z)V" in hb.method(module, "protected void load("),
               "The module flag has another writer or its surcharge changed")
    helper = hb.inspect(PROVIDER, HELPER)
    register = hb.method(helper, "public static void registerTicketController(")
    hb.require(register.count("RegisterTicketControllersEvent.register:") == 1
               and "TicketController.\"<init>\":(Lnet/minecraft/resources/ResourceLocation;)V" in helper
               and "LoadingValidationCallback" not in helper,
               "Steve's Carts now registers a startup validator; review the retiring registration")
    return {
        "controller": "stevescarts:ticket_controller",
        "add": f"{CART}.updateTicket(true) -> 3x3 entity tickets, ticking, forceTicks (lambda$updateTicket$2)",
        "release": f"{CART}.updateTicket(false) / range moves (lambda $1, $3) remain native",
        "startup": "native controller has no validation callback: saved cart tickets are reinstated on every start",
        "charge": f"{MODULE} adds 5 fuel per tick while its saved ChunkLoading flag is true",
        "native_footprint": {"ticket": "nine ticking UUID tickets around the cart", "force_ticks": True},
    }


def build(scratch):
    dependency_path = hb.classpath(PROVIDER)
    sources = [*sorted(SOURCE.glob("*.java")), hb.FIXTURE_SOURCE]
    classes = hb.compile_sources(scratch, sources, dependency_path)
    detached = hb.run_fixture(scratch, classes, dependency_path, FIXTURE, RESULT)
    artifact = hb.package(scratch, SOURCE, ARTIFACT, MOD, PACKAGE, classes, CLASSES, MIXINS)
    compiled = {name: hb.inspect(artifact, f"dev.atmx.sccarthold.mixin.{name}", "-v") for name in MIXINS}
    for name, code in compiled.items():
        hb.strict_selectors(code, 1)
    for name, target in (("CartTicketHold", "updateTicket(Z)V"), ("ChunkLoaderModuleHold", "setChunkLoading(Z)V")):
        code = compiled[name]
        hb.require("ModifyVariable" in code and "argsOnly=true" in code and 'value="HEAD"' in code
                   and target in code and re.search(r"iconst_0\s+\d+: ireturn", code), f"Compiled {name} changed")
    redirect = compiled["TicketControllerHold"]
    hb.require("Redirect" in redirect and "RegisterTicketControllersEvent;register(" in redirect
               and "SavedTickets.retiring:" in redirect, "Compiled registration redirect changed")
    return artifact.read_bytes(), detached


def main():
    hb.check(PROVIDER, PROVIDER_SHA)
    platform = hb.verify_platform()
    profiles = hb.verify_candidates(PROVIDER, PROVIDER_SHA, MOD)
    hooks = inspect_native()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="sc-cart-", dir=OUT) as folder:
        payload, detached = build(Path(folder))
    receipt = {
        "requirements": ["CHUNK-01", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(), "dedicated_server_only": True,
        "profiles": profiles,
        "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, **platform},
        "native_hooks": hooks,
        "hold": ["HEAD updateTicket arg -> false (release-only)",
                 "HEAD ModuleChunkLoader.setChunkLoading arg -> false (no surcharge, saved flag settles off)",
                 "Redirect ForceChunkHelper registration -> same id with retire-all startup callback"],
        "detached": detached,
        "editable_source_sha256_lf": hb.source_pins(SOURCE),
        "minecraft_runtime": "NOT RUN",
    }
    hb.finish(OUT, ARTIFACT, payload, receipt)


if __name__ == "__main__":
    main()
