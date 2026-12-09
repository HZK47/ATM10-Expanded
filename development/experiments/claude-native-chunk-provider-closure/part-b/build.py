"""Build and statically verify the part-B native chunk-provider holds and config overlays.

Offline only: javac/javap from the pinned Temurin JDK, platform JARs from testing/release-server-0.1.0-dev.integrated.21,
provider JARs from downloads/. Every input is checked by SHA-256 against the four Integrated.210 release locks.
Outputs go to testing/claude-native-chunk-provider-closure-b/ and are frozen: a rebuild must reproduce the same bytes.
No Minecraft launch.
"""
from hashlib import sha256
import json
import os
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

OUT = ROOT / "testing/claude-native-chunk-provider-closure-b"
JDK = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin")
PROFILE = ROOT / "testing/release-server-0.1.0-dev.integrated.21"
LIBRARIES = PROFILE / "libraries"
NEO = LIBRARIES / "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-universal.jar"
PATCHED = NEO.with_name("neoforge-21.1.266-server.jar")
SRG = LIBRARIES / "net/minecraft/server/1.21.1-20240808.144430/server-1.21.1-20240808.144430-srg.jar"
EXTRA = SRG.with_name("server-1.21.1-20240808.144430-extra.jar")
SPONGE = LIBRARIES / "net/fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/sponge-mixin-0.16.4+mixin.0.8.7.jar"
PLATFORM = {
    NEO: "5bea2a49d1d661159ad966c983543c21531a94760dd3db13544752a25e54dd14",
    PATCHED: "1e2d1236b58e4a975382a365fc6b91e2f2583a18fb3c4119700e17724b5f6331",
    SRG: "26ca9c40d7e1681190b428583c38816852218e78df3f8bdb60a59a78503aec71",
    EXTRA: "24a5d2d162cfad2a1a574c4d552e99dc6c6303a49d1e68b43a7b638f3b0930fd",
    SPONGE: "921a2ca066d82d15d2939efd5eb22754e308db74b1e4277130a76625c3638dfd",
}
NUCLEARCRAFT = ROOT / "downloads/candidates/NuclearCraft-1.21.1-1.3.14.jar"
GOETY = ROOT / "downloads/candidates/goety-3.2.3.jar"
PNEUMATICCRAFT = ROOT / "downloads/ServerFiles-8.6/mods/pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar"
PROVIDERS = {
    NUCLEARCRAFT: "d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f",
    GOETY: "aac7ab93f540d0c2994e90abdda9da71c652d110adae527bccfb7ea61142cb79",
    PNEUMATICCRAFT: "03fa26883002b4252ec669a277b6fecf3367284e333a2165178fd236056f0b15",
}
PNC_CONFIG = "config/pneumaticcraft-common.toml"
PNC_CONFIG_SHA = "a619019a9583d3167483ce166a0ecaf879a1db47e343cb611c2d0ecab87de899"
GOETY_CONFIG = "config/goety/goety-mobs.toml"
# Original ATM10 8.6 archives (docs/WORKSPACE.md pins).
ORIGINALS = {
    ROOT / "downloads/ServerFiles-8.6.zip": ("394e4b385e9e255eb031b2b9777235fea712360f8fe20965f1a85c754963c894", PNC_CONFIG),
    ROOT / "downloads/All-the-Mods-10-8.6.zip": ("752d966cbf3b0f73e76bff21eb79723a7fca71671ceca308f537d6dc41501c1d",
                                                 "overrides/" + PNC_CONFIG),
}
# version -> (server zip sha256, release-lock.json sha256, client zip sha256)
PACKAGES = {
    "0.1.0-dev.integrated.210": ("8badb8074983cfd863b00c640043c9de72328907c34f4bceb594f5a645a03b39",
                                 "229105155090fc3ce76cb3612387fe83b58b0aae06d55d24f73ed29f8e87eda5",
                                 "facea6c618c83d83d560f08e5caf62a169d0e3cf39207f189b263e217aedc269"),
    "0.1.0-dev.integrated.210-mobility.1": ("c1db848c6bfccac60600b5a1a46b1135054d1e1661a313e61a4dbc52027f6ab4",
                                            "2423356c7042fd5276fadb9294dcfcafb9b133047bc005ad0294971493bf872e",
                                            "7a619820a84ba5541f9f5e23e846d0395f51eac1cf1d7dde9574fc073bf745d6"),
    "0.1.0-dev.integrated.210-skyfall.1": ("41408b75cdae7aead2ae5ce7f346b59daaf1b17828785469b7d9bc33d1e64623",
                                           "84f66083ed732c5bcbae34d66f46aa0e94cbf814c9fa334348f426bdc4270a27",
                                           "4ceceb3f3146d05975ea1b4909a058aecd4a2197e056d107c0ec1ea38b88d495"),
    "0.1.0-dev.integrated.210-stellar.1": ("8df2eb4c65d342b7bc61b8795121c6b334c39398978f3787fe0246402b1c626e",
                                           "0c183e342caf62e03e0fb83aa2f08c43ac40f75ee355ea1d0e84994a0c4d28d3",
                                           "3473ba3ab53d9f4487e92e66eb46cec0c3c78b0ac96d03c4bf50f77f1eaee750"),
}
CONFIG_DESTINATIONS = ("goety-mobs.toml", "pneumaticcraft-common.toml")
FORCE = "TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;IIZZ)Z"
GOETY_HELD = ("ArcaBlockEntity", "NightBeaconBlockEntity", "OminousIdolBlockEntity", "ResonanceCrystalBlockEntity")
COMPONENTS = {
    "nuclearcraft-multitool-preload-lease": {
        "mod": "atmxncmultitoollease", "artifact": "atmx-nc-multitool-preload-lease-0.1.0.jar",
        "mixin": "dev.atmx.ncmultitoollease.mixin.MultitoolPreloadLeaseMixin", "provider": NUCLEARCRAFT,
    },
    "goety-block-chunk-load-hold": {
        "mod": "atmxgoetyblockhold", "artifact": "atmx-goety-block-chunk-load-hold-0.1.0.jar",
        "mixin": "dev.atmx.goetyblockhold.mixin.GoetyBlockChunkLoadHoldMixin", "provider": GOETY,
    },
}
RESULT = "PASS exact pins, native lifecycle bytecode, compiled server-only mixins, scoped config overlays"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path_or_bytes):
    data = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    return sha256(data).hexdigest()


