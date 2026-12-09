"""Generate and statically verify the Mekanism radiation reach hold against Integrated.214 (all four variants).

Run from the workspace root: py -3.13 -B development/experiments/claude-lead216-mp03-radiation/verify.py
Writes only testing/claude-lead216-mp03-radiation/. No Minecraft launch.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_candidate import compose, load_plan, overlay_files, require_baseline
from build_release import locked_jars

KEY = "mekanism-radiation-reach-hold"
OUT = ROOT / "testing/claude-lead216-mp03-radiation"
DEST = "config/Mekanism/general.toml"
SOURCE = OUT / DEST
UPSTREAM_SHA = "4cb9d1354d1ab1ca933ada13c19053f488eddb88a36f67118202e14e257de062"
SERVER_FILES = ROOT / "downloads/ServerFiles-8.6.zip"
CLIENT_PACK = ROOT / "downloads/All-the-Mods-10-8.6.zip"
JAR_PATH = "mods/Mekanism-1.21.1-10.7.19.85.jar"
JAR = ROOT / "downloads/ServerFiles-8.6" / JAR_PATH
JAR_SHA = "004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43"
JAVAP = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/javap.exe")
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
PLAN_STEM = "integrated-development-candidate-214"
# variant suffix -> receipt sha, client zip, server zip, shared lock
PIN = {
    "": ("1d21c6009c1d283a29d9acc16b61c012651eca5a387bc89abfa0be6886edc468", "e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b", "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd", "10d7b3158ab0116ea25573bc8f6a78b8ab351ebcabc399b69e18db7c84546d37"),
    "-stellar-1": ("bc4cba03fa1dbc24ce4444a6031341530e169cfbc453067fe0fa53d148417e01", "df4bd8dea9b81eaf537efcf19d4e8dfcb715df53c3d8e52e459e8ca6dbcdba41", "2c41b2946d1d5998ba23817869246a3caa534f86b5bb069036b2cf308a57dbdc", "635a767fcaee4250da3535dcfb542daa0cc7413aac1327d860a9ea14178e337a"),
    "-mobility-1": ("87e911670fe5ba4fc077ecb992981b00e79e34b281b0f0ae34af7c4f74c27bf8", "cb815c7bb2c61ea7815d59abd27d72d6505198b109270c371204d558b970ad17", "6a0e7fa3f4f4b880b1f813ea9645446bb981f071eba6839390bca12f5f5e8d29", "4a1dd0999276b9d736da8640ba2b5a2e5f3ed5bc1348b133dcd71694f74f5dfb"),
    "-skyfall-1": ("a0bab3e7920cda4e9b0acedaaad740ec18c391b19f3367b47f8397967292c14e", "8a6e569e46e525e77ad8e85ff84f96255cb33e384c9f445e78d7067f55f504ee", "6838960e519c1e06c95d342bc8f9918abd1a01fc428d1088e052f1cee37e1963", "5bd2f5b305c19a77406105fb8f957632a091dff59e038b54d4f604242e415002"),
}
# Integrated.215 additions named by the lead: none may own the destination.
NEIGHBOURS = ("claude-lead211-permissions-oritech-frame-claims", "claude-lead211-quests-215",
              "claude-lead211-energy-section-writers", "claude-lead211-defense-guide",
              "claude-lead211-nuclear-fission-meltdown-hold")


def digest(raw):
    return sha256(raw).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def generate():
    """Full upstream file with exactly one value changed: radiation.chunkCheckRadius 5 -> 1."""
    with ZipFile(SERVER_FILES) as server, ZipFile(CLIENT_PACK) as client:
        upstream = server.read(DEST)
        require(digest(upstream) == UPSTREAM_SHA and digest(client.read("overrides/" + DEST)) == UPSTREAM_SHA,
                "Upstream general.toml differs between ServerFiles and the client pack or from the pin")
    text = upstream.decode("utf-8")
    pattern = re.compile(r"(\[radiation\]\r?\n(?:[^\[]*?\r?\n)*?\tchunkCheckRadius = )5(\r?\n)")
    updated, count = pattern.subn(r"\g<1>1\2", text, count=1)
    require(count == 1 and updated != text, "chunkCheckRadius key not found exactly once in [radiation]")
    old, new = text.splitlines(), updated.splitlines()
    changed = [(a, b) for a, b in zip(old, new) if a != b]
    require(len(old) == len(new) and changed == [("\tchunkCheckRadius = 5", "\tchunkCheckRadius = 1")],
            "Only the chunkCheckRadius line may change")
    require("\tenabled = true" in updated.split("[radiation]")[1].split("[")[0], "Radiation must stay enabled")
    raw = updated.encode("utf-8")
    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    if SOURCE.exists():
        require(SOURCE.read_bytes() == raw, "Frozen generated overlay differs")
    else:
        SOURCE.write_bytes(raw)
    return raw


def javap(cls):
    return subprocess.run([str(JAVAP), "-p", "-c", "-constants", "-classpath", str(JAR), cls],
                          capture_output=True, text=True, check=True).stdout


def method(listing, signature):
    start = listing.index(signature)
    end = listing.find("\n\n", start)
    return listing[start:end if end > 0 else None]


def bytecode_check():
    require(digest(JAR.read_bytes()) == JAR_SHA, "Mekanism JAR differs")
    facts = {}
    general = javap("mekanism.common.config.GeneralConfig")
    radius = general[general.index("String chunkCheckRadius"):][:900]
    require(re.search(r"iconst_5\s*\n\s*\d+: iconst_1\s*\n\s*\d+: bipush\s+100\s*\n", radius)
            and "defineInRange:(Ljava/lang/String;III)" in radius and "radiationChunkCheckRadius" in radius,
            "chunkCheckRadius is no longer defineInRange(default 5, 1..100)")
    require("ModConfig$Type.SERVER" in method(general, "getConfigType()"), "GeneralConfig is no longer a SERVER config")
    facts["chunkCheckRadius"] = "defineInRange default 5, range 1..100, SERVER config"

    data = javap("mekanism.common.lib.radiation.RadiationLevelData")
    lam = method(data, "lambda$static$0()")
    require("radiationChunkCheckRadius" in lam and "bipush        16" in lam and "imul" in lam,
            "MAX_BLOCK_RANGE is no longer chunkCheckRadius * 16")
    add = method(data, "void addNew(")
    require("MAX_BLOCK_RANGE" in add and "IndexedCuboidMap.track:(Ljava/lang/Object;Lnet/minecraft/core/BlockPos;I)V" in add,
            "Sources are no longer tracked with MAX_BLOCK_RANGE")
    level = method(data, "getRadiationLevelAndMaxMagnitude(net.minecraft.core.BlockPos)")
    require("IndexedCuboidMap.find:(Lnet/minecraft/core/BlockPos;)" in level and "RadiationUtil.computeExposure" in level,
            "Exposure no longer sums only sources whose tracked cuboid holds the position")
    facts["reach"] = "source tracked in cuboid +-(chunkCheckRadius*16) blocks; level sums only sources found at the position"

    cuboid = javap("mekanism.common.lib.collection.IndexedCuboidMap")
    track = method(cuboid, "public void track(VALUE, net.minecraft.core.BlockPos, int);")
    require(track.count("isub") == 3 and track.count("iadd") == 3, "track(pos, range) is no longer pos +- range on all axes")

    util = javap("mekanism.common.lib.radiation.RadiationUtil")
    exposure = method(util, "computeExposure(")
    require("distSqr" in exposure and "Math.max:(DD)D" in exposure and "ddiv" in exposure,
            "Exposure is no longer magnitude / max(1, distSqr)")

    manager = javap("mekanism.common.lib.radiation.RadiationManager")
    dump = method(manager, "public boolean dumpRadiation(net.minecraft.world.level.Level, net.minecraft.core.BlockPos, mekanism.api.chemical.ChemicalStack);")
    require("isGlobalRadiationEnabled" in dump and "ChemicalStack.getRadioactivity" in dump and "radiate:(Lnet/minecraft/world/level/Level;" in dump,
            "Chemical dump no longer becomes a world radiation source")
    stack = javap("mekanism.api.chemical.ChemicalStack")
    activity = method(stack, "public double getRadioactivity();")
    require("Chemical.getRadioactivity" in activity and "getAmount" in activity and "dmul" in activity,
            "Source magnitude is no longer radioactivity * amount")
    tile = javap("mekanism.common.tile.base.TileEntityMekanism")
    removed = method(tile, "public void blockRemoved();")
    require("shouldDumpRadiation" in removed and "IRadiationManager.dumpRadiation" in removed,
            "Broken Mekanism blocks no longer dump radioactive contents")
    facts["world_source_paths"] = ["TileEntityMekanism.blockRemoved", "ChemicalNetwork.disperse",
                                   "PacketDropperUse.handleChemicalTank", "FormationProtocol.doUpdate"]
    with ZipFile(JAR) as jar:
        radio = json.loads(jar.read("data/mekanism/data_maps/mekanism/chemical/chemical_attribute_radioactivity.json"))
    require(radio == {"values": {"mekanism:nuclear_waste": {"radioactivity": 0.01}, "mekanism:plutonium": {"radioactivity": 0.02},
                                 "mekanism:polonium": {"radioactivity": 0.05}, "mekanism:spent_nuclear_waste": {"radioactivity": 0.01}}},
            "Native radioactivity data map changed")
    facts["radioactivity_per_mb"] = radio["values"]
    return facts


def main():
    raw = generate()
    facts = bytecode_check()
    plan_raw = (HERE / "proposed-plan.json").read_bytes()
    plan = json.loads(plan_raw)
    comp = plan["components"][KEY]
    entry = comp["overlays"][0]
    require(plan["parent"] == PARENT and set(plan["components"]) == {KEY} and len(comp["overlays"]) == 1
            and entry == {"source": SOURCE.relative_to(ROOT).as_posix(), "destination": DEST,
                          "sha256": digest(raw), "upstream_sha256": UPSTREAM_SHA}
            and comp["requires"] == {"mekanism": "10.7.19"} and "depends_on" not in comp, "Plan pins differ")
    files = list(overlay_files(entry))
    require(len(files) == 1, "overlay_files did not resolve exactly one file")

    for name in NEIGHBOURS:
        other = ROOT / "development/experiments" / name / "proposed-plan.json"
        if other.exists():
            for c in json.loads(other.read_bytes())["components"].values():
                require(all(o["destination"].casefold() != DEST.casefold() for o in c.get("overlays", [])),
                        f"Destination collides with {name}")

    report = {}
    for suffix, (receipt_sha, client_sha, server_sha, lock_sha) in PIN.items():
        name = PLAN_STEM + suffix
        receipt_raw = (ROOT / f"reference/audits/{name}.json").read_bytes()
        require(digest(receipt_raw) == receipt_sha, f"Receipt changed: {name}")
        receipt = json.loads(receipt_raw)
        folder = ROOT / receipt["archive_directory"]
        require(receipt["archive_sha256"] == {"ATM10-Expanded-Client.zip": client_sha, "ATM10-Expanded-Server.zip": server_sha}
                and receipt["shared_lock_sha256"] == lock_sha, f"Receipt hashes differ: {name}")
        for label, archive_name, pin in (("client", "ATM10-Expanded-Client.zip", client_sha), ("server", "ATM10-Expanded-Server.zip", server_sha)):
            require(digest((folder / archive_name).read_bytes()) == pin, f"{label} ZIP bytes differ: {name}")
        with ZipFile(folder / "ATM10-Expanded-Client.zip") as client, ZipFile(folder / "ATM10-Expanded-Server.zip") as server:
            lock_raw = server.read("release-lock.json")
            require(digest(lock_raw) == lock_sha, f"Lock differs: {name}")
            lock = json.loads(lock_raw)
            jar = [r for r in lock["baseline_server_jars"] if r["path"] == JAR_PATH]
            require(len(jar) == 1 and jar[0]["sha256"] == JAR_SHA, f"Mekanism not the pinned baseline JAR: {name}")
            require(DEST not in lock.get("upstream_config_replacements", {}) and DEST not in lock["overlay_sha256"]
                    and DEST not in lock.get("server_overlay_sha256", {}), f"Destination already owned by the lock: {name}")
            for label, archive, prefix in (("server", server, "overlay/"), ("client", client, "overrides/atm10-expanded/overlay/")):
                names = {n.casefold() for n in archive.namelist()}
                require(prefix.casefold() + DEST.casefold() not in names
                        and "overrides/" + DEST.casefold() not in names and DEST.casefold() not in names,
                        f"Destination present in {label} archive: {name}")
        candidate = load_plan(name)
        require(KEY not in candidate["components"], "Component already selected")
        for c in candidate["components"].values():
            require(all(o["destination"].casefold() != DEST.casefold() for o in c.get("overlays", [])),
                    f"Destination already an overlay in {name}")
        require_baseline(comp, locked_jars(lock))
        composed = False
        if suffix == "":
            candidate["components"].update(plan["components"])
            built_client, built_server, built_lock = compose(candidate, "0.1.0-dev.scratch-verify.radiation", sorted(candidate["components"]))
            require(built_client["overrides/atm10-expanded/overlay/" + DEST] == built_server["overlay/" + DEST] == raw
                    and built_lock["upstream_config_replacements"][DEST] == UPSTREAM_SHA
                    and locked_jars(built_lock) == locked_jars(lock), f"Composed overlay differs: {name}")
            composed = True
        report[name] = {"receipt_sha256": receipt_sha, "client_zip": client_sha, "server_zip": server_sha,
                        "lock_sha256": lock_sha, "destination_free": True, "composed_in_memory": composed}
        print("PASS", name, flush=True)
    result = {"status": "STATIC_VERIFICATION_PASSED", "runtime": "NOT RUN", "requirement": "MP-03",
              "component": KEY, "destination": DEST, "upstream_sha256": UPSTREAM_SHA, "overlay_sha256": digest(raw),
              "changed_key": "radiation.chunkCheckRadius: 5 -> 1 (source reach 80 -> 16 blocks)",
              "mekanism_sha256": JAR_SHA, "native_facts": facts,
              "proposal_sha256": digest(plan_raw), "variants": report}
    (OUT / "verification.json").write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(digest((OUT / "verification.json").read_bytes()), "verification.json")


if __name__ == "__main__":
    main()
