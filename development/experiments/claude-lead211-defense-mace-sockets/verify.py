"""Verify the Allthemodium mace socket-tier enrollment against the exact Integrated.211 packages.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-lead211-defense-mace-sockets/verify.py

Static and detached checks only. Nothing is launched and no package is written.
"""

from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "testing/claude-lead211-defense/mace-sockets-verification.json"
sys.path.insert(0, str(ROOT / "development/tools"))

from build_candidate import compose, load_plan  # noqa: E402
from build_release import locked_jars  # noqa: E402

JAVAP = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/javap.exe")
COMPONENT = "atm-mace-socket-tiers"
SCRIPT_DEST = "kubejs/server_scripts/atm10expanded/atm_mace_socket_eligibility.js"
SCRIPT = HERE / "kubejs/server_scripts/atm10expanded/atm_mace_socket_eligibility.js"
PLAN_FILE = HERE / "proposed-plan.json"
CLIENT_PREFIX = "overrides/atm10-expanded/"

# Exact Integrated.211 package pairs (testing/packaged-candidates/*/SHA256SUMS.txt).
PACKAGES = {
    "integrated-development-candidate-211": (
        "0.1.0-dev.integrated.211",
        "34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba",
        "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb"),
    "integrated-development-candidate-211-mobility-1": (
        "0.1.0-dev.integrated.211-mobility.1",
        "1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d",
        "563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138"),
    "integrated-development-candidate-211-skyfall-1": (
        "0.1.0-dev.integrated.211-skyfall.1",
        "75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b",
        "0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5"),
    "integrated-development-candidate-211-stellar-1": (
        "0.1.0-dev.integrated.211-stellar.1",
        "d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab",
        "c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43"),
}
# Server JARs every 211 lock must pin, and the upstream copies read for bytecode.
LOCKED = {
    "allthemodium-3.2.1_mc_1.21.1.jar": "c18a46415b3740b5c7625656c3e8f67d4b2019022fe113f7f5a2768a3e63df0a",
    "Apotheosis-1.21.1-8.9.0.jar": "23a8b4a21d0d8744f097c77c8a96fcba14c4b95f3b1bb542412f40dab272872e",
    "kubejs-neoforge-2101.7.2-build.381.jar": "e4539156a6e93badf140d050306d2b4d7975037541b3c51f746cf78bf6fe14a2",
    "atmx-apotheosis-socket-progression-0.1.0.jar": "cab23bbefe9b053c511038d456e3202bcc83603a934f7544bd0f4d2f61ce404c",
}
ATM_JAR = ROOT / "downloads/ServerFiles-8.6/mods/allthemodium-3.2.1_mc_1.21.1.jar"
APOTH_JAR = ROOT / "downloads/ServerFiles-8.6/mods/Apotheosis-1.21.1-8.9.0.jar"
ATM10_OVERRIDES = ROOT / "downloads/ServerFiles-8.6/kubejs/data/apotheosis/data_maps/item/loot_category_overrides.json"
ATM10_OVERRIDES_SHA = "1dd2e3ba360318561a2b11311f60d2738f301f79a47fcdcf28a349c52093a42c"
# NeoForm 1.21.1 server classes (Mojang names) used by NeoForge 21.1.266 in every project profile.
MC_JAR = ROOT / ("testing/release-server-0.1.0-preview.9/libraries/net/minecraft/server/"
                 "1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar")
MC_JAR_SHA = "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71"
# NeoForge 21.1.266 patched classes; a class absent here runs as the unpatched NeoForm class.
NEO_JAR = ROOT / "testing/release-server-0.1.0-preview.9/libraries/net/neoforged/neoforge/21.1.266/neoforge-21.1.266-server.jar"
NEO_JAR_SHA = "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331"
SIGIL = "overlay/kubejs/data/apotheosis/recipe/sigil_add_sockets.json"
SIGIL_SHA = "55661acb9cdb1936ef4eae79d1e97feae4cdf23e37f15a40f353eed2e52e69ae"