def invoke(tool, *arguments, cwd=ROOT):
    return subprocess.check_output([str(JDK / f"{tool}.exe"), *map(str, arguments)], cwd=cwd,
                                   encoding="utf-8", errors="replace", timeout=120)


def javap(jar, class_name, option="-c"):
    return invoke("javap", "-p", "-constants", option, "-classpath", jar, class_name)


def method(bytecode, prefix):
    selected = [part for part in re.split(r"(?=^  [^ \r\n])", bytecode, flags=re.M) if part.startswith("  " + prefix)]
    require(len(selected) == 1, f"Expected one native method: {prefix}")
    return selected[0]


def verify_selection():
    for path, expected in {**PROVIDERS, **PLATFORM}.items():
        require(digest(path) == expected, f"Pinned input differs: {path.name}")
    absence = {}
    for archive_path, (archive_sha, pnc_entry) in ORIGINALS.items():
        require(digest(archive_path) == archive_sha, f"Original archive differs: {archive_path.name}")
        with ZipFile(archive_path) as original:
            raw = original.read(pnc_entry)
            names = original.namelist()
        require(digest(raw) == PNC_CONFIG_SHA
                and tomllib.loads(raw.decode())["drones"]["chunkload_offline_time"] == 300,
                f"Upstream PneumaticCraft config differs in {archive_path.name}")
        # Goety is a project-added mod: ATM10 8.6 ships no goety-mobs.toml, so Goety's compiled defaults are
        # the values the pack runs with today. This is asserted, not assumed.
        require(not any(n.endswith("goety-mobs.toml") or "/goety/" in n.lower() for n in names),
                f"{archive_path.name} now ships a Goety config; rebase the overlay onto it")
        absence[archive_path.name] = "no goety config; pneumaticcraft-common.toml = " + PNC_CONFIG_SHA
    owned = {spec["mod"] for spec in COMPONENTS.values()}
    for version, (server_sha, lock_sha, client_sha) in PACKAGES.items():
        base = ROOT / "testing/packaged-candidates" / version
        for side, expected in (("Server", server_sha), ("Client", client_sha)):
            package = base / f"ATM10-Expanded-{side}.zip"
            require(digest(package) == expected, f"{side} package differs: {version}")
            with ZipFile(package) as archive:
                names = archive.namelist()
                raw_lock = archive.read("release-lock.json" if side == "Server"
                                        else "overrides/atm10-expanded/release-lock.json")
            require(not any(n.endswith(CONFIG_DESTINATIONS) for n in names),
                    f"{side} package {version} already ships a config this lane overlays; rebase onto it")
            require(digest(raw_lock) == lock_sha, f"Release lock differs: {version} {side}")
        lock = json.loads(raw_lock)
        for key in ("overlay_sha256", "server_overlay_sha256", "upstream_config_replacements"):
            require(not any(d in json.dumps(lock.get(key, {})) for d in CONFIG_DESTINATIONS),
                    f"Lock {key} of {version} already maps a config this lane overlays; rebase onto it")
        jars = locked_jars(lock) | {row["filename"]: row["sha256"] for row in lock["additions"] if "filename" in row}
        for path, expected in PROVIDERS.items():
            require(jars.get(path.name) == expected, f"Provider not locked at pin in {version}: {path.name}")
        require(not any(row.get("mod_id") in owned for row in (*lock["additions"], *lock.get("replacements", ()))),
                f"A part-B mod is already packaged in {version}")
        absence[version] = "no goety-mobs.toml / pneumaticcraft-common.toml in either package or lock overlay maps"
    return absence


