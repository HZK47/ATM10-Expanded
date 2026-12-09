"""Verify and stage the native configuration holds for five unmanaged chunk loaders.

CHUNK-01, CHUNK-03 and CHUNK-05. Each hold changes one native setting that the provider's own
code checks before it acquires a chunk ticket. No JAR is added. The script checks the exact
Integrated.205 server package, its hash-locked provider JARs, the native config key path,
default and type, and the bytecode site that reads the setting. It then writes a dedicated
server overlay ZIP and a receipt under testing/claude-wave-chunks/native-config-holds/.

Run from the workspace root:
    py -3.13 -B development/experiments/claude-wave-chunks/native-config-holds/build.py
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[3]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_release import locked_jars, write_zip  # noqa: E402

VERSION = "0.1.0-dev.integrated.205"
PACKAGE = ROOT / "testing/packaged-candidates" / VERSION / "ATM10-Expanded-Server.zip"
PACKAGE_PIN = "ba953289d315d19d580bf2c5c9397b482a3c28959f65cdd8b42208312dadd4f4"
UPSTREAM = ROOT / "downloads/ServerFiles-8.6.zip"
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
OUT = ROOT / "testing/claude-wave-chunks/native-config-holds"
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
TWO_ARG_REGISTER = ("ModContainer.registerConfig:(Lnet/neoforged/fml/config/ModConfig$Type;"
                    "Lnet/neoforged/fml/config/IConfigSpec;)V")

# Each hold: overlay path, provider JAR and pin, mod ID, config registration class and type,
# spec class, TOML path, and the native method that must read the setting before a ticket call.
SPEC_HOLDS = [
    {
        "overlay": "config/naturesaura-common.toml", "jar": "NaturesAura-41.10.jar",
        "pin": "5401704e76fb59719d48cd3aa76f088220ae90d8e3b1f4859365ad260355700c", "mod_id": "naturesaura",
        "register_class": "de.ellpeck.naturesaura.NaturesAura", "type": "COMMON",
        "spec_class": "de.ellpeck.naturesaura.ModConfig", "path": ["features", "chunkLoader"],
        "gate_class": "de.ellpeck.naturesaura.blocks.tiles.BlockEntityChunkLoader",
        "gate_method": "private void loadChunks(",
        "gate": r"ModConfig\.chunkLoader:.*?ifne.*?return.*?ServerLevel\.setChunkForced",
        "release": "None. Flags set before the hold stay until an operator clears them (see README).",
        # The native recipe is conditional on the same setting, so no new loaders can be crafted.
        "member_condition": ("data/naturesaura/recipe/chunk_loader.json",
                             {"type": "naturesaura:enabled", "config": "chunkLoader"}),
    },
    {
        "overlay": "config/aeinfinitybooster-common.toml", "jar": "aeinfinitybooster-neoforge-2.1.2-mc1.21.1.jar",
        "pin": "68f9c2fc354bdaab7ee889f5605852d7d7e54aa9a89db7e556a252fdcebd19b9", "mod_id": "aeinfinitybooster",
        "register_class": "uk.co.hexeption.aeinfinitybooster.AEInfinityBooster", "type": "COMMON",
        "spec_class": "uk.co.hexeption.aeinfinitybooster.config.AEInfinityBoosterConfig",
        "path": ["general", "chunkLoadingEnabled"],
        "gate_class": "uk.co.hexeption.aeinfinitybooster.mixins.MixinWirelessBlockEntity",
        "gate_method": "private void onReady(",
        "gate": r"CHUNK_LOADING_ENABLED:.*?ifeq.*?ib\$setChunkForced",
        "release": "None after a restart: the in-memory flag that permits release is not saved.",
    },
    {
        "overlay": "defaultconfigs/neovitae-server.toml", "jar": "neovitae-1.21.1-1.1.53.jar",
        "pin": "a3ad9be2f28abd1eeafe6cdc5a3961d04439f54ddcd2c57d25f0793e951c0dd9", "mod_id": "neovitae",
        "register_class": "com.breakinblocks.neovitae.NeoVitae", "type": "SERVER",
        "spec_class": "com.breakinblocks.neovitae.ServerConfig", "path": ["sanguine_crafter", "chunk_loading"],
        "gate_class": "com.breakinblocks.neovitae.common.world.SanguineCrafterChunkLoader",
        "gate_method": "private static void validate(",
        "gate": r"enabled:\(\)Z.*?ifeq.*?TicketHelper\.removeAllTickets",
        "release": "Native: the ticket validation callback removes saved crafter tickets at the next start.",
    },
    {
        "overlay": "defaultconfigs/rftoolsbuilder-server.toml", "jar": "rftoolsbuilder-1.21-7.0.8.jar",
        "pin": "d08cd08993d5327893014b765d0c2adcb9a4b88823f71b2b24f9dd0540644617", "mod_id": "rftoolsbuilder",
        "register_class": "mcjty.rftoolsbuilder.setup.Config", "type": "SERVER",
        "spec_class": "mcjty.rftoolsbuilder.modules.builder.BuilderConfiguration",
        "path": ["builder", "quarryChunkloads"],
        "server_argument": ("mcjty.rftoolsbuilder.modules.builder.BuilderModule", "BuilderConfiguration.init:"),
        "gate_class": "mcjty.rftoolsbuilder.modules.builder.blocks.BuilderTileEntity",
        "gate_method": "private boolean chunkLoad(",
        "gate": r"BuilderConfiguration\.quarryChunkloads:.*?ifeq.*?TicketController\.forceChunk",
        "release": "Native stop and removal still release the one current chunk. A running Builder then suspends.",
    },
]
MAHOUTSUKAI = {
    "overlay": "config/mahoutsukai-server.toml", "jar": "mahoutsukai-1.21.1-v1.36.31.jar",
    "pin": "4022fb3cee32b28df02994cc4c5b40069651583516f6abd04775789616739aad", "mod_id": "mahoutsukai",
    "old": b"FAMILIAR_CHUNKLOADS = true", "new": b"FAMILIAR_CHUNKLOADS = false",
    "gate_class": "stepsword.mahoutsukai.entity.FamiliarEntity", "gate_method": "public void loadChunks(",
    "gate": r"MTConfig\.FAMILIAR_CHUNKLOADS:Z.*?ifeq.*?ServerChunkCache\.addRegionTicket",
    "release": "Native: familiar region tickets are not saved and end with the entity or the server.",
}


def require(condition, detail):
    if not condition:
        raise SystemExit(f"FAILED: {detail}")


def digest(data):
    return sha256(data).hexdigest()


def javap(jar, cls, *flags):
    return subprocess.check_output([str(JDK / "javap.exe"), "-p", "-c", "-constants", *flags, "-classpath",
                                    str(jar), cls], encoding="utf-8", errors="replace", timeout=120)


def method(bytecode, prefix):
    parts = re.split(r"(?=^  (?:public|protected|private|static|final)[^\n]*\(.*\n)", bytecode, flags=re.M)
    selected = [part for part in parts if part.startswith("  " + prefix)]
    require(len(selected) == 1, f"Expected one native method {prefix!r}, found {len(selected)}")
    return selected[0]


def key_paths(bytecode):
    """Replay ModConfigSpec.Builder push/pop calls to find each boolean key's TOML path and default.

    Some providers fill a server and a client builder in one method (RFTools passes both to
    BuilderConfiguration.init). Each chain starts by loading its receiver, so a separate section
    stack is kept per receiver: a local variable slot or a static Builder field.
    """
    stacks, receiver, last_string, previous, found = {}, None, None, None, {}
    for line in bytecode.splitlines():
        text = re.match(r"\s*\d+: (\S+)\s*(.*)", line)
        if not text:
            continue
        opcode, rest = text.groups()
        string = re.search(r"// String (\S+)$", rest)
        if opcode.startswith("aload"):
            receiver = "local" + (opcode.removeprefix("aload_") if "_" in opcode else rest.split()[0])
        elif opcode == "getstatic" and rest.endswith(":Lnet/neoforged/neoforge/common/ModConfigSpec$Builder;"):
            receiver = re.search(r"Field (\S+):", rest).group(1)
        elif opcode in ("ldc", "ldc_w") and string:
            last_string = string.group(1)
        stack = stacks.setdefault(receiver, [])
        if "ModConfigSpec$Builder.push:(Ljava/lang/String;)" in rest:
            stack.append(last_string)
        elif "ModConfigSpec$Builder.pop:()" in rest:
            stack.pop()
        elif "ModConfigSpec$Builder.pop:(I)" in rest:
            del stack[len(stack) - int(previous.removeprefix("iconst_")):]
        elif "ModConfigSpec$Builder.define:(Ljava/lang/String;Z)" in rest:
            require(previous in ("iconst_0", "iconst_1"), f"Unexpected boolean default for {last_string}")
            found.setdefault((receiver, tuple([*stack, last_string])), previous == "iconst_1")
        previous = opcode
    return found


def provider_jar(lock_pins, hold):
    jar = MODS / hold["jar"]
    require(lock_pins.get(hold["jar"]) == hold["pin"], f"Integrated.205 lock differs for {hold['jar']}")
    require(digest(jar.read_bytes()) == hold["pin"], f"Workspace provider JAR differs: {hold['jar']}")
    with ZipFile(jar) as archive:
        mods = tomllib.loads(archive.read("META-INF/neoforge.mods.toml").decode())["mods"]
    require(hold["mod_id"] in [entry["modId"] for entry in mods], f"Mod ID differs in {hold['jar']}")
    return jar


def verify_spec_hold(lock_pins, hold, overlay_text):
    jar = provider_jar(lock_pins, hold)
    register = javap(jar, hold["register_class"])
    require(re.search(fr"ModConfig\$Type\.{hold['type']}:.*?{re.escape(TWO_ARG_REGISTER)}", register, re.S),
            f"{hold['mod_id']} no longer registers a default-named {hold['type']} config")
    paths = key_paths(javap(jar, hold["spec_class"]))
    receivers = [receiver for (receiver, path), default in paths.items() if path == tuple(hold["path"]) and default]
    require(len(receivers) == 1, f"{hold['mod_id']} key {hold['path']} is not one boolean defaulting to true")
    if "server_argument" in hold:
        # The key is defined on init's first Builder argument; the module must pass the SERVER builder there.
        caller_class, call = hold["server_argument"]
        caller = javap(jar, caller_class)
        require(receivers == ["local0"] and re.search(r"Config\.SERVER_BUILDER:.*?Config\.CLIENT_BUILDER:.*?" + re.escape(call),
                                                      caller, re.S), f"{hold['mod_id']} key is no longer on the server spec")
    gate = method(javap(jar, hold["gate_class"]), hold["gate_method"])
    require(re.search(hold["gate"], gate, re.S), f"{hold['mod_id']} no longer checks the setting before its ticket call")
    if "member_condition" in hold:
        member, condition = hold["member_condition"]
        with ZipFile(jar) as archive:
            conditions = json.loads(archive.read(member)).get("conditions", [])
        require(conditions == [condition], f"{member} is no longer conditional on the held setting")
    settings = tomllib.loads(overlay_text)
    section, key = hold["path"]
    require(settings == {section: {key: False}}, f"{hold['overlay']} must set only {section}.{key} = false")
    expected_name = f"{hold['mod_id']}-{hold['type'].lower()}.toml"
    require(hold["overlay"].endswith("/" + expected_name), f"{hold['overlay']} is not the native file name {expected_name}")


def verify_mahoutsukai(lock_pins, upstream, overlay_bytes):
    hold = MAHOUTSUKAI
    jar = provider_jar(lock_pins, hold)
    original = upstream.read(hold["overlay"])
    require(original.count(hold["old"]) == 1, "The shipped Mahoutsukai familiar setting is no longer unique")
    require(overlay_bytes == original.replace(hold["old"], hold["new"]), "The Mahoutsukai overlay changes another setting")
    gate = method(javap(jar, hold["gate_class"]), hold["gate_method"])
    require(re.search(hold["gate"], gate, re.S), "Mahoutsukai no longer checks FAMILIAR_CHUNKLOADS before its ticket")
    return digest(original)


def publish(path, data):
    """Write a new output, or confirm a rebuild reproduced the existing one byte for byte."""
    if path.exists():
        require(path.read_bytes() == data, f"Rebuilt output differs from {path.name}; move the old output aside")
    else:
        path.write_bytes(data)


def main():
    require(digest(PACKAGE.read_bytes()) == PACKAGE_PIN, "Integrated.205 server package differs")
    with ZipFile(PACKAGE) as package, ZipFile(UPSTREAM) as upstream:
        lock = json.loads(package.read("release-lock.json"))
        require(lock["version"] == VERSION, "Unexpected release lock version")
        lock_pins = locked_jars(lock)
        names = set(package.namelist())
        overlays = {}
        for hold in [*SPEC_HOLDS, MAHOUTSUKAI]:
            destination = hold["overlay"]
            require(f"overlay/{destination}" not in names and destination not in lock["upstream_config_replacements"],
                    f"Integrated.205 already changes {destination}")
            overlays[destination] = (SOURCE / destination).read_bytes()
        for hold in SPEC_HOLDS:
            require(hold["overlay"] not in upstream.namelist(), f"Upstream now ships {hold['overlay']}")
            verify_spec_hold(lock_pins, hold, overlays[hold["overlay"]].decode("utf-8"))
        mahoutsukai_original = verify_mahoutsukai(lock_pins, upstream, overlays[MAHOUTSUKAI["overlay"]])

    OUT.mkdir(parents=True, exist_ok=True)
    archive = OUT / "claude-wave-chunks-native-config-holds-overlay.zip"
    with TemporaryDirectory(prefix="holds-", dir=OUT) as scratch:
        staged = Path(scratch) / archive.name
        write_zip(staged, overlays)
        archive_bytes = staged.read_bytes()
    publish(archive, archive_bytes)
    receipt = {
        "requirements": ["CHUNK-01", "CHUNK-03", "CHUNK-05"],
        "baseline": {"version": VERSION, "server_sha256": PACKAGE_PIN},
        "dedicated_overlay": archive.name, "overlay_sha256": digest(archive_bytes),
        "files": {name: digest(data) for name, data in sorted(overlays.items())},
        "providers": {hold["jar"]: {"sha256": hold["pin"], "setting": "/".join(hold.get("path", ["FAMILIAR_CHUNKLOADS"])),
                                    "native_release": hold["release"]} for hold in [*SPEC_HOLDS, MAHOUTSUKAI]},
        "original_mahoutsukai_config_sha256": mahoutsukai_original,
        "static_checks": "PASS exact pins, native key path/default/type, config file name, gating bytecode, single-key overlays",
        "minecraft_runtime": "NOT RUN",
    }
    publish(OUT / "native-config-holds-verified.json", (json.dumps(receipt, indent=2) + "\n").encode())
    print(receipt["static_checks"])
    print(archive, receipt["overlay_sha256"])


if __name__ == "__main__":
    main()
