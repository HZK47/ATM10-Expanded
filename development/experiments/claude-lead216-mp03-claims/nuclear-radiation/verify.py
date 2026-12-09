"""Generate and statically verify the Nuclear Radiation reach hold against Integrated.215 (all four variants).

Run from the workspace root:
  py -3.13 -B development/experiments/claude-lead216-mp03-claims/nuclear-radiation/verify.py
Writes only testing/claude-lead216-mp03-claims/nuclear-radiation/. No Minecraft launch.

Nuclear Radiation 1.0.24 is not part of ATM10 8.6; NeoForge writes config/nuclear_radiation-radiation.toml on first
start, so there is no upstream file to replace and no upstream_sha256. The overlay is a new, pinned COMMON file that
sets four keys; NeoForge fills every other key with the publisher default (the precedent of nuclear-irradiation-hold).
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_candidate import compose, load_plan, overlay_files  # noqa: E402

KEY = "nuclear-radiation-reach-hold"
OUT = ROOT / "testing/claude-lead216-mp03-claims/nuclear-radiation"
DEST = "config/nuclear_radiation-radiation.toml"
SOURCE = OUT / DEST
JAR = ROOT / "downloads/candidates/NuclearRadiation-1.21.1-1.0.24.jar"
JAR_SHA = "0781dc701236d1db4a3e49ba6138703791840d9b38b6e8bb631fb3df7e9b2400"
JAVAP = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/javap.exe")
SERVER_FILES = ROOT / "downloads/ServerFiles-8.6.zip"
CLIENT_PACK = ROOT / "downloads/All-the-Mods-10-8.6.zip"
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
PLAN_STEM = "integrated-development-candidate-215"
# variant suffix -> receipt sha, client zip, server zip, shared lock
PIN = {
    "": ("7f963c745d626f8c8f242926577563369a332ac089b09fc2538403218fdad00e", "a62504cb0ca37b52b94c83ac48688f9ef9700001d9831ff4a0772f2db621a750", "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6", "138e9129f8ac9d5671a79ff5a30d3662cef75d23fdd1c95f14ff648a0753b90b"),
    "-stellar-1": ("02f264a2c29fdeb4d7180a6a8a5ab47be40a7661a6777f593a168e3d9d3cd250", "189734a6f50ef71577c65dcd2296981057e30127bc9a7af91fb30377a5a8d94f", "28422626d75715f5cfbf6ea1168cb1622053438435dc75c379a04e66dbf7ef8f", "73b1b0cc6818dd85939e6a2ef105f3ea8598a82226709021093e7211fad99731"),
    "-mobility-1": ("e3d4d835095b66836da3ef45256f2f3c2acb3283df3f0ddce9ccc516c643b389", "4632884a4a06848617a2575df08a3f69e5e1aab8b5741c6f0f5850169792efd8", "3ffbb3141e683381266838d7e6ec80b402e6659253f42f584c6689e9a2347e35", "06a6a805680b218ef87fbd9a26db9c62d5d4dcc52e0db808c2d35206dee6b532"),
    "-skyfall-1": ("1964a6ec9dbfcdab3bd25e09ac8d347f32a1e91ae6da9f253492563d0dd4e78f", "b318f6670a880ab0b2b26af220cbea21e632efa886e23febb2f73c7e9e26f561", "02524ef6c7be3fe79a0bcf6247955541636909936dfbbe226e1707061f23a3a7", "6636df1eaeba59e3efb3d429bcaeb3443ba074d956aa107cb6dd275fc39372a6"),
}
TEXT = """# ATM10 Expanded MP-03 and MP-02 (component nuclear-radiation-reach-hold). Nuclear Radiation 1.0.24 world
# sources reach other teams' claims: dropped radioactive item entities act as sources and can be thrown or
# carried by water into a claim, chunk contamination spreads into nearby chunks, the source cutoff is 64 m,
# and block irradiation rewrites grass and leaves across claim borders. Inventory, container, block and fluid
# sources and entity dose stay on; their reach is cut to one chunk. NeoForge fills every other key of this
# COMMON file with the publisher defaults.
[features]
\titementity_radiation = false
\tchunk_contamination = false

