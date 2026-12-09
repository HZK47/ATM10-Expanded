"""Detached bytecode check for the Dis-Enchanting rank guard.

Confirms in the pinned Dis-Enchanting Table 5.0.2 JAR that:
- the Mixin target exists as a static (ItemStack)Z method at the relocated NeoForge name;
- every method that writes an enchanted-book result is reached only behind that method:
  DisenchantingMenu.createResult calls it before disenchantNormal or
  disenchantBookWithMany and resets the result on false, and
  DisenchantingTableBlockEntity.tickServer calls it before the private disenchant;
- no other class in the JAR creates an enchanted book from an item's enchantments;
- the built companion carries the Mixin config, handler class and exact target string.
Nothing is loaded or executed from the inspected JARs.
"""
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import sha256  # noqa: E402
from smoke_server import JAVA  # noqa: E402

TABLE = ROOT / "testing/release-server-0.1.0-dev.integrated.21/mods/disenchanting_table-merged-1.21.1-5.0.2.jar"
TABLE_SHA256 = "bdb4f294f968b0e5bb75fe4b9bfe65563add01da2e34df81ba6c65fb7e77dc9c"
GUARD = ROOT / "testing/claude-wave-enchanting/disenchanting-rank-guard-build/atmx-disenchanting-rank-guard-0.1.0.jar"
PREFIX = "neoforge/com/cursee/disenchanting_table/"
HELPER = PREFIX + "core/util/DisenchantmentHelper"
GUARDED = "Method " + HELPER + ".canDisenchant:(Lnet/minecraft/world/item/ItemStack;)Z"


def disassemble(classes, name):
    javap = JAVA.with_name("javap.exe")
    return subprocess.run([javap, "-c", "-p", "-cp", str(classes), name.replace("/", ".")],
                          check=True, capture_output=True, text=True, timeout=60).stdout


def method_body(listing, signature_fragment):
    start = listing.index(signature_fragment)
    following = re.search(r"\n  [a-z].*\(.*\);\n", listing[start + 1:])
    return listing[start: start + 1 + following.start()] if following else listing[start:]


def check(condition, message, results):
    results.append({"check": message, "passed": bool(condition)})
    if not condition:
        raise SystemExit(f"FAILED: {message}")


def main():
    results = []
    check(sha256(TABLE) == TABLE_SHA256, "pinned Dis-Enchanting Table 5.0.2 bytes", results)
    with TemporaryDirectory() as temporary:
        classes = Path(temporary)
        with ZipFile(TABLE) as jar:
            names = [n for n in jar.namelist() if n.startswith(PREFIX) and n.endswith(".class")]
            for name in names:
                target = classes / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(jar.read(name))
        listings = {n.removesuffix(".class"): disassemble(classes, n.removesuffix(".class")) for n in names}

    helper = listings[HELPER]
    check("public static boolean canDisenchant(net.minecraft.world.item.ItemStack);" in helper,
          "static canDisenchant(ItemStack)Z exists at the relocated NeoForge name", results)

    menu = listings[PREFIX + "core/world/inventory/DisenchantingMenu"]
    create = method_body(menu, "public void createResult();")
    guard_at = create.index(GUARDED)
    check(guard_at < create.index("reset:()V") < create.index("disenchantNormal:")
          and guard_at < create.index("disenchantBookWithMany:"),
          "createResult asks canDisenchant and resets before either book writer", results)

    table = listings[PREFIX + "core/world/block/entity/DisenchantingTableBlockEntity"]
    tick = method_body(table, "public static void tickServer(")
    check(tick.index("canDisenchant:") < tick.index("disenchant:(Lnet/minecraft/world/level/Level;"),
          "tickServer asks canDisenchant before the private disenchant", results)
    callers_of_disenchant = [n for n, text in listings.items()
                             if "disenchant:(Lnet/minecraft/world/level/Level;" in text]
    check(callers_of_disenchant == [PREFIX + "core/world/block/entity/DisenchantingTableBlockEntity"],
          "only the block entity calls its private disenchant", results)
    check(table.count("disenchant:(Lnet/minecraft/world/level/Level;") == 1,
          "tickServer is the single call site of the private disenchant", results)

    writers = sorted(n for n, text in listings.items()
                     if "Items.ENCHANTED_BOOK" in text and "EnchantmentHelper.setEnchantments" in text)
    check(writers == sorted([PREFIX + "core/world/block/entity/DisenchantingTableBlockEntity",
                             PREFIX + "core/world/inventory/DisenchantingMenu"]),
          "the menu and block entity are the only enchanted-book writers", results)
    callers = sorted(n.removeprefix(PREFIX) for n, text in listings.items() if GUARDED in text)
    results.append({"check": "canDisenchant callers", "passed": True, "callers": callers})

    with ZipFile(GUARD) as jar:
        config = json.loads(jar.read("atmxdisenchantguard.mixins.json"))
        handler = jar.read("dev/atmx/disenchantguard/mixin/DisenchantmentHelperMixin.class")
        toml = jar.read("META-INF/neoforge.mods.toml").decode("utf-8")
    check(config["mixins"] == ["DisenchantmentHelperMixin"], "companion Mixin config lists the handler", results)
    check(b"neoforge.com.cursee.disenchanting_table.core.util.DisenchantmentHelper" in handler
          and b"canDisenchant(Lnet/minecraft/world/item/ItemStack;)Z" in handler,
          "handler names the exact relocated target and descriptor", results)
    check('modId="disenchanting_table"' in toml and 'versionRange="[5.0.2]"' in toml,
          "companion requires the exact Dis-Enchanting Table version", results)

    report = {"table_sha256": TABLE_SHA256, "guard_sha256": sha256(GUARD), "results": results}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
