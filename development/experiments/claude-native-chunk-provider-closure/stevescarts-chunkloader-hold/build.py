"""Build and verify the dedicated Steve's Carts chunk-loader hold (offline; Minecraft is never launched)."""
from hashlib import sha256
from pathlib import Path
import re
import sys
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import closure_build as cb  # noqa: E402

NAME = "stevescarts-chunkloader-hold"
MOD = "atmxsccartchunkhold"
ARTIFACT = "atmx-stevescarts-chunkloader-hold-0.1.0.jar"
MIXIN_CONFIG = f"{MOD}.mixins.json"
MIXINS = ("EntityMinecartModularMixin", "ForceChunkHelperMixin", "ModuleChunkLoaderMixin")
PACKAGE = "dev.atmx.sccartchunkhold"
FIXTURE = f"{PACKAGE}.StevesCartsChunkHoldFixture"
PROVIDER = cb.MODS / "stevescarts-1.21-1.2.18-neoforge.jar"
PROVIDER_SHA = "43f3a051fcb6d3a51aa84ec506bdd2599c7760f7b3e3333e3c9e07a474ad250d"
HELPER = "vswe.stevescarts.helpers.ForceChunkHelper"
CART = "vswe.stevescarts.entities.EntityMinecartModular"
LOADER = "vswe.stevescarts.modules.addons.ModuleChunkLoader"
EVENT = "net/neoforged/neoforge/common/world/chunk/RegisterTicketControllersEvent"
CONTROLLER = "net/neoforged/neoforge/common/world/chunk/TicketController"
REGISTER = f"L{EVENT};register(L{CONTROLLER};)V"
FORCE_ENTITY = (f"{CONTROLLER}.forceChunk:(Lnet/minecraft/server/level/ServerLevel;"
                "Lnet/minecraft/world/entity/Entity;IIZZ)Z")
JAVA = ("RetireAll.java", "CartChunkHold.java", *(f"{name}.java" for name in MIXINS), "StevesCartsChunkHoldFixture.java")
TEXT = (*JAVA, MIXIN_CONFIG, "neoforge.mods.toml", "README.md", "build.py")
RESULT = ("PASS Steve's Carts retiring controller, pre-reinstatement cleanup, no resurrection, "
          "foreign and vanilla retained")
require = cb.require


def scan(jar, needles):
    """Map each needle to the sorted class entries whose bytes contain it."""
    found = {needle: [] for needle in needles}
    with ZipFile(jar) as archive:
        for name in archive.namelist():
            if name.endswith(".class"):
                data = archive.read(name)
                for needle in needles:
                    if needle.encode() in data:
                        found[needle].append(name)
    return {needle: sorted(names) for needle, names in found.items()}


