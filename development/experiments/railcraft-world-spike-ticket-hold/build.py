"""Compile and verify the dedicated Railcraft World Spike ticket hold."""

from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import re
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
REFERENCE = run_path(str(SOURCE.parent / "resonanz-observer-ticket-hold/build.py"))
MOD = "atmxrailspikehold"
OUT = ROOT / "testing/railcraft-world-spike-ticket-hold-build"
ARTIFACT = "atmx-railcraft-world-spike-ticket-hold-0.1.0.jar"
PROVIDER = ROOT / "downloads/ServerFiles-8.6/mods/railcraft-reborn-1.21.1-1.2.17.jar"
PROVIDER_SHA = "84259653468625c06ef46e0ef837afc87a0af4cd96fd9b10f8cd8da5b4830d9e"
BLOCK = "mods.railcraft.world.level.block.worldspike.WorldSpikeBlock"
CART = "mods.railcraft.world.entity.vehicle.WorldSpikeMinecart"
ENTITY = "mods.railcraft.world.level.block.entity.worldspike.WorldSpikeBlockEntity"
RESTORE = ENTITY + "$RailcraftValidationTicket"
MANAGER = "net.neoforged.neoforge.common.world.chunk.ForcedChunkManager"
UUID_TICKET = "net/neoforged/neoforge/common/world/chunk/TicketController.forceChunk:(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;IIZZ)Z"
RESULT = "PASS native Railcraft block and UUID retirement, repeat restart and owner isolation"


