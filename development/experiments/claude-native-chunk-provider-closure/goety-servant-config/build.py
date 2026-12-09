"""Verify and stage the Goety servant chunk-load config overlay (CHUNK-01, CHUNK-04, CHUNK-05).

No JAR. The overlay is config/goety/goety-mobs.toml (dedicated server). This script:
- verifies the four exact Integrated.209 package pairs, their locks and the Goety 3.2.3 pin;
- verifies no package ships config/goety/goety-mobs.toml yet (only goety-spells.toml is under config/goety/);
- proves Goety registers MobsConfig.SPEC as a COMMON config named goety/goety-mobs.toml;
- replays the ModConfigSpec.Builder push/pop/define calls of MobsConfig.<clinit> to prove each key's TOML
  path, its boolean default (true) and the static field it is stored in;
- proves the servant shouldChunkLoad paths read exactly those fields and gate the goety:servant ticket;
- parses the overlay with tomllib and asserts the exact values;
- writes the overlay and verification.json to testing/claude-native-chunk-provider-closure/goety-servant-config/.

Run: py -3.13 -B development/experiments/claude-native-chunk-provider-closure/goety-servant-config/build.py
"""
from hashlib import sha256
from pathlib import Path
import re
import sys
import tomllib
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parents[0] / "common"))
import closure_build as cb  # noqa: E402

NAME = "goety-servant-config"
GOETY = cb.CANDIDATES / "goety-3.2.3.jar"
GOETY_SHA = "aac7ab93f540d0c2994e90abdda9da71c652d110adae527bccfb7ea61142cb79"
DESTINATION = "config/goety/goety-mobs.toml"
OVERLAY = SOURCE / DESTINATION
PKG = "com.Polarice3.Goety."
BUILDER = "ModConfigSpec$Builder."
# (TOML path) -> (MobsConfig field, native default, policy value)
KEYS = {
    ("Servants", "stayingServantChunkLoad"): ("StayingServantChunkLoad", True, False),
    ("Servants", "guardingServantChunkLoad"): ("GuardingServantChunkLoad", True, False),
    ("Servants", "followingServantChunkLoad"): ("FollowingServantChunkLoad", True, True),
    ("Servants", "Natural Servants", "blackBeastChunkLoad"): ("BlackBeastChunkLoad", True, False),
    ("Servants", "Illager Servants", "illagerServantChunkLoadMark"): ("IllagerServantChunkLoadMark", True, False),
    ("Servants", "Illager Servants", "illagerServantChunkLoadRaid"): ("IllagerServantChunkLoadRaid", True, False),
}
EXPECTED_OVERLAY = {"Servants": {
    "stayingServantChunkLoad": False, "guardingServantChunkLoad": False, "followingServantChunkLoad": True,
    "Natural Servants": {"blackBeastChunkLoad": False},
    "Illager Servants": {"illagerServantChunkLoadMark": False, "illagerServantChunkLoadRaid": False}}}
ADD_TICKET = "ServerChunkCache.addRegionTicket:(Lnet/minecraft/server/level/TicketType;Lnet/minecraft/world/level/ChunkPos;ILjava/lang/Object;)V"


def replay_builder(clinit):
    """Replay ModConfigSpec.Builder push/pop/define in order. Return {path tuple: (default, field)} for booleans."""
    stack, last_string, previous, pending, found = [], None, None, None, {}
    for line in clinit.splitlines():
        match = re.match(r"\s*\d+: (\S+)\s*(.*)", line)
        if not match:
            continue
        opcode, rest = match.groups()
        string = re.search(r"// String (.+)$", rest)
        if opcode in ("ldc", "ldc_w") and string:
            last_string = string.group(1)
        elif BUILDER + "push:(Ljava/lang/String;)" in rest:
            stack.append(last_string)
        elif BUILDER + "pop:()" in rest:
            stack.pop()
        elif BUILDER + "pop:(I)" in rest:
            raise ValueError("Unexpected multi-level pop in MobsConfig")
        elif BUILDER + "define:(Ljava/lang/String;Z)" in rest:
            cb.require(previous in ("iconst_0", "iconst_1"), f"Non-constant boolean default for {last_string}")
            pending = (tuple([*stack, last_string]), previous == "iconst_1")
        elif opcode == "putstatic" and pending:
            field = re.search(r"Field (\w+):", rest).group(1)
            cb.require(pending[0] not in found, f"Duplicate key path {pending[0]}")
            found[pending[0]] = (pending[1], field)
            pending = None
        previous = opcode
    cb.require(not stack, f"Unbalanced builder sections at end of MobsConfig: {stack}")
    return found