MACES = {  # item -> (tier tag, expected cap, smithing base)
    "allthemodium:allthemodium_mace": ("atmxsocketprogression:allthemodium_weapons", 4, "minecraft:mace"),
    "allthemodium:vibranium_mace": ("atmxsocketprogression:vibranium_weapons", 6, "allthemodium:allthemodium_mace"),
    "allthemodium:unobtainium_mace": ("atmxsocketprogression:unobtainium_weapons", 8, "allthemodium:vibranium_mace"),
}
TIERS = {"allthemodium_mace": "ALLTHEMODIUM", "vibranium_mace": "VIBRANIUM", "unobtainium_mace": "UNOBTAINIUM"}
# The only package resource that names a mace before this component: Skyfall enchantability.
ALLOWED_MACE_MENTIONS = {
    "overlay/config/openloader/packs/atmx_skyfall_mace_compat/data/atmx_skyfall_compat/tags/item/enchantable/mace.json",
}
# The only package script that already writes atmxsocketprogression tags (MekaSuit, Stellar armor).
ALLOWED_TAG_SCRIPTS = {"overlay/kubejs/server_scripts/atm10expanded/mekasuit_socket_eligibility.js"}
TEXT_SUFFIXES = (".json", ".js", ".toml", ".mcmeta", ".snbt", ".txt", ".cfg", ".properties")

checks = []


def require(condition, message):
    if not condition:
        raise SystemExit(f"FAILED: {message}")
    checks.append(message)


def digest(raw):
    return sha256(raw).hexdigest()


def pinned(path, expected):
    require(path.resolve(strict=True).is_relative_to(ROOT), f"input inside workspace: {path.name}")
    raw = path.read_bytes()
    require(digest(raw) == expected, f"pinned SHA-256 matches: {path.name}")
    return raw


def javap(jar_raw, class_names, *flags):
    with TemporaryDirectory() as temp:
        with ZipFile(io.BytesIO(jar_raw)) as jar:
            for name in class_names:
                jar.extract(name.replace(".", "/") + ".class", temp)
        result = subprocess.run([str(JAVAP), "-c", "-p", *flags, "-cp", temp, *class_names],
                                capture_output=True, text=True, check=True)
    return result.stdout


def method_body(text, signature):
    start = text.index(signature)
    end = text.find("\n\n", start)
    return text[start:end if end != -1 else len(text)]


# ---------------------------------------------------------------- packages

def text_entries(archive):
    """Yield (name, text) for text files, descending one level into JARs."""
    for name in archive.namelist():
        if name.endswith("/"):
            continue
        if name.endswith(".jar"):
            with ZipFile(io.BytesIO(archive.read(name))) as jar:
                for inner in jar.namelist():
                    if inner.endswith(TEXT_SUFFIXES):
                        yield f"{name}!/{inner}", jar.read(inner).decode("utf-8", "replace")
        elif name.endswith(TEXT_SUFFIXES):
            yield name, archive.read(name).decode("utf-8", "replace")


def tag_members(archive, prefix):
    """Datapack members of every atmxsocketprogression item tag in a package side."""
    members = {}
    pattern = re.compile(r"(?:^|/)data/atmxsocketprogression/tags/item/([a-z0-9_]+)\.json$")
    for name in archive.namelist():
        if name.startswith(prefix + "overlay/") and (match := pattern.search(name)):
            tag = json.loads(archive.read(name))
            require(tag.get("replace") is False, f"socket tag stays additive: {name}")
            key = "atmxsocketprogression:" + match.group(1)
            for value in tag["values"]:
                members.setdefault(key, set()).add(value if isinstance(value, str) else value["id"])
    return members


def audit_package(plan, version, client_sha, server_sha):
    directory = ROOT / "testing/packaged-candidates" / version
    sides = {}
    for side, expected in (("client", client_sha), ("server", server_sha)):
        path = directory / f"ATM10-Expanded-{side.title()}.zip"
        require(digest(path.read_bytes()) == expected, f"{version} {side} archive matches its pin")
        sides[side] = ZipFile(path)
    client, server = sides["client"], sides["server"]
    lock_raw = server.read("release-lock.json")
    require(client.read(CLIENT_PREFIX + "release-lock.json") == lock_raw, f"{version} client and server locks agree")
    lock = json.loads(lock_raw)
    require(lock["version"] == version, f"{version} lock version")
    jars = locked_jars(lock)
    for name, expected in LOCKED.items():
        require(jars.get(name) == expected, f"{version} locks {name}")
    require(digest(server.read(SIGIL)) == SIGIL_SHA == digest(client.read(CLIENT_PREFIX + SIGIL)),
            f"{version} sigil recipe bytes are the pinned tier table on both sides")
    for side, archive, prefix in (("client", client, CLIENT_PREFIX), ("server", server, "")):
        names = {name.casefold() for name in archive.namelist()}
        require((prefix + "overlay/" + SCRIPT_DEST).casefold() not in names,
                f"{version} {side} has no file at the new overlay destination")
        for name, text in text_entries(archive):
            bare = name.removeprefix(prefix)
            if any(item in text for item in MACES):
                require(bare in ALLOWED_MACE_MENTIONS, f"{version} {side} mace mention is the known Skyfall tag: {bare}")
            if bare.startswith("overlay/kubejs/") and bare.endswith(".js") and "atmxsocketprogression:" in text:
                require(bare in ALLOWED_TAG_SCRIPTS, f"{version} {side} socket-tag script is known: {bare}")
            if "loot_category_overrides" in bare:
                raise SystemExit(f"FAILED: {version} {side} ships a loot category override: {bare}")
    members = tag_members(server, "")
    require(members == tag_members(client, CLIENT_PREFIX), f"{version} socket tags agree on both sides")
    client.close()
    server.close()
    return members