def inspect_nuclearcraft():
    multitool = javap(NUCLEARCRAFT, "igentuman.nc.item.MultitoolItem")
    tick = method(multitool, "public static void tickTasks(")
    require(multitool.count(FORCE) == 1 and tick.count(FORCE) == 1
            and re.search(r"iconst_1\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+" + re.escape(FORCE), tick)
            and "Bomb.TICKET_CONTROLLER" in tick and "TntBlock.explode" in tick and "Pu239BombBE.arm" in tick,
            "Multitool preload is no longer one persistent force-ticking add before detonation")
    bomb = javap(NUCLEARCRAFT, "igentuman.nc.setup.entries.Bomb")
    require("TicketController.\"<init>\":(Lnet/minecraft/resources/ResourceLocation;)V" in bomb
            and "LoadingValidationCallback" not in bomb,
            "The pu_239_bomb controller gained a validation callback; re-review the leak")
    be = javap(NUCLEARCRAFT, "igentuman.nc.block_entity.bomb.Pu239BombBE")
    require(FORCE in method(be, "private void forceChunk(") and "forceChunk:(Z)V" in method(be, "public void setRemoved("),
            "Pu239BombBE no longer owns its own add/release pair")


def inspect_goety():
    interface = javap(GOETY, "com.Polarice3.Goety.api.entities.IChunkLoader")
    block = method(interface, "public default void chunkLoadBlock(")
    require(block.index("shouldChunkLoad") < block.index("addRegionTicket") < block.index("removeRegionTicket")
            and "ChunkLoadData.addPosition" in block and "ChunkLoadData.removePosition" in block,
            "Native false branch no longer removes ticket and saved position")
    events = javap(GOETY, "com.Polarice3.Goety.common.events.ModEvents")
    replay = method(events, "private static void lambda$worldLoad$1(")
    require(replay.index("addRegionTicket") < replay.index("shouldChunkLoad") < replay.index("removeRegionTicket"),
            "World-load replay no longer re-checks shouldChunkLoad")
    tickets = javap(GOETY, "com.Polarice3.Goety.utils.ModTicketTypes")
    require(re.search(r"String goety:block\s+[^\n]*\n(?:[^\n]*\n){0,3}?\s+\d+: bipush\s+20", tickets),
            "goety:block ticket is no longer a 20-tick timed vanilla ticket")
    for name in GOETY_HELD:
        code = javap(GOETY, "com.Polarice3.Goety.common.blocks.entities." + name)
        require("public boolean shouldChunkLoad();" in code and "chunkLoadBlock:()V" in code,
                f"{name} no longer declares shouldChunkLoad and calls chunkLoadBlock")
    mobs = javap(GOETY, "com.Polarice3.Goety.config.MobsConfig")
    for key in ("stayingServantChunkLoad", "guardingServantChunkLoad"):
        require(re.search(r"String " + key + r"\s+\d+: iconst_1\s+\d+: invokevirtual[^\n]+define:\(Ljava/lang/String;Z\)",
                          mobs), f"Goety key {key} no longer defined with default true")
    main = javap(GOETY, "com.Polarice3.Goety.Goety")
    require("String goety/goety-mobs.toml" in main, "Goety mobs config file name changed")