def config_value(field):
    return (rf"\d+: getstatic\s+#\d+\s+// Field com/Polarice3/Goety/config/MobsConfig\.{field}:\S+\s+"
            r"\d+: invokevirtual[^\n]+ConfigValue\.get:\(\)Ljava/lang/Object;\s+\d+: checkcast[^\n]+Boolean\s+"
            r"\d+: invokevirtual[^\n]+Boolean\.booleanValue:\(\)Z")


def verify_registration():
    main = cb.inspect(GOETY, PKG + "Goety")
    cb.require(re.search(r"ModConfig\$Type\.COMMON:[^\n]+\s+\d+: getstatic[^\n]+MobsConfig\.SPEC:[^\n]+\s+"
                         r"\d+: ldc\S*\s+#\d+\s+// String goety/goety-mobs\.toml\s+"
                         r"\d+: invokevirtual[^\n]+ModContainer\.registerConfig:\(Lnet/neoforged/fml/config/ModConfig\$Type;"
                         r"Lnet/neoforged/fml/config/IConfigSpec;Ljava/lang/String;\)V", main),
               "MobsConfig.SPEC is no longer a COMMON config named goety/goety-mobs.toml")
    return {"type": "COMMON", "file": "goety/goety-mobs.toml", "registration": PKG + "Goety.<init> ModContainer.registerConfig"}


def verify_keys():
    found = replay_builder(cb.method(cb.inspect(GOETY, PKG + "config.MobsConfig"), "static {}"))
    proven = {}
    for path, (field, default, _) in KEYS.items():
        cb.require(path in found, f"Goety key path no longer exists: {path}")
        cb.require(found[path] == (default, field), f"Goety key {path} changed: {found[path]}")
        proven[".".join(f'"{p}"' if " " in p else p for p in path)] = {"field": field, "default": default}
    return proven