# ---------------------------------------------------------------- native behavior

def audit_native():
    atm_raw = pinned(ATM_JAR, LOCKED["allthemodium-3.2.1_mc_1.21.1.jar"])
    apoth_raw = pinned(APOTH_JAR, LOCKED["Apotheosis-1.21.1-8.9.0.jar"])
    mc_raw = pinned(MC_JAR, MC_JAR_SHA)
    neo_raw = pinned(NEO_JAR, NEO_JAR_SHA)
    atm10_overrides = json.loads(pinned(ATM10_OVERRIDES, ATM10_OVERRIDES_SHA))

    mace = javap(atm_raw, ["com.thevortex.allthemodium.items.toolitems.tools.ATMMace"])
    require("ATMMace extends net.minecraft.world.item.MaceItem" in mace, "ATM maces are native MaceItem subclasses")
    require("canPerformAction" not in mace, "ATMMace adds no item abilities")
    attributes = method_body(mace, "public static net.minecraft.world.item.component.ItemAttributeModifiers createAttributes")
    require("Attributes.ATTACK_DAMAGE" in attributes and "Tier.getAttackDamageBonus" in attributes
            and "EquipmentSlotGroup.MAINHAND" in attributes and "Operation.ADD_VALUE" in attributes,
            "ATM mace attack damage is the tier bonus on the main hand")

    tier = javap(atm_raw, ["com.thevortex.allthemodium.material.ATMTier"])
    init = method_body(tier, "static {};")
    for name in TIERS.values():
        block = init[:init.rfind("\n", 0, init.index(f"Field {name}:"))]
        block = block[block.rfind("putstatic") + 1 if "putstatic" in block else 0:]  # this tier's arguments only
        floats = [float(value) for value in re.findall(r"// float ([0-9.]+)f", block)]
        require(len(floats) == 2 and all(value > 0 for value in floats), f"ATMTier.{name} damage and speed are positive")

    registry = javap(atm_raw, ["com.thevortex.allthemodium.registry.ModRegistry"], "-v")
    bootstrap = registry[registry.index("BootstrapMethods:"):]
    for item, tier_name in TIERS.items():
        call = re.search(rf"ldc_w\s+#\d+\s+// String {item}\n\s+\d+: invokedynamic #\d+,\s+0\s+// InvokeDynamic #(\d+):get", registry)
        require(call is not None, f"ModRegistry registers {item} through a supplier")
        # javap -v lists each bootstrap method followed by its "Method arguments" lines.
        section = bootstrap[bootstrap.index(f"\n  {call.group(1)}: "):][:800]
        lam = re.search(r"ModRegistry\.lambda\$static\$(\d+):\(\)Lnet/minecraft/world/item/Item;", section).group(1)
        body = method_body(registry, f"private static net.minecraft.world.item.Item lambda$static${lam}();")
        require("ATMMace" in body and f"ATMTier.{tier_name}:" in body
                and "ATMMace.createAttributes" in body and not re.search(r"ATMTier\.(?!%s:)[A-Z]+:" % tier_name, body),
                f"{item} is an ATMMace with the {tier_name} tier and tier attributes")

    categories = javap(apoth_raw, ["dev.shadowsoffire.apotheosis.Apoth$LootCategories"], "-v")
    clinit = method_body(categories, "static {};")
    category_bootstrap = categories[categories.index("BootstrapMethods:"):]
    predicates = {}
    for name in ("bow", "breaker", "shield", "trident", "melee_weapon", "shears"):
        call = re.search(rf"// String {name}\n\s+\d+: invokedynamic #\d+,\s+0\s+// InvokeDynamic #(\d+):test", clinit)
        require(call is not None, f"Apotheosis registers {name} with its own predicate")
        section = category_bootstrap[category_bootstrap.index(f"\n  {call.group(1)}: "):][:800]
        lam = re.search(r"LootCategories\.(lambda\$static\$\d+):", section).group(1)
        predicates[name] = method_body(categories, f"private static boolean {lam}(net.minecraft.world.item.ItemStack);")
    melee = predicates["melee_weapon"]
    require("ItemAbilities.SWORD_DIG" in melee and "getDefaultModifiers" in melee and "dconst_1" in melee
            and "EquipmentSlot.MAINHAND" in melee and "dcmpl" in melee,
            "melee_weapon accepts items whose default main-hand attack damage exceeds 1.0")
    for name, markers in (("bow", ("BowItem", "CrossbowItem")), ("breaker", ("PICKAXE_DIG", "SHOVEL_DIG")),
                          ("shield", ("SHIELD_BLOCK",)), ("trident", ("TridentItem",)), ("shears", ("SHEARS_DIG",))):
        body = predicates[name]
        require(all(marker in body for marker in markers) and "MaceItem" not in body and "getDefaultModifiers" not in body,
                f"{name} predicate cannot admit a MaceItem without item abilities")

    add = javap(apoth_raw, ["dev.shadowsoffire.apotheosis.socket.AddSocketsRecipe"])
    matches = method_body(add, "public boolean matches(net.minecraft.world.item.crafting.SmithingRecipeInput")
    require("LootCategory.forItem" in matches and "isNone" in matches, "native socket recipe requires a loot category")

    with ZipFile(io.BytesIO(apoth_raw)) as jar:
        native_overrides = json.loads(jar.read("data/apotheosis/data_maps/item/loot_category_overrides.json"))
    for overrides, label in ((native_overrides, "Apotheosis"), (atm10_overrides, "ATM10")):
        require(not set(MACES) & set(overrides["values"]), f"{label} loot category overrides leave the maces alone")

    with ZipFile(io.BytesIO(atm_raw)) as jar:
        for item, (_, _, base) in MACES.items():
            short = item.split(":")[1]
            recipe = json.loads(jar.read(f"data/allthemodium/recipe/smithing/{short}_smithing.json"))
            require(recipe["type"] == "minecraft:smithing_transform" and recipe["base"] == {"item": base}
                    and recipe["result"]["id"] == item and recipe["result"]["count"] == 1,
                    f"{item} is a smithing transform of {base}")

    with ZipFile(io.BytesIO(neo_raw)) as jar:
        patched = set(jar.namelist())
    require("net/minecraft/world/item/MaceItem.class" not in patched, "NeoForge does not patch MaceItem")
    vanilla_mace = javap(mc_raw, ["net.minecraft.world.item.MaceItem"])
    require("canPerformAction" not in vanilla_mace, "MaceItem declares no item abilities")
    require("net/minecraft/world/item/crafting/SmithingTransformRecipe.class" in patched,
            "the running SmithingTransformRecipe is the NeoForge-patched class")
    smithing = javap(neo_raw, ["net.minecraft.world.item.crafting.SmithingTransformRecipe"])
    assemble = method_body(smithing, "public net.minecraft.world.item.ItemStack assemble(net.minecraft.world.item.crafting.SmithingRecipeInput")
    require("SmithingRecipeInput.base" in assemble and "ItemStack.transmuteCopy" in assemble
            and "applyComponents" in assemble,
            "smithing transform copies the base stack's components (sockets and gems)")
    return {"MaceItem_melee_weapon": True}


