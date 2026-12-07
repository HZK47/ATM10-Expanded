"""Build two reproducible, license-conservative ATM10 Expanded installer packages."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from navigation_groups import GROUPS, GROUPS_HELPER
from preserve_hnn_mimic import BASELINE_SHA256
from render_hnn_quest_tutorial import CHAPTER, LANG, RENDERER, TUTORIAL_ASSET, render_tutorial
from stage_quest_navigation import CONTENT as NAVIGATION_CONTENT, render_navigation, source_index
import render_router_xp_tutorial as router_tutorial

ROOT = Path(__file__).resolve().parents[2]
PACKAGING = ROOT / "development" / "packaging"
TUTORIAL = ROOT / "development/content/quests" / TUTORIAL_ASSET
OVERLAY = ROOT / "development" / "server-overlay"
BASELINE = ROOT / "reference" / "manifests" / "mods.lock.json"
CLIENT = ROOT / "downloads" / "All-the-Mods-10-8.6.zip"
SERVER = ROOT / "downloads" / "ServerFiles-8.6.zip"
EXPECTED_CLIENT = "752d966cbf3b0f73e76bff21eb79723a7fca71671ceca308f537d6dc41501c1d"
EXPECTED_SERVER = "394e4b385e9e255eb031b2b9777235fea712360f8fe20965f1a85c754963c894"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def encode_json(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()


def write_zip(path, files):
    with ZipFile(path, "x") as archive:
        for key, data in sorted(files.items()):
            item = ZipInfo(key)
            item.compress_type = ZIP_DEFLATED
            archive.writestr(item, data)
    with ZipFile(path) as archive:
        if archive.testzip() is not None or set(archive.namelist()) != files.keys():
            raise ValueError(f"Package integrity check failed: {path}")


def checked_overlay(experiment, evidence_file):
    source_dir = (ROOT / "development" / "experiments" / experiment).resolve()
    audit = json.loads((ROOT / "reference" / "audits" / evidence_file).read_text(encoding="utf-8"))
    if audit["status"] != "PASSED" or not audit["overlay_sha256"]:
        raise ValueError(f"Passing runtime evidence is required for {experiment}")
    overlay = {}
    for relative, expected in audit["overlay_sha256"].items():
        source = (source_dir / relative).resolve(strict=True)
        if (
            not source.is_relative_to(source_dir) or source.relative_to(source_dir).as_posix() != relative
            or sha256(source) != expected
        ):
            raise ValueError(f"Overlay differs from the tested file: {relative}")
        overlay[relative] = source
    return overlay


def publisher_addition(mod_id):
    reference = ROOT / "reference" / "mods" / f"{mod_id}.json"
    addition = json.loads(reference.read_text(encoding="utf-8"))
    artifact = ROOT / addition["path"]
    if sha256(artifact) != addition["sha256"]:
        raise ValueError(f"Local artifact differs from its locked publisher download: {mod_id}")
    return {
        **{key: addition[key] for key in ("mod_id", "source", "sha256", "project_id", "release_id",
                                          "release_version", "license")},
        "filename": artifact.name, "client": True, "server": True,
    }


def expected_client_files(lock):
    files = list(lock["baseline_client_files"])
    for row in lock.get("replacements", []):
        old = row["client_original"]
        updated = row["client_replacement"]
        if (files.count(old) != 1 or old["projectID"] != updated["projectID"]
            or old == updated or updated != {**old, "fileID": updated["fileID"]}):
            raise ValueError("Invalid publisher replacement in the CurseForge manifest")
        files[files.index(old)] = updated
    return files


def locked_jars(lock):
    jars = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
    for row in lock.get("replacements", []):
        name = row["baseline_filename"]
        if jars.pop(name, None) != row["baseline_sha256"]:
            raise ValueError(f"Unknown baseline replacement JAR: {name}")
    for row in (*lock["additions"], *lock.get("replacements", [])):
        if row["server"]:
            name = row["filename"]
            if not re.fullmatch(r"[A-Za-z0-9_.+\-]+\.jar", name) or name in jars:
                raise ValueError(f"Invalid or duplicate locked JAR: {name}")
            jars[name] = row["sha256"]
    return jars


def pinned_hnn_replacement():
    review = json.loads((ROOT / "reference/audits/hnn-6.6.0-upgrade.json").read_text(encoding="utf-8"))
    evidence = json.loads((ROOT / review["full_pack_witness"]).read_text(encoding="utf-8"))
    cf = review["curseforge"]
    artifact = (ROOT / review["path"]).resolve(strict=True)
    if (
        review["exact_preview_replacement"] != "PASSED" or evidence["status"] != "PASSED"
        or evidence["complete_jar_count"] != 472 or not cf["cdn_etag_matches_local_md5"]
        or artifact.parent != ROOT / "downloads/candidates" or sha256(artifact) != evidence["replacement_sha256"]
        or sha256(artifact) != review["sha256"]
    ):
        raise ValueError("The candidate differs from the verified full pack and publisher reference")
    return {
        **{key: review[key] for key in ("mod_id", "source", "sha256", "project_id", "release_id",
                                        "release_version", "license")},
        "filename": artifact.name, "client": True, "server": True,
        "baseline_filename": "HostileNeuralNetworks-1.21.1-6.5.1.jar", "baseline_sha256": BASELINE_SHA256,
        "client_original": cf["baseline_manifest_entry"],
        "client_replacement": {**cf["baseline_manifest_entry"], "fileID": cf["file_id"]},
        "preservation_overlay_sha256": evidence["preservation_overlay_sha256"],
    }


def quest_tutorial():
    witness = ROOT / "benchmarks/expanded-quest-tutorial-runtime-1/results.json"
    tested = json.loads(witness.read_text(encoding="utf-8"))
    source = TUTORIAL.read_bytes()
    renderer = Path(__file__).with_name(RENDERER).read_bytes()
    with ZipFile(SERVER) as server, ZipFile(CLIENT) as client:
        original, chapter = server.read(LANG), server.read(CHAPTER)
        if client.read("overrides/" + LANG) != original or client.read("overrides/" + CHAPTER) != chapter:
            raise ValueError("The original HNN client and server quests differ")
    installed = render_tutorial(original, chapter, source)
    installed_sha256 = hashlib.sha256(installed).hexdigest()
    if (
        tested["status"] != "PASSED"
        or tested["fixtures_sha256"]["tutorial"] != hashlib.sha256(source).hexdigest()
        or tested["fixtures_sha256"]["original_chapter"] != hashlib.sha256(chapter).hexdigest()
        or tested["merged_sha256"] != installed_sha256
    ):
        raise ValueError("The tutorial does not match its quest runtime evidence")
    return {
        "package_sha256": {RENDERER: hashlib.sha256(renderer).hexdigest(),
                           TUTORIAL_ASSET: hashlib.sha256(source).hexdigest()},
        "source_sha256": hashlib.sha256(original).hexdigest(),
        "installed_sha256": {LANG: installed_sha256},
    }, {RENDERER: renderer, TUTORIAL_ASSET: source}


def checked_router_tutorial():
    review = json.loads((ROOT / "reference/audits/router-xp-tutorial.json").read_text(encoding="utf-8"))
    tested = json.loads((ROOT / review["runtime_witness"]).read_text(encoding="utf-8"))
    source = (ROOT / "development/content/quests" / router_tutorial.ASSET).read_bytes()
    renderer = Path(__file__).with_name(router_tutorial.RENDERER).read_bytes()
    with ZipFile(SERVER) as server, ZipFile(CLIENT) as client:
        original, chapter = server.read(router_tutorial.LANG), server.read(router_tutorial.CHAPTER)
        if client.read("overrides/" + router_tutorial.LANG) != original or client.read("overrides/" + router_tutorial.CHAPTER) != chapter:
            raise ValueError("The original client and server Modular Routers quests differ")
    rendered = router_tutorial.render_tutorial(original, chapter, source)
    checksum = hashlib.sha256(rendered).hexdigest()
    if (
        review["status"] != "PASSED" or tested["status"] != "PASSED"
        or tested["fixtures_sha256"]["tutorial"] != hashlib.sha256(source).hexdigest()
        or tested["fixtures_sha256"]["translation"] != checksum or review["rendered_sha256"] != checksum
        or any(row["quest"]["id"] != review["quest_id"] for row in tested["runs"].values())
    ):
        raise ValueError("The XP Vacuum tutorial differs from the native two-boot evidence")
    files = {router_tutorial.RENDERER: renderer, router_tutorial.ASSET: source}
    return {
        "package_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
        "source_sha256": router_tutorial.LANG_SHA256,
        "installed_sha256": {router_tutorial.LANG: checksum},
        "quest_id": review["quest_id"],
    }, files


def checked_navigation(records):
    witness = ROOT / "benchmarks/expanded-quest-navigation-3/results.json"
    tested = json.loads(witness.read_text(encoding="utf-8"))
    original_ids, targets = source_index(records.read_text(encoding="utf-8"))
    with ZipFile(SERVER) as server, ZipFile(CLIENT) as client:
        groups = server.read(GROUPS)
        if client.read("overrides/" + GROUPS) != groups:
            raise ValueError("The original client and server quest group lists differ")
    generated, expected = render_navigation(groups, original_ids, targets)
    if (
        tested["status"] != "PASSED" or tested["content_sha256"] != sha256(NAVIGATION_CONTENT)
        or tested["installed_sha256"] != {name: hashlib.sha256(data).hexdigest() for name, data in generated.items()}
    ):
        raise ValueError("The authored navigation differs from the native two-boot evidence")
    updated_groups = generated.pop(GROUPS)
    helper = Path(__file__).with_name(GROUPS_HELPER).read_bytes()
    lock = {
        "group": expected["group"],
        "expected_chapters": expected["chapters"],
        "group_title": json.loads(NAVIGATION_CONTENT.read_bytes())["group"],
        "original_groups_sha256": hashlib.sha256(groups).hexdigest(),
        "installed_groups_sha256": hashlib.sha256(updated_groups).hexdigest(),
        "package_sha256": {GROUPS_HELPER: hashlib.sha256(helper).hexdigest()},
    }
    return lock, {GROUPS_HELPER: helper, **{f"overlay/{name}": data for name, data in generated.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    parser.add_argument("--currency", action="store_true")
    parser.add_argument("--ctov-wares-filter", action="store_true", help="Exclude the verified inactive Wares tables")
    parser.add_argument("--hnn-fish", action="store_true", help="Include the verified ordinary fish models")
    parser.add_argument("--xp-fluid-interop", action="store_true", help="Include the verified XP compatibility datapack")
    parser.add_argument("--spears", action="store_true", help="Include the verified pinned spear integration")
    parser.add_argument("--progressive-anvils", action="store_true", help="Include the verified project-owned anvil module and discovery guards")
    parser.add_argument("--xp-conservation", action="store_true", help="Include the verified XP Obelisk conservation fix")
    parser.add_argument("--xp-router-ratios", action="store_true", help="Include the verified router XP correction with the Obelisk fix")
    parser.add_argument("--xp-hopper-transfer", action="store_true", help="Include the verified hopper repair with the Router and Obelisk fixes")
    parser.add_argument("--dungeons-advancements", action="store_true", help="Include the restored Dungeons Arise discoveries")
    parser.add_argument("--hnn-upgrade", action="store_true", help="Use the verified publisher Data Center fix")
    parser.add_argument("--hnn-quest-tutorial", action="store_true", help="Include the verified Data Center quest tutorial")
    parser.add_argument("--xp-quest-tutorial", action="store_true", help="Include the verified XP Vacuum quest tutorial")
    parser.add_argument("--quest-navigation", type=Path, metavar="ORIGINAL_AUDIT_RECORDS",
                        help="Include verified chapter links using the local original quest audit")
    args = parser.parse_args()
    if args.quest_navigation and (not args.hnn_quest_tutorial or not args.quest_navigation.resolve().is_relative_to(ROOT / "testing")):
        parser.error("Navigation requires the Data Center tutorial and a local original archive audit")
    if args.xp_quest_tutorial and not (args.xp_router_ratios and args.hnn_quest_tutorial):
        parser.error("The XP Vacuum tutorial requires the corrected router conversion and the shared quest renderer")
    if args.xp_hopper_transfer and not args.xp_router_ratios:
        parser.error("The hopper repair builds on the existing Router and Obelisk corrections")
    if args.xp_router_ratios and not args.xp_conservation:
        parser.error("The router correction builds on the XP conservation module")
    if args.hnn_quest_tutorial and not args.hnn_upgrade:
        parser.error("The Data Center tutorial requires the verified HNN upgrade")
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[a-z0-9.-]+)?", args.version):
        parser.error("Use a semantic version for the staging directory")
    if sha256(CLIENT) != EXPECTED_CLIENT or sha256(SERVER) != EXPECTED_SERVER:
        raise ValueError("Original pack archive differs from the locked ATM10 8.6 input")
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    with ZipFile(CLIENT) as archive:
        manifest = json.loads(archive.read("manifest.json"))
    if manifest["files"] != baseline["client_curseforge_references"]:
        raise ValueError("Client package references do not match the baseline lock")
    manifest.update(name="ATM10 Expanded", version=args.version, author="ATM10 Expanded",
                    overrides="overrides")
    with ZipFile(SERVER) as archive:
        installer = archive.read("neoforge-21.1.266-installer.jar")
    additions = []
    overlay = {"config/ftbchunks-world.snbt": OVERLAY / "config/ftbchunks-world.snbt"}
    if args.currency:
        additions.append(publisher_addition("lightmanscurrency"))
        overlay["config/lightmanscurrency-common.txt"] = OVERLAY / "config/lightmanscurrency-common.txt"

    if args.hnn_fish:
        overlay.update(checked_overlay("hnn-fish", "hnn-fish-6.5.1.json"))
    if args.xp_fluid_interop:
        overlay.update(checked_overlay("xp-fluid-interop", "xp-fluid-interop.json"))
    if args.spears:
        pinned = publisher_addition("spears")
        spear_audit = json.loads((ROOT / "reference" / "audits" / "expanded-library-spears.json").read_text(encoding="utf-8"))
        if spear_audit["artifact_sha256"] != pinned["sha256"]:
            raise ValueError("The spear release differs from the successful fixture")
        additions.append(pinned)
        overlay.update(checked_overlay("spear-compat", "expanded-library-spears.json"))

    if args.progressive_anvils:
        verified = json.loads((ROOT / "reference" / "audits" / "progressive-anvils.json").read_text(encoding="utf-8"))
        build = (ROOT / verified["current_jar"]).resolve(strict=True)
        if not build.is_relative_to(ROOT / "testing" / "mod-builds" / "progressive-anvils"):
            raise ValueError("The progressive anvil module must be a project-owned build")
        if sha256(build) != verified["current_jar_sha256"]:
            raise ValueError("The progressive anvil JAR differs from the successful fixture")
        additions.append({
            "mod_id": "atm10anvils", "source": "project-owned", "release_version": "0.1.0",
            "filename": build.name, "sha256": verified["current_jar_sha256"],
            "bundled": True, "client": True, "server": True,
        })
        overlay[f"mods/{build.name}"] = build
        overlay.update(checked_overlay("enchantment-discovery", "progressive-anvils.json"))

    if args.xp_conservation:
        reference = "router-xp-conservation.json" if args.xp_router_ratios else "xp-obelisk-conservation.json"
        if args.xp_hopper_transfer:
            reference = "xp-hopper-clumps.json"
        verified = json.loads((ROOT / "reference/audits" / reference).read_text(encoding="utf-8"))
        if args.xp_hopper_transfer:
            hopper = json.loads((ROOT / verified["corrected_witness"]).read_text(encoding="utf-8"))
            if hopper["status"] != "PASSED" or hopper["correction_sha256"] != verified["artifact_sha256"]:
                raise ValueError("The hopper candidate did not pass the isolated native lifecycle")
        if args.xp_router_ratios:
            router_witness = verified["router_regression"] if args.xp_hopper_transfer else verified["corrected_witness"]
            router = json.loads((ROOT / router_witness).read_text(encoding="utf-8"))
            obelisk = json.loads((ROOT / verified["obelisk_regression"]).read_text(encoding="utf-8"))
            if router["status"] != "PASSED" or obelisk["status"] != "PASSED" or (
                router["correction_sha256"] != verified["artifact_sha256"]
                or obelisk["mods"].get(Path(verified["artifact"]).name) != verified["artifact_sha256"]
            ):
                raise ValueError("The router candidate and prior XP behavior were not jointly verified")
        build = (ROOT / verified["artifact"]).resolve(strict=True)
        if not build.is_relative_to(ROOT / "testing/xp-conservation"):
            raise ValueError("The XP conservation module must be a project-owned build")
        if verified["status"] != "PASSED" or sha256(build) != verified["artifact_sha256"]:
            raise ValueError("The XP conservation JAR differs from the successful fixture")
        additions.append({
            "mod_id": "atmxpconservation", "source": "project-owned", "release_version": verified["artifact_version"],
            "filename": build.name, "sha256": verified["artifact_sha256"],
            "bundled": True, "client": True, "server": True,
        })
        overlay[f"mods/{build.name}"] = build

    if args.dungeons_advancements:
        overlay.update(checked_overlay("dungeons-advancements", "dungeons-advancements.json"))

    if args.ctov_wares_filter:
        if any("wares" in row["path"].casefold() for row in baseline["server_mods"]):
            raise ValueError("The inactive Wares filter requires a pack without Wares")
        overlay.update(checked_overlay("ctov-wares-filter", "ctov-wares-filter.json"))

    lock = {
        "version": args.version,
        "minecraft": baseline["minecraft"], "neoforge": baseline["neoforge"],
        "upstream": {"client_sha256": EXPECTED_CLIENT, "server_sha256": EXPECTED_SERVER,
                     "neo_installer_sha256": hashlib.sha256(installer).hexdigest(),
                     "client_curseforge_file": 9620701, "server_curseforge_file": 9620727},
        "baseline_client_files": baseline["client_curseforge_references"],
        "baseline_server_jars": baseline["server_mods"], "additions": additions,
        "overlay_sha256": {relative: sha256(source) for relative, source in overlay.items()},
    }
    if args.hnn_upgrade:
        lock["replacements"] = [pinned_hnn_replacement()]
        manifest["files"] = expected_client_files(lock)
        locked_jars(lock)
    tutorial_files = {}
    if args.hnn_quest_tutorial:
        lock["quest_tutorial"], tutorial_files = quest_tutorial()
    if args.xp_quest_tutorial:
        lock["xp_quest_tutorial"], router_files = checked_router_tutorial()
        tutorial_files.update(router_files)
    navigation_files = {}
    if args.quest_navigation:
        lock["quest_navigation"], navigation_files = checked_navigation(args.quest_navigation)
        lock["overlay_sha256"].update({name.removeprefix("overlay/"): hashlib.sha256(data).hexdigest()
                                     for name, data in navigation_files.items() if name.startswith("overlay/")})
    common = {
        **tutorial_files, **navigation_files,
        "pack_runtime.py": (PACKAGING / "pack_runtime.py").read_bytes(),
        "release-lock.json": encode_json(lock),
        **{f"overlay/{relative}": source.read_bytes() for relative, source in overlay.items()},
    }
    if args.hnn_upgrade:
        common["preserve_hnn_mimic.py"] = Path(__file__).with_name("preserve_hnn_mimic.py").read_bytes()
    client = {**common, "README.md": (PACKAGING / "client/README.md").read_bytes()}
    if args.hnn_upgrade:
        client["README.md"] += (
            b"\nThe HNN compatibility step uses the original ServerFiles-8.6.zip in the workspace downloads directory. "
            b"It reads the verified original mimic model from that archive.\n"
        )
    server = {**common, **{name: (PACKAGING / "server" / name).read_bytes()
                           for name in ("README.md",)}}
    stage = ROOT / "releases" / "staging" / args.version
    stage.mkdir(parents=True)
    client_path = stage / "ATM10-Expanded-Client.zip"
    server_path = stage / "ATM10-Expanded-Server.zip"
    write_zip(client_path, {
        "manifest.json": encode_json(manifest),
        **{f"overrides/atm10-expanded/{name}": data for name, data in client.items()},
    })
    write_zip(server_path, server)
    with ZipFile(client_path) as client_zip, ZipFile(server_path) as server_zip:
        if client_zip.read("overrides/atm10-expanded/release-lock.json") != server_zip.read("release-lock.json"):
            raise ValueError("Client and server dependency locks differ")
    sums = "".join(f"{sha256(path)}  {path.name}\n" for path in (client_path, server_path))
    (stage / "SHA256SUMS.txt").write_text(sums, encoding="ascii", newline="\n")
    print(stage)
    print(sums, end="")


if __name__ == "__main__":
    main()