def classpath(provider):
    flag = "-DlegacyClassPath="
    lines = NEO.with_name("win_args.txt").read_text(encoding="utf-8").splitlines()
    paths = next(line.removeprefix(flag) for line in lines if line.startswith(flag)).split(os.pathsep)
    libs = [(PROFILE / name).resolve(strict=True) for name in paths]
    require(all(path.is_relative_to(LIBRARIES) and path.suffix == ".jar" for path in libs) and SPONGE in libs,
            "Unexpected detached library scope")
    return os.pathsep.join(p.as_posix() for p in dict.fromkeys((PATCHED, SRG, EXTRA, NEO, provider, *libs)))


def text(folder, name):
    return (SOURCE / folder / name).read_text(encoding="utf-8").encode()


def build(folder, spec, scratch):
    classes = scratch / "classes"
    classes.mkdir()
    java = sorted(p.name for p in (SOURCE / folder).glob("*.java"))
    args = scratch / "compile.args"
    args.write_text("\n".join(("--release", "21", "-proc:none", "-encoding", "UTF-8",
                               "-classpath", f'"{classpath(spec["provider"])}"', "-d", f'"{classes.as_posix()}"',
                               *(f'"{(SOURCE / folder / n).as_posix()}"' for n in java))) + "\n", encoding="utf-8")
    invoke("javac", "@" + str(args), cwd=scratch)
    mixin_config = f'{spec["mod"]}.mixins.json'
    config = json.loads(text(folder, mixin_config))
    require(config["server"] == [spec["mixin"].rsplit(".", 1)[1]] and "mixins" not in config and "client" not in config,
            "Hold must load on the dedicated server only")
    meta = tomllib.loads(text(folder, "neoforge.mods.toml").decode())
    require(meta["mods"][0]["modId"] == spec["mod"], "Mod id mismatch")
    compiled = spec["mixin"].replace(".", "/") + ".class"
    require(sorted(p.relative_to(classes).as_posix() for p in classes.rglob("*.class")) == [compiled],
            "Unexpected extra compiled classes")
    artifact = scratch / spec["artifact"]
    write_zip(artifact, {"META-INF/neoforge.mods.toml": text(folder, "neoforge.mods.toml"),
                         mixin_config: text(folder, mixin_config), compiled: (classes / compiled).read_bytes()})
    verbose = javap(artifact, spec["mixin"], "-v")
    if folder.startswith("nuclearcraft"):
        require("Lorg/spongepowered/asm/mixin/injection/Redirect;" in verbose and "tickTasks()V" in verbose
                and "allow=1" in verbose and "require=1" in verbose and "addRegionTicket" in verbose
                and "TicketType.create" in verbose and "atmx_nc_multitool_preload" in verbose
                and "sipush        200" in verbose, "Compiled multitool redirect changed")
    else:
        require('value="HEAD"' in verbose and "cancellable=true" in verbose and "shouldChunkLoad()Z" in verbose
                and "CallbackInfoReturnable.setReturnValue" in verbose
                and all(f"com.Polarice3.Goety.common.blocks.entities.{n}" in verbose for n in GOETY_HELD)
                and "PithosBlockEntity" not in verbose, "Compiled Goety hold changed")
    return artifact.read_bytes()