def checked(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def selected():
    profiles = {}
    for mode in ("", "-stellar-1", "-mobility-1", "-skyfall-1"):
        ref = ROOT / f"reference/audits/integrated-development-candidate-202{mode}.json"
        receipt = json.loads(ref.read_bytes())
        directory = ROOT / receipt["archive_directory"]
        files = [directory / f"ATM10-Expanded-{side}.zip" for side in ("Client", "Server")]
        checked({f.name: fingerprint(f) for f in files} == receipt["archive_sha256"], "Candidate archive changed")
        with ZipFile(files[0]) as client, ZipFile(files[1]) as server:
            raw = server.read("release-lock.json")
            checked(raw == client.read("overrides/atm10-expanded/release-lock.json")
                    and sha256(raw).hexdigest() == receipt["shared_lock_sha256"], "Candidate lock changed")
            lock = json.loads(raw)
            pins = REFERENCE["locked_jars"](lock)
            checked(pins.get(PROVIDER.name) == PROVIDER_SHA and
                    pins.get(REFERENCE["COORDINATOR"].name) == REFERENCE["COORDINATOR_SHA"],
                    "Native Railcraft or shared quota authority changed")
            checked(MOD not in {row["mod_id"] for row in lock["additions"]}, "Railcraft hold already selected")
        profiles[receipt["version"]] = {"archive_sha256": receipt["archive_sha256"],
                                        "shared_lock_sha256": receipt["shared_lock_sha256"]}
    return profiles


def native_paths():
    inspect, method = REFERENCE["inspect"], REFERENCE["method"]
    block = inspect(PROVIDER, BLOCK)
    native_add = method(block, "public void onPlace(")
    native_remove = method(block, "public void onRemove(")
    force = method(block, "private void forceChunk(")
    checked(re.search(r"iconst_1\s+\d+: invokevirtual .*// Method forceChunk:", native_add)
            and re.search(r"iconst_0\s+\d+: invokevirtual .*// Method forceChunk:", native_remove)
            and force.count("TicketController.forceChunk:") == 1
            and "Lnet/minecraft/core/BlockPos;IIZZ)Z" in force, "Native stationary add/release changed")

    cart = inspect(PROVIDER, CART)
    tick = method(cart, "public void tick();")
    calls = re.findall(r"iconst_([01])\s+\d+: iconst_0\s+\d+: invokevirtual .*// Method "
                       + re.escape(UUID_TICKET), tick)
    remainder = cart[cart.index(tick) + len(tick):]
    checked(calls == ["1", "0"] and remainder.count(UUID_TICKET) == 1
            and re.search(r"iconst_0\s+\d+: iconst_0\s+\d+: invokevirtual .*// Method "
                          + re.escape(UUID_TICKET), remainder), "Native moving add/release changed")

    owner = inspect(PROVIDER, "mods.railcraft.Railcraft")
    restore = method(inspect(PROVIDER, RESTORE), "public void validateTickets(")
    checked("String ticket_controller" in owner and "RailcraftValidationTicket" in owner
            and "TicketHelper.getBlockTickets:" in restore and "TicketHelper.getEntityTickets:" in restore
            and "TicketHelper.removeAllTickets:(Ljava/util/UUID;)V" not in restore,
            "Railcraft's ticket ownership or startup validator changed")
    neo = inspect(REFERENCE["NEO"], MANAGER)
    reattach = method(neo, "public static void reinstatePersistentChunks(")
    checked(reattach.index("gatherTicketsById") < reattach.index("List.forEach")
            < reattach.index("Method reinstatePersistentChunks:"), "Native validation moved after saved attach")
    return {
        "controller": "railcraft:ticket_controller",
        "stationary": {"add": BLOCK + ".onPlace → forceChunk(true)", "release": BLOCK + ".onRemove → forceChunk(false)"},
        "moving": {"add": CART + ".tick UUID forceChunk ordinal 0", "release": "tick UUID forceChunk ordinal 1 and removal"},
        "startup": RESTORE + ".validateTickets(ServerLevel,TicketHelper)",
        "native_force_ticks": False,
    }


def args_file(path, args):
    path.write_text("\n".join(f'"{arg}"' for arg in args) + "\n", encoding="utf-8", newline="\n")
    return "@" + str(path)


def compile_and_check(work):
    invoke = REFERENCE["invoke"]
    classpath = REFERENCE["classpath"]().split(os.pathsep)
    classpath.remove(REFERENCE["PROVIDER"].as_posix())
    classpath.append(PROVIDER.as_posix())
    dependency_path = os.pathsep.join(classpath)
    classes = work / "classes"
    classes.mkdir()
    parameters = ("--release", "21", "-proc:none", "-encoding", "UTF-8", "-classpath", dependency_path,
                  "-d", classes.as_posix(), *(p.as_posix() for p in sorted(SOURCE.glob("*.java"))))
    invoke("javac", args_file(work / "compile.args", parameters), cwd=work)
    fixture_args = ("-Xmx256m", "-classpath", os.pathsep.join((classes.as_posix(), dependency_path)),
                    "dev.atmx.railspikehold.WorldSpikeTicketFixture")
    result = invoke("java", args_file(work / "fixture.args", fixture_args), cwd=work)
    checked(RESULT in result.splitlines(), result)

    config = f"{MOD}.mixins.json"
    meta = "META-INF/neoforge.mods.toml"
    paths = ("RailcraftSavedTickets", "mixin/WorldSpikeBlockHold", "mixin/WorldSpikeCartHold", "mixin/WorldSpikeSavedHold")
    members = {f"dev/atmx/railspikehold/{name}.class":
               (classes / f"dev/atmx/railspikehold/{name}.class").read_bytes() for name in paths}
    members.update({config: (SOURCE / config).read_bytes(), meta: (SOURCE / "neoforge.mods.toml").read_bytes()})
    checked(json.loads(members[config])["server"] == ["WorldSpikeBlockHold", "WorldSpikeCartHold", "WorldSpikeSavedHold"],
            "Companion includes unexpected bindings")
    artifact = work / ARTIFACT
    REFERENCE["write_zip"](artifact, members)
    with ZipFile(artifact) as packaged:
        checked(set(packaged.namelist()) == members.keys() and packaged.testzip() is None,
                "Artifact readback differs")
    return artifact.read_bytes()


def main():
    checked(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Use the isolated build output")
    checked(fingerprint(PROVIDER) == PROVIDER_SHA, "The exact Railcraft provider differs")
    for path, pin in REFERENCE["PLATFORM"].items():
        checked(fingerprint(path) == pin, f"Changed native runtime input: {path.name}")
    profiles = selected()
    hooks = native_paths()
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="world-spike-", dir=OUT) as scratch:
        payload = compile_and_check(Path(scratch))
    record = {"requirements": ["CHUNK-04", "CHUNK-05", "CHUNK-06"],
              "archive": ARTIFACT, "archive_sha256": sha256(payload).hexdigest(), "profiles": profiles,
              "native_provider_sha256": {PROVIDER.name: PROVIDER_SHA, **{p.name: h for p,h in REFERENCE["PLATFORM"].items()}},
              "native_hooks": hooks, "dedicated_server_only": True, "detached": RESULT, "minecraft_launched": False,
              "source_sha256": {p.name: fingerprint(p) for p in sorted(SOURCE.iterdir()) if p.is_file()}}
    REFERENCE["publish"](OUT / ARTIFACT, payload)
    REFERENCE["publish"](OUT / "verification.json", (json.dumps(record, indent=2) + "\n").encode())
    print(RESULT)
    print(record["archive_sha256"], OUT / ARTIFACT)


if __name__ == "__main__":
    main()