def verify_gates():
    loader = cb.inspect(GOETY, PKG + "api.entities.IChunkLoader")
    tickets = cb.inspect(GOETY, PKG + "utils.ModTicketTypes")
    cb.require(re.search(r"String goety:servant\s+\d+: invokedynamic[^\n]+\s+\d+: bipush\s+40\s+"
                         r"\d+: invokestatic[^\n]+TicketType\.create:\(Ljava/lang/String;Ljava/util/Comparator;I\)", tickets),
               "goety:servant is no longer a 40-tick timed vanilla ticket")
    chunk_load = cb.method(loader, "public default void chunkLoad()")
    target = cb.method(loader, "public default void chunkLoadTarget(")
    for name, code in (("chunkLoad", chunk_load), ("chunkLoadTarget", target)):
        cb.require(code.count("InterfaceMethod shouldChunkLoad:()Z") == 1 and code.count(ADD_TICKET) == 1
                   and code.index("shouldChunkLoad:()Z") < code.index("ModTicketTypes.SERVANT") < code.index(ADD_TICKET)
                   and "removeRegionTicket" not in code and "ChunkLoadData" not in code,
                   f"IChunkLoader.{name} no longer gates a single unsaved goety:servant add on shouldChunkLoad")
    cb.require(re.search(r"bipush\s+9\s+\d+: aload_1\s+\d+: invokevirtual[^\n]+" + re.escape(ADD_TICKET), target),
               "chunkLoadTarget radius changed")
    servant = cb.inspect(GOETY, PKG + "api.entities.ally.IServant")
    should = cb.method(servant, "public default boolean shouldChunkLoad()")
    cb.require(re.search(r"getTrueOwner:\(\)Lnet/minecraft/world/entity/LivingEntity;\s+\d+: instanceof[^\n]+"
                         r"net/minecraft/world/entity/player/Player\s+\d+: ifeq", should), "Servant loading no longer requires a Player owner")
    order = []
    for mode, field in (("isStaying", "StayingServantChunkLoad"), ("isGuardingArea", "GuardingServantChunkLoad"),
                        ("isFollowing", "FollowingServantChunkLoad")):
        match = re.search(rf"InterfaceMethod {mode}:\(\)Z\s+\d+: ifeq\s+\d+\s+" + config_value(field) + r"\s+\d+: ireturn", should)
        cb.require(match, f"IServant.shouldChunkLoad no longer returns {field} for {mode}")
        order.append(match.start())
    cb.require(order == sorted(order) and should.rstrip().endswith("ireturn") and "iconst_1" not in should,
               "IServant.shouldChunkLoad has another true path")
    tick = cb.method(servant, "public default void servantTick()")
    cb.require("InterfaceMethod chunkLoad:()V" in tick, "servantTick no longer drives chunkLoad")
    beast = cb.inspect(GOETY, PKG + "common.entities.ally.BlackBeast")
    beast_should = cb.method(beast, "public boolean shouldChunkLoad()")
    cb.require("Summoned.shouldChunkLoad:()Z" in beast_should and "getPrey:" in beast_should
               and re.search(config_value("BlackBeastChunkLoad"), beast_should) and beast_should.count("MobsConfig.") == 1,
               "BlackBeast prey loading is no longer gated by BlackBeastChunkLoad")
    cb.require("Method chunkLoadTarget:(Lnet/minecraft/core/BlockPos;)V" in beast, "BlackBeast no longer loads its prey position")
    raider = cb.inspect(GOETY, PKG + "common.entities.ally.illager.raider.RaiderServant")
    raider_should = cb.method(raider, "public boolean shouldChunkLoad()")
    cb.require("Summoned.shouldChunkLoad:()Z" in raider_should and "getMarked:" in raider_should and "isRaiding:" in raider_should
               and re.search(config_value("IllagerServantChunkLoadMark"), raider_should)
               and re.search(config_value("IllagerServantChunkLoadRaid"), raider_should)
               and set(re.findall(r"MobsConfig\.(\w+):", raider_should)) == {"IllagerServantChunkLoadMark", "IllagerServantChunkLoadRaid"},
               "RaiderServant mark/raid loading is no longer gated by the illager keys")
    cb.require("Method chunkLoadTarget:(Lnet/minecraft/core/BlockPos;)V" in raider, "RaiderServant no longer loads its target")
    summoned = cb.inspect(GOETY, PKG + "common.entities.ally.Summoned")
    cb.require("shouldChunkLoad" not in summoned and "implements com.Polarice3.Goety.api.entities.ally.IServant" in summoned,
               "Summoned now overrides the IServant shouldChunkLoad default")
    # Exactly these classes read the six keys.
    readers = {}
    with ZipFile(GOETY) as archive:
        for name in archive.namelist():
            if name.endswith(".class"):
                data = archive.read(name)
                hits = sorted(field for field, *_ in KEYS.values() if field.encode() in data)
                if hits:
                    readers[name] = hits
    cb.require(set(readers) == {"com/Polarice3/Goety/api/entities/ally/IServant.class",
                                "com/Polarice3/Goety/common/entities/ally/BlackBeast.class",
                                "com/Polarice3/Goety/common/entities/ally/illager/raider/RaiderServant.class",
                                "com/Polarice3/Goety/config/MobsConfig.class"}, f"Unexpected key readers: {sorted(readers)}")
    return {
        "ticket": "goety:servant vanilla region ticket, timeout 40 ticks, renewed per tick while shouldChunkLoad, not saved",
        "IServant.shouldChunkLoad": "getTrueOwner() instanceof Player, then staying->StayingServantChunkLoad, "
                                    "guarding->GuardingServantChunkLoad, following->FollowingServantChunkLoad, else false",
        "IServant.servantTick": "calls IChunkLoader.chunkLoad (radius selfLoadRadius()=5 around the servant)",
        "BlackBeast.shouldChunkLoad": "super OR (prey != null AND BlackBeastChunkLoad); prey branch has no owner-Player check; "
                                      "chunkLoadTarget(prey pos) radius 9",
        "RaiderServant.shouldChunkLoad": "super OR marked->IllagerServantChunkLoadMark OR raiding->IllagerServantChunkLoadRaid "
                                         "OR celebrating->(Mark OR Raid); chunkLoadTarget(target pos) radius 9",
        "key_readers": {name: hits for name, hits in sorted(readers.items())},
    }