[radiation]
\tmax_source_radius_m = 16

[block_irradiation]
\tenabled = false
"""
EXPECTED = {"features": {"itementity_radiation": False, "chunk_contamination": False},
            "radiation": {"max_source_radius_m": 16}, "block_irradiation": {"enabled": False}}
# key -> (section, default, consumer classes that read it)
NATIVE = {
    "itementity_radiation": ("features", "iconst_1", ["RadSourceEvents"]),
    "chunk_contamination": ("features", "iconst_1", ["RadSourceEvents", "EntityDoseProcessor"]),
    "max_source_radius_m": ("radiation", "bipush        64", ["RadiationSimulator", "EntityDoseProcessor"]),
    "enabled": ("block_irradiation", "iconst_1", ["BlockIrradiationSimulator"]),
}


def digest(raw):
    return sha256(raw).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def generate():
    raw = TEXT.encode("utf-8")
    require(tomllib.loads(TEXT) == EXPECTED, "Overlay TOML differs from the intended four keys")
    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    if SOURCE.exists():
        require(SOURCE.read_bytes() == raw, "Frozen generated overlay differs")
    else:
        SOURCE.write_bytes(raw)
    return raw


def bytecode_check():
    require(digest(JAR.read_bytes()) == JAR_SHA, "Nuclear Radiation JAR differs")

    def javap(cls):
        return subprocess.run([str(JAVAP), "-p", "-c", "-constants", "-classpath", str(JAR), cls],
                              capture_output=True, text=True, check=True).stdout

    main = javap("igentuman.nr.NuclearRadiation")
    require(re.search(r"ModConfig\$Type\.COMMON.*\n.*RadiationConfig\.SPEC.*\n.*String nuclear_radiation-radiation\.toml", main),
            "RadiationConfig is no longer the COMMON file nuclear_radiation-radiation.toml")
    clinit = javap("igentuman.nr.config.RadiationConfig")
    clinit = clinit[clinit.index("static {};"):].splitlines()
    sections, stack, last, found = [], [], None, {}
    for index, line in enumerate(clinit):
        string = re.search(r"// String (.*)$", line)
        if string:
            last = string.group(1)
        if "Builder.push:" in line:
            stack.append(last)
            sections.append(".".join(stack))
        elif "Builder.pop:" in line:
            stack.pop()
        elif "Builder.define" in line and stack:
            window = clinit[max(0, index - 6):index]
            keys = [re.search(r"// String (\S+)$", x).group(1) for x in window if re.search(r"// String (\S+)$", x)]
            if keys:
                found[(".".join(stack), keys[-1])] = "\n".join(window)
    for key, (section, default, _) in NATIVE.items():
        window = found.get((section, key))
        require(window is not None, f"[{section}] {key} not defined")
        after = window[window.index(f"String {key}"):]
        require(default in after.splitlines()[1], f"[{section}] {key} default changed")
    radius = found[("radiation", "max_source_radius_m")]
    require(re.search(r"bipush\s+64\s*\n.*iconst_1\s*\n.*sipush\s+1024", radius[radius.index("String max_source_radius_m"):]),
            "max_source_radius_m range is no longer 1..1024")
    require({"features", "radiation", "block_irradiation"} <= set(sections) and all("." not in s for s in sections),
            "Config sections are no longer top-level")
    with ZipFile(JAR) as jar:
        names = {Path(n).stem: n for n in jar.namelist() if n.endswith(".class")}
        for key, (_, _, consumers) in NATIVE.items():
            field = {"itementity_radiation": b"itemEntityRadiationEnabled", "chunk_contamination": b"chunkContaminationEnabled",
                     "max_source_radius_m": b"MAX_SOURCE_RADIUS_M", "enabled": b"BLOCK_IRRADIATION_ENABLED"}[key]
            for consumer in consumers:
                require(field in jar.read(names[consumer]), f"{consumer} no longer reads {key}")
    return {"sections": sorted(sections), "keys": {f"{s}.{k}": d for k, (s, d, _) in NATIVE.items()}}


def main():
    raw = generate()
    facts = bytecode_check()
    plan_raw = (HERE / "proposed-plan.json").read_bytes()
    plan = json.loads(plan_raw)
    comp = plan["components"][KEY]
    entry = comp["overlays"][0]
    require(plan["parent"] == PARENT and set(plan["components"]) == {KEY} and len(comp["overlays"]) == 1
            and entry == {"source": SOURCE.relative_to(ROOT).as_posix(), "destination": DEST, "sha256": digest(raw)}
            and comp["depends_on"] == ["native-fusion"] and "requires" not in comp, "Plan pins differ")
    require(list(overlay_files(entry)) == [(DEST, raw)], "overlay_files did not resolve the pinned file")
    with ZipFile(SERVER_FILES) as server, ZipFile(CLIENT_PACK) as client:
        require(DEST not in server.namelist() and "overrides/" + DEST not in client.namelist(),
                "Upstream now ships the file; switch to a full-file replacement with upstream_sha256")
    for other in sorted((ROOT / "development/experiments").rglob("proposed-plan*.json")):
        if HERE in other.parents:
            continue
        for c in json.loads(other.read_bytes()).get("components", {}).values():
            require(all(o["destination"].casefold() != DEST.casefold() for o in c.get("overlays", [])),
                    f"Destination also proposed by {other.relative_to(ROOT)}")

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
            rows = [r for r in lock["additions"] if r["mod_id"] == "nuclear_radiation"]
            require(len(rows) == 1 and rows[0]["sha256"] == JAR_SHA and rows[0]["release_version"] == "1.0.24"
                    and rows[0]["client"] and rows[0]["server"], f"Nuclear Radiation not the pinned addition: {name}")
            require(DEST not in lock.get("upstream_config_replacements", {}) and DEST not in lock["overlay_sha256"]
                    and DEST not in lock.get("server_overlay_sha256", {}), f"Destination already owned by the lock: {name}")
            for label, archive in (("server", server), ("client", client)):
                require(not any(n.casefold().endswith(DEST.casefold()) for n in archive.namelist()),
                        f"Destination present in {label} archive: {name}")
        candidate = load_plan(name)
        require(KEY not in candidate["components"] and "native-fusion" in candidate["components"], f"Plan selection differs: {name}")
        for cname, c in candidate["components"].items():
            for o in c.get("overlays", []):
                require(o["destination"].casefold() != DEST.casefold(), f"Destination already an overlay of {cname}")
                if o["destination"].rstrip("/") == "config":
                    require(not any(True for d, _ in overlay_files(o) if d.casefold() == DEST.casefold()),
                            f"{cname} ships the destination through a config directory")
        composed = False
        if suffix == "":
            candidate["components"].update(plan["components"])
            built_client, built_server, built_lock = compose(candidate, "0.1.0-dev.scratch-verify.nr-reach", sorted(candidate["components"]))
            require(built_client["overrides/atm10-expanded/overlay/" + DEST] == built_server["overlay/" + DEST] == raw
                    and DEST not in built_lock.get("upstream_config_replacements", {}), f"Composed overlay differs: {name}")
            composed = True
        report[name] = {"receipt_sha256": receipt_sha, "client_zip": client_sha, "server_zip": server_sha,
                        "lock_sha256": lock_sha, "destination_free": True, "composed_in_memory": composed}
        print("PASS", name, flush=True)
    result = {"status": "STATIC_VERIFICATION_PASSED", "runtime": "NOT RUN", "requirement": ["MP-03", "MP-02"],
              "component": KEY, "destination": DEST, "upstream_file": "NONE (mod not in ATM10 8.6; NeoForge generates it)",
              "overlay_sha256": digest(raw), "keys": EXPECTED, "nuclear_radiation_sha256": JAR_SHA,
              "native_facts": facts, "proposal_sha256": digest(plan_raw), "variants": report}
    (OUT / "verification.json").write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(digest((OUT / "verification.json").read_bytes()), "verification.json")


if __name__ == "__main__":
    main()