def inspect_native():
    mod = cb.mod_metadata(PROVIDER)
    require((mod["modId"], mod["version"]) == ("stevescarts", "1.2.18"), "Steve's Carts metadata differs")
    users = scan(PROVIDER, ("TicketController", "forceChunk", "updateTicket", "setChunkLoading",
                            "initChunkLoading", "loadChunks", "ForceChunkHelper"))
    cart_class, helper_class, loader_class = (n.replace(".", "/") + ".class" for n in (CART, HELPER, LOADER))
    require(users["forceChunk"] == [cart_class] and users["updateTicket"] == [cart_class]
            and users["TicketController"] == sorted((cart_class, helper_class)),
            "A second native Steve's Carts ticket authority exists")
    require(users["setChunkLoading"] == [loader_class]
            and set(users["initChunkLoading"]) == set(users["loadChunks"]) == {cart_class, loader_class},
            "Another chunk-loader activation caller exists")

    helper = cb.inspect(PROVIDER, HELPER)
    static_init = cb.method(helper, "static {}")
    require("String stevescarts" in static_init and "String ticket_controller" in static_init
            and f'Method {CONTROLLER}."<init>":(Lnet/minecraft/resources/ResourceLocation;)V' in static_init
            and "LoadingValidationCallback" not in helper and "Field CONTROLLER:" in static_init,
            "Native CONTROLLER is no longer the callback-less stevescarts:ticket_controller")
    register = cb.method(helper, "public static void registerTicketController(")
    require(register.count(f"Method {EVENT}.register:") == 1 and "getstatic" in register
            and "Field CONTROLLER:" in register, "Native controller registration changed")

    cart = cb.inspect(PROVIDER, CART)
    require(cart.count("Method updateTicket:(Z)V") == 3, "updateTicket callers changed")
    for prefix, flag in (("public void loadChunks()", "iconst_1"), ("public void initChunkLoading()", "iconst_1"),
                         ("public void dropChunkLoading()", "iconst_0")):
        require(re.search(flag + r"\s+\d+: invokevirtual\s+#\d+\s+// Method updateTicket:\(Z\)V", cb.method(cart, prefix)),
                f"Native caller flag changed: {prefix}")
    gate = cb.method(cart, "public void updateTicket(boolean)")
    require(re.search(r"iload_1\s+\d+: ifne", gate) and "Field forcedChunks:" in gate
            and re.search(r"iconst_1\s+\d+: invokestatic\s+#\d+\s+// Method net/minecraft/world/level/ChunkPos\.rangeClosed", gate)
            and gate.count("List.removeAll:") == 2, "The native add/release gate changed")
    require(cart.count(FORCE_ENTITY) == 3, "Native forceChunk call count changed")
    adds = []
    for index in (1, 2, 3):
        body = cb.method(cart, f"private void lambda$updateTicket${index}(")
        require(body.count(FORCE_ENTITY) == 1, "Native ticket lambda changed")
        if re.search(r"iconst_1\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+" + re.escape(FORCE_ENTITY), body):
            adds.append(index)
        else:
            require(re.search(r"iconst_0\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+" + re.escape(FORCE_ENTITY), body),
                    "Native release lambda changed")
    require(adds == [2], "The only native add is no longer the ticking, forceTicks add lambda")
    verbose = cb.inspect(PROVIDER, CART, "-v")
    # Each ticket lambda has exactly one bootstrap use (all three invokedynamics sit in updateTicket) and no direct call.
    require("Method lambda$updateTicket$" not in cart and gate.count("invokedynamic") == 3
            and all(len(re.findall(r"^\s+#\d+ REF_invokeVirtual vswe/stevescarts/entities/EntityMinecartModular\.lambda\$updateTicket\$"
                                   + str(i) + ":", verbose, flags=re.M)) == 1 for i in (1, 2, 3)),
            "Ticket lambdas are reachable from outside updateTicket")

    loader = cb.inspect(PROVIDER, LOADER)
    setter = cb.method(loader, "public void setChunkLoading(boolean)")
    require("Method vswe/stevescarts/polylib/EntityData.set:" in setter and "Field loadingChunk:" in setter
            and "Method vswe/stevescarts/entities/EntityMinecartModular.initChunkLoading:" in setter
            and "Method vswe/stevescarts/entities/EntityMinecartModular.dropChunkLoading:" in setter,
            "setChunkLoading no longer writes the synced flag and drives the cart ticket")
    update = cb.method(loader, "public void update()")
    require(update.index("Method isLoadingChunk:") < update.index("hasFuelForModule:") < update.index("Method setChunkLoading:")
            < update.index("EntityMinecartModular.loadChunks:"), "Module update fuel/ticket sequence changed")
    consumption = cb.method(loader, "public int getConsumption(boolean)")
    require(re.search(r"invokevirtual\s+#\d+\s+// Method isLoadingChunk:\(\)Z\s+\d+: ifeq\s+\d+\s+\d+: iconst_5", consumption),
            "Fuel consumption is no longer gated on isLoadingChunk")
    require("private boolean isLoadingChunk();" in loader and "descriptor: ()Z" in cb.method(loader, "private boolean isLoadingChunk()"),
            "isLoadingChunk shadow target changed")
    require("Method setChunkLoading:(Z)V" in cb.method(loader, "protected void load("), "Saved flag load path changed")
    return {"fuel_gate": "ModuleChunkLoader.getConsumption returns 5 only while isLoadingChunk(); otherwise super"}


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
        "ForceChunkHelperMixin": ("Redirect(", "require=1", "allow=1", REGISTER, "RetireAll.register:"),
        "EntityMinecartModularMixin": ("ModifyVariable(", 'value="HEAD"', "argsOnly=true", "updateTicket(Z)V",
                                       "CartChunkHold.admit:"),
        "ModuleChunkLoaderMixin": ("ModifyVariable(", "Inject(", "Shadow(", "setChunkLoading(Z)V", "update()V",
                                   "CartChunkHold.admit:", "CartChunkHold.settle:", "Method vswe/stevescarts/modules/addons/ModuleChunkLoader.setChunkLoading:(Z)V"),
    }
    for mixin, needles in expectations.items():
        compiled = cb.inspect(artifact, f"{PACKAGE}.mixin.{mixin}", "-v")
        require(all(needle in compiled for needle in needles) and "remap=true" not in compiled
                and compiled.count("remap=false") >= 2, f"Compiled selector changed: {mixin}")
        require("cancellable=true" not in compiled, f"Unexpected cancellation: {mixin}")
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
        "native_provider": {"jar": PROVIDER.name, "sha256": PROVIDER_SHA, "mod_id": "stevescarts", "version": "1.2.18"},
        "controller": "stevescarts:ticket_controller",
        "hooks": {
            "EntityMinecartModular.updateTicket(Z)V": "ModifyVariable HEAD argsOnly -> false (native release branch only)",
            "ModuleChunkLoader.setChunkLoading(Z)V": "ModifyVariable HEAD argsOnly -> false (flag off, no fuel charge)",
            "ModuleChunkLoader.update()V": "Inject HEAD, server side: settle a still-active saved flag via setChunkLoading(false)",
            "ForceChunkHelper.registerTicketController": "Redirect RegisterTicketControllersEvent.register -> "
                                                         "new TicketController(CONTROLLER.id(), RetireAll.callback())",
        },
        "native_facts": native,
        "editable_source_sha256_lf": {name: sha256(cb.normalized(SOURCE, name)).hexdigest() for name in TEXT},
        "detached": result.splitlines()[-1],
        "detached_cases": [
            "native registerTicketController registers the callback-less static CONTROLLER",
            "adapter registration keeps the id and adds a retiring validator",
            "real ForcedChunkManager.reinstatePersistentChunks(null, data) retires two carts' 3x3 entity tickets and a block owner",
            "second save/load and reinstatement does not resurrect; vanilla force-load retained",
            "foreign controller block and entity tickets retained by the validator",
        ],
    }
    cb.write_outputs(NAME, {ARTIFACT: payload}, receipt)
    print(RESULT)


if __name__ == "__main__":
    main()