def verify_configs():
    goety = tomllib.loads((SOURCE / "goety-servant-chunk-load-config" / GOETY_CONFIG).read_text(encoding="utf-8"))
    require(goety == {"Servants": {"stayingServantChunkLoad": False, "guardingServantChunkLoad": False}},
            "Goety overlay must set exactly the two stationary-servant keys to false")
    upstream = (ROOT / "downloads/ServerFiles-8.6" / PNC_CONFIG).read_bytes()
    overlay = (SOURCE / "pneumaticcraft-offline-chunkload-config" / PNC_CONFIG).read_bytes()
    require(digest(upstream) == PNC_CONFIG_SHA, "Extracted upstream PNC config differs from the original archive")
    a, b = upstream.splitlines(keepends=True), overlay.splitlines(keepends=True)
    diff = [(x, y) for x, y in zip(a, b, strict=True) if x != y]
    require(diff == [(b"\tchunkload_offline_time = 300" + a[0][len(a[0].rstrip(b"\r\n")):],
                      b"\tchunkload_offline_time = 1" + a[0][len(a[0].rstrip(b"\r\n")):])]
            and tomllib.loads(overlay.decode())["drones"]["chunkload_offline_time"] == 1,
            "PNC overlay must differ from upstream in exactly the offline-time line")
    return {"goety": digest((SOURCE / "goety-servant-chunk-load-config" / GOETY_CONFIG).read_bytes()),
            "pneumaticcraft": digest(overlay)}


def publish(path, payload):
    if path.exists():
        require(path.read_bytes() == payload, f"Frozen output differs: {path.name}")
    else:
        with path.open("xb") as stream:
            stream.write(payload)


def main():
    absence = verify_selection()
    inspect_nuclearcraft()
    inspect_goety()
    config_pins = verify_configs()
    OUT.mkdir(exist_ok=True)
    artifacts = {}
    for folder, spec in COMPONENTS.items():
        with TemporaryDirectory(prefix=folder + "-", dir=OUT) as scratch:
            payload = build(folder, spec, Path(scratch))
        publish(OUT / spec["artifact"], payload)
        artifacts[spec["artifact"]] = digest(payload)
    receipt = {
        "requirements": ["CHUNK-01", "CHUNK-04", "CHUNK-05", "CHUNK-06"],
        "result": RESULT,
        "artifacts_sha256": artifacts,
        "config_overlays_sha256": {GOETY_CONFIG: config_pins["goety"], PNC_CONFIG: config_pins["pneumaticcraft"]},
        "upstream_config_sha256": {PNC_CONFIG: PNC_CONFIG_SHA},
        "provider_sha256": {p.name: s for p, s in PROVIDERS.items()},
        "platform_sha256": {p.name: s for p, s in PLATFORM.items()},
        "release_packages_sha256": {v: {"server": s, "lock": l, "client": c} for v, (s, l, c) in PACKAGES.items()},
        "original_archives_sha256": {p.name: s for p, (s, _) in ORIGINALS.items()},
        "config_destination_absence": absence,
        "goety_mobs_base": "none shipped (ATM10 8.6 and Integrated.210); Goety 3.2.3 compiled defaults apply",
        "editable_source_sha256": {p.relative_to(SOURCE).as_posix(): digest(p.read_bytes())
                                   for p in sorted(SOURCE.rglob("*")) if p.is_file() and p.suffix != ".jar"
                                   and p.name not in ("build.py", "README.md", "proposed-plan.json")},
        "dedicated_server_only": True,
        "minecraft_runtime": "NOT RUN (live testing hold)",
    }
    publish(OUT / "verification.json", (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())
    print(RESULT)
    for name, pin in artifacts.items():
        print(OUT / name, pin)
    print(OUT / "verification.json", digest(OUT / "verification.json"))


if __name__ == "__main__":
    main()