# ---------------------------------------------------------------- detached tier fixture

def script_additions():
    text = SCRIPT.read_text(encoding="utf-8")
    calls = re.findall(r"event\.add\('([a-z0-9_:]+)',\s*'([a-z0-9_:]+)'\)", text)
    require(len(calls) == 3 and text.count("event.") == 3, "script makes exactly three tag additions")
    require("remove" not in text and "removeAll" not in text, "script removes nothing")
    return calls


def socket_limit(item, members, recipe):
    """Python mirror of TieredSocketRecipe.socketLimit: the lowest matching tier, else the default."""
    limits = [cap for tag, cap in recipe["gear_limits"].items() if item in members.get(tag, ())]
    return min(limits) if limits else recipe["default_limit"]


def tier_fixture(members, recipe, additions):
    before = {tag: set(values) for tag, values in members.items()}
    after = {tag: set(values) for tag, values in members.items()}
    for tag, item in additions:
        require(tag in recipe["gear_limits"], f"{tag} is a tier in the pinned sigil recipe")
        after.setdefault(tag, set()).add(item)
    rows = {}
    for item, (tag, cap, base) in MACES.items():
        require(socket_limit(item, before, recipe) == recipe["default_limit"] == 2, f"{item} uses the default two sockets today")
        require(socket_limit(item, after, recipe) == cap, f"{item} reaches exactly {cap} sockets")
        base_cap = socket_limit(base, after, recipe)
        require(base_cap <= cap, f"upgrading {base} into {item} never yields an above-cap stack")
        rows[item] = {"before": 2, "after": cap, "smithing_base": base, "base_cap": base_cap}
    require(socket_limit("minecraft:mace", after, recipe) == 2, "the vanilla mace keeps the conventional limit")
    for tag, values in before.items():
        for item in values:
            require(socket_limit(item, after, recipe) == socket_limit(item, before, recipe),
                    f"existing member keeps its cap: {item}")
    return rows


