"""Verify a native chunk configuration successor against all four exact Integrated.208 packages."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from check_existing_world import ROOT, SETTINGS, effective_configs

HERE = Path(__file__).resolve().parent
OUT = ROOT / "testing/chunk-native-config-integrated208-build"
PRIOR = HERE.parent / "claude-wave-chunks/native-config-holds/build.py"
AUDITS = ROOT / "reference/audits"
BASE = "integrated-development-candidate-208"
sys.path[:0] = [str(ROOT / "development/tools"), str(HERE.parent / "provider-reference-remaining")]

from build_candidate import overlay_files, require_baseline, verify_candidate_overlays
from build_release import CLIENT, SERVER, encode_json, locked_jars, write_zip
from record_candidate import read_package

PROFILES = {
    BASE: "2349aedc8f10af79793b0a858ae892007d146e772f17f550279cfe10ab185902",
    BASE + "-mobility-1": "bc3a453610de505a2f5b82ef173f5e2c4bca35d60cce67715b8d9b9d1f20564d",
    BASE + "-skyfall-1": "fd59e9662a273ef711b028fd80a205f30f6470556cc23f58b74de94da0133c11",
    BASE + "-stellar-1": "a524bb69293c482a55dc135852d8e55c8d47aad15034a8cae6c9e11c0f3d4a28",
}
BASELINE = {
    "aeinfinitybooster": "2.1.2",
    "mahoutsukai": "1.21.1-v1.36.31",
    "naturesaura": "41.10",
    "neovitae": "1.1.53",
    "rftoolsbuilder": "1.21-7.0.8",
}
SERVER_ONLY = {"neovitae-server.toml", "rftoolsbuilder-server.toml"}
MAHOUTSUKAI = "mahoutsukai-server.toml"
MAHOUTSUKAI_ORIGINAL = "6346ffe84788a5d7f39f4684673752af3dec431e5bd47fb947850b7b26d615d0"
PREVIEW_PLAN = ROOT / "development/packaging/candidates/native-colony-and-workshop.json"

def digest(raw):
    return sha256(raw).hexdigest()


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def publish(path, raw):
    check(path.resolve() == path and path.is_relative_to(OUT), f"Unexpected output path {path}")
    if path.exists():
        check(path.read_bytes() == raw, f"Frozen output differs for {path.name}")
        return
    with path.open("xb") as stream:
        stream.write(raw)


def load_receipts():
    for name, pin in PROFILES.items():
        path = AUDITS / f"{name}.json"
        raw = path.read_bytes()
        check(digest(raw) == pin, f"Exact Integrated.208 candidate receipt changed for {name}")
        witness = json.loads(raw)
        pkg = read_package(ROOT / witness["archive_directory"])
        check(pkg.sums == witness["archive_sha256"] and digest(pkg.lock_bytes) == witness["shared_lock_sha256"]
              and pkg.lock["version"] == witness["version"], f"Package does not match the receipt for {name}")
        yield name, witness, pkg


def proposed_plan():
    entries = []
    for filename in SETTINGS:
        rel = f"config/{filename}"
        row = {"source": (HERE / rel).relative_to(ROOT).as_posix(), "destination": rel}
        if filename in SERVER_ONLY:
            row["side"] = "server"
        if filename == MAHOUTSUKAI:
            row["upstream_sha256"] = MAHOUTSUKAI_ORIGINAL
        entries.append(row)
    parent = json.loads(PREVIEW_PLAN.read_bytes())["parent"]
    return {
        "name": "ATM10 Expanded Native Chunk Configuration Holds",
        "parent": parent,
        "components": {"native-chunk-loader-config-holds": {"requires": BASELINE, "overlays": entries}},
    }


def verify_selected_destinations(pkg, component, selected_bytes):
    require_baseline(component, locked_jars(pkg.lock))
    candidate = deepcopy(pkg.lock)
    shared = candidate["overlay_sha256"]
    dedicated = candidate.setdefault("server_overlay_sha256", {})
    upstream = candidate.setdefault("upstream_config_replacements", {})
    seen = {key.casefold() for key in shared.keys() | dedicated.keys() | upstream.keys()}
    with ZipFile(pkg.directory / "ATM10-Expanded-Server.zip") as server, \
            ZipFile(pkg.directory / "ATM10-Expanded-Client.zip") as client:
        server_members = {key.casefold() for key in server.namelist()}
        client_members = {key.casefold() for key in client.namelist()}
    for row in component["overlays"]:
        (relative, raw), = overlay_files(row)
        path = relative.casefold()
        check(path not in seen and "overlay/" + path not in server_members
              and "overrides/atm10-expanded/overlay/" + path not in client_members,
              f"Config destination already owned: {relative}")
        seen.add(path)
        lock_side = dedicated if row.get("side") == "server" else shared
        lock_side[relative] = digest(raw)
        if "upstream_sha256" in row:
            upstream[relative] = row["upstream_sha256"]
        check(relative not in selected_bytes or selected_bytes[relative] == raw, f"Config changed during build: {relative}")
        selected_bytes[relative] = raw
    verify_candidate_overlays(candidate)


def verify_native_configs(pins, selected_bytes):
    check(digest(PRIOR.read_bytes()) == "f8fdde22a9cccd29da6441d431e6f0484cb613786697c3a7f9c57aa72a0c2851",
          "Previously reviewed native gate checker changed")
    verifier = runpy.run_path(str(PRIOR))
    holds = verifier["SPEC_HOLDS"]
    metadata = {}
    for hold in holds:
        rel = "config/" + Path(hold["overlay"]).name
        verifier["verify_spec_hold"](pins, hold, selected_bytes[rel].decode("utf-8"))
        if hold["mod_id"] == "rftoolsbuilder":
            jar = verifier["provider_jar"](pins, hold)
            method = verifier["method"](verifier["javap"](jar, hold["gate_class"]), hold["gate_method"])
            ticket_flags = re.findall(
                r"iconst_([01])[^\n]*\n *\d+: iconst_([01])[^\n]*\n *\d+: invoke[^\n]+TicketController\.forceChunk",
                method,
            )
            check(ticket_flags == [("0", "0"), ("0", "0")]
                  and method.index("LevelTools.isLoaded") < method.index("BuilderConfiguration.quarryChunkloads"),
                  "RFTools loaded-target branch or removal-only ticket calls changed")
        metadata[hold["mod_id"]] = {"jar": hold["jar"], "sha256": hold["pin"], "setting": hold["path"]}
    mah = verifier["MAHOUTSUKAI"]
    with ZipFile(SERVER) as server, ZipFile(CLIENT) as client:
        rel = f"config/{MAHOUTSUKAI}"
        raw = server.read(rel)
        check(digest(raw) == MAHOUTSUKAI_ORIGINAL and client.read("overrides/" + rel) == raw,
              "Mahoutsukai original client and server config bytes changed")
        check(verifier["verify_mahoutsukai"](pins, server, selected_bytes[rel]) == MAHOUTSUKAI_ORIGINAL,
              "Mahoutsukai does not change exactly its locked familiar key")
        jar = verifier["provider_jar"](pins, mah)
        holder = verifier["javap"](jar, "stepsword.mahoutsukai.MahouTsukaiMod")
        bake = verifier["method"](verifier["javap"](jar, "stepsword.mahoutsukai.config.MTConfig"),
                                  "public static void bakeConfigServer(")
        check(re.search(r"ModConfig\$Type\.SERVER:.*?MTConfig\.SERVER_SPEC:.*?ModContainer\.registerConfig:", holder, re.S)
              and "putstatic" in bake and "Field FAMILIAR_CHUNKLOADS:Z" in bake,
              "Mahoutsukai no longer reads the native SERVER setting")
    metadata["mahoutsukai"] = {"jar": mah["jar"], "sha256": mah["pin"], "setting": SETTINGS[MAHOUTSUKAI]}
    return metadata


def check_world_fixture(selected_bytes, fixture):
    config = fixture / "config"
    world = fixture / "world"
    overrides = world / "serverconfig"
    config.mkdir()
    overrides.mkdir(parents=True)
    for relative, raw in selected_bytes.items():
        (fixture / relative).write_bytes(raw)
    check(all(value is False for _, value in effective_configs(fixture, world).values()),
          "The existing-world guard should accept explicit false root values")
    neo = "neovitae-server.toml"
    common = "naturesaura-common.toml"
    (overrides / neo).write_text("[sanguine_crafter]\nchunk_loading = true\n", encoding="utf-8")
    (overrides / common).write_text("[features]\nchunkLoader = true\n", encoding="utf-8")
    current = effective_configs(fixture, world)
    check(current[neo] == (overrides / neo, True) and current[common] == (config / common, False),
          "The guard must respect a world SERVER override and ignore a COMMON override")
    (overrides / neo).write_text("[sanguine_crafter]\nother = false\n", encoding="utf-8")
    check(effective_configs(fixture, world)[neo] == (overrides / neo, None),
          "A world SERVER file with a missing key must not read the root key")


def main():
    proposal = proposed_plan()
    component = proposal["components"]["native-chunk-loader-config-holds"]
    selected_bytes, profile_evidence = {}, {}
    pins = None
    for name, receipt, package in load_receipts():
        verify_selected_destinations(package, component, selected_bytes)
        package_pins = locked_jars(package.lock)
        if pins is None:
            native = verify_native_configs(package_pins, selected_bytes)
        check(all(package_pins[info["jar"]] == info["sha256"] for info in native.values()),
              f"Native provider bytes changed in {name}")
        pins = package_pins
        profile_evidence[name] = {
            "archives": package.sums,
            "shared_lock_sha256": receipt["shared_lock_sha256"],
            "candidate_receipt_sha256": PROFILES[name],
        }
    check(OUT.resolve() == OUT, f"Unexpected build output directory {OUT}")
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT, prefix="verify-") as temporary:
        fixture = Path(temporary)
        check_world_fixture(selected_bytes, fixture)
        shared = {row["destination"]: selected_bytes[row["destination"]] for row in component["overlays"]
                  if row.get("side") != "server"}
        files = {}
        for side, overlays in (("shared", shared), ("server", selected_bytes)):
            name = f"{side}-overlay.zip"
            archive = fixture / name
            write_zip(archive, overlays)
            payload = archive.read_bytes()
            publish(OUT / name, payload)
            files[name] = digest(payload)
    plan_bytes = encode_json(proposal)
    publish(OUT / "proposed-plan.json", plan_bytes)
    result = {
        "status": "STATIC_VERIFICATION_PASSED",
        "requirements": ["CHUNK-01", "CHUNK-03", "CHUNK-05"],
        "selection": "UNSELECTED",
        "profiles": profile_evidence,
        "providers": native,
        "config_sha256": {name: digest(raw) for name, raw in selected_bytes.items()},
        "upstream_replaced_sha256": {f"config/{MAHOUTSUKAI}": MAHOUTSUKAI_ORIGINAL},
        "overlay_sha256": files,
        "proposed_plan_sha256": digest(plan_bytes),
        "existing_world_guard": "PASS root, world SERVER override, COMMON precedence and missing-key fixture",
        "rftools_flag_trace": "Both TicketController calls use add=false,ticking=false; naturally loaded target returns first",
        "runtime_status": "NOT RUN",
        "source_sha256": {name: digest((HERE / name).read_bytes()) for name in (
            "README.md", "build.py", "check_existing_world.py")},
    }
    publish(OUT / "verification.json", encode_json(result))
    print(f"PASS five config files and native gates across {len(profile_evidence)} exact packages")
    print(f"{digest(plan_bytes)}  proposed-plan.json")
    print(f"{digest(encode_json(result))}  verification.json")


if __name__ == "__main__":
    main()