def verify_packages():
    absent = (f"overlay/{DESTINATION}",)
    locks = cb.verify_pairs({GOETY.name: GOETY_SHA}, absent_overlays=absent)
    for version, lock in locks.items():
        for key in ("overlay_sha256", "server_overlay_sha256"):
            cb.require(DESTINATION not in lock.get(key, {}), f"{version} {key} already has {DESTINATION}")
        cb.require(DESTINATION not in lock.get("upstream_config_replacements", ()), f"{version} replaces {DESTINATION}")
        server = cb.ROOT / "testing/packaged-candidates" / version / "ATM10-Expanded-Server.zip"
        with ZipFile(server) as archive:
            goety = sorted(n for n in archive.namelist() if n.startswith("overlay/config/goety/"))
        cb.require(goety == ["overlay/config/goety/goety-spells.toml"], f"{version} config/goety entries changed: {goety}")
    for upstream in ("ServerFiles-8.6.zip", "All-the-Mods-10-8.6.zip"):
        with ZipFile(cb.ROOT / "downloads" / upstream) as archive:
            cb.require(not any("goety" in n.lower() and not n.endswith(".jar") for n in archive.namelist()),
                       f"{upstream} now ships a Goety config")
    return sorted(locks)


def main():
    cb.check(GOETY, GOETY_SHA)
    with ZipFile(GOETY) as archive:
        manifest = archive.read("META-INF/MANIFEST.MF").decode()
    cb.require("Implementation-Version: 3.2.3" in manifest and cb.mod_metadata(GOETY)["modId"] == "goety",
               "Goety metadata differs")
    versions = verify_packages()
    registration = verify_registration()
    keys = verify_keys()
    gates = verify_gates()
    payload = OVERLAY.read_text(encoding="utf-8").encode()
    cb.require(b"\r" not in payload, "Overlay must use LF line endings")
    parsed = tomllib.loads(payload.decode())
    cb.require(parsed == EXPECTED_OVERLAY, f"Overlay values differ: {parsed}")
    for path, (_, _, policy) in KEYS.items():
        node = parsed
        for part in path:
            node = node[part]
        cb.require(node is policy, f"Policy value differs for {path}")
    receipt = {
        "requirements": ["CHUNK-01", "CHUNK-04", "CHUNK-05"],
        "component": NAME,
        "overlay_destination": DESTINATION, "side": "server",
        "baseline_versions": versions,
        "provider_sha256": {GOETY.name: GOETY_SHA},
        "config": registration,
        "native_keys": keys,
        "policy": {".".join(path): policy for path, (_, _, policy) in KEYS.items()},
        "native_gates": gates,
        "editable_source_sha256_lf": {name: sha256((SOURCE / name).read_text(encoding="utf-8").encode()).hexdigest()
                                      for name in ("build.py", "README.md", DESTINATION)},
        "static_checks": "PASS pins, absence, COMMON registration and file name, builder replay of key paths/defaults/fields, "
                         "servant gating bytecode, exact overlay values",
        "unverified_runtime": ["NeoForge correcting the partial COMMON file while keeping these values",
                               "staying/guarding servant, Black Beast hunt and illager mark/raid no longer hold chunks",
                               "following servant still loads with its owner"],
    }
    cb.write_outputs(NAME, {"goety-mobs.toml": payload}, receipt)
    print("PASS", receipt["static_checks"])


if __name__ == "__main__":
    main()