# ---------------------------------------------------------------- composition

def compose_with_component(plan_name, version, component):
    plan = load_plan(plan_name)
    require(COMPONENT not in plan["components"], f"{plan_name} does not already define {COMPONENT}")
    plan["components"][COMPONENT] = component
    client, server, lock = compose(plan, version + "-lead211-mace-static", sorted(plan["components"]))
    path = ROOT / "testing/packaged-candidates" / version / "ATM10-Expanded-Server.zip"
    with ZipFile(path) as package:
        packaged = {name: package.read(name) for name in package.namelist()
                    if name.startswith("overlay/") and not name.endswith("/")}
    composed = {name: data for name, data in server.items() if name.startswith("overlay/")}
    added = set(composed) - set(packaged)
    require(added == {"overlay/" + SCRIPT_DEST} and not set(packaged) - set(composed),
            f"{version} composition adds only the new script")
    require(all(composed[name] == data for name, data in packaged.items()), f"{version} every packaged overlay is byte-identical")
    require(composed["overlay/" + SCRIPT_DEST] == SCRIPT.read_bytes()
            == client[CLIENT_PREFIX + "overlay/" + SCRIPT_DEST], f"{version} both sides carry the exact script")
    with ZipFile(ROOT / "testing/packaged-candidates" / version / "ATM10-Expanded-Server.zip") as package:
        old_lock = json.loads(package.read("release-lock.json"))
    require(locked_jars(old_lock) == locked_jars(lock), f"{version} composition changes no JAR")
    return len(composed)


def main():
    plan = json.loads(PLAN_FILE.read_text(encoding="utf-8"))
    require(plan["parent"] == {"version": "0.1.0-preview.20",
                               "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
                               "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"},
            "proposed plan uses the Preview.20 parent")
    component = plan["components"][COMPONENT]
    additions = script_additions()
    native = audit_native()
    profiles = {}
    for plan_name, (version, client_sha, server_sha) in PACKAGES.items():
        members = audit_package(plan_name, version, client_sha, server_sha)
        with ZipFile(ROOT / "testing/packaged-candidates" / version / "ATM10-Expanded-Server.zip") as server:
            recipe = json.loads(server.read(SIGIL))
        fixture = tier_fixture(members, recipe, additions)
        overlays = compose_with_component(plan_name, version, component)
        profiles[version] = {"client_sha256": client_sha, "server_sha256": server_sha,
                             "caps": fixture, "composed_server_overlays": overlays}
    result = {
        "status": "STATIC_COMPATIBILITY_PASSED", "selection": "UNSELECTED", "runtime": "NOT RUN",
        "requirements": ["GEAR-01", "COMBAT-02"], "component": COMPONENT,
        "script": {"destination": SCRIPT_DEST, "sha256": digest(SCRIPT.read_bytes())},
        "proposed_plan_sha256": digest(PLAN_FILE.read_bytes()),
        "pins": {**LOCKED, "loot_category_overrides.json (ATM10 8.6)": ATM10_OVERRIDES_SHA,
                 "server-1.21.1-20240808.144430-srg.jar": MC_JAR_SHA, "neoforge-21.1.266-server.jar": NEO_JAR_SHA, "sigil_add_sockets.json": SIGIL_SHA},
        "native": native, "profiles": profiles, "checks_passed": len(checks),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"PASSED {len(checks)} checks; receipt {OUT.relative_to(ROOT).as_posix()} "
          f"{digest(OUT.read_bytes())}")


if __name__ == "__main__":
    main()
