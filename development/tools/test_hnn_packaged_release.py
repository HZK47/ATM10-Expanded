"""Verify the installed release through two native Windows server boots."""
import argparse
import json
import re
from pathlib import Path

from build_release import locked_jars
from build_xp_conservation import HOPPER_ARTIFACT, ROUTER_ARTIFACT
from check_staged_release import verify_overlay
from migrate_hnn_quest_tutorial import COMBINED_LANG
from smoke_server import ROOT, settings
from stage_server import sha256
from test_ctov_wares_filter import ERROR as WAREHOUSE_ERRORS
from test_hnn_data_center import resume_saved_center, run
from test_hnn_full_pack_upgrade import FIXTURES, active_settings, inventory, read, verify_runtime, write
from test_hnn_quest_tutorial import FIXTURE as QUEST_FIXTURE, expected_quest, verify_witness
from render_hnn_quest_tutorial import LANG, MERGED_LANG
import render_router_xp_tutorial as router_tutorial
from test_quest_navigation import FIXTURE as NAVIGATION_FIXTURE, verify_navigation
from test_router_xp_ratios import FIXTURE as ROUTER_FIXTURE, observe_router
from test_xp_hopper_transfer import check as verify_hopper, fixture_source as hopper_fixture, observe as observe_hopper

PORT = 25592
HOPPER_Z = 34
XP_TUTORIAL_MARKER = "ATMX_XP_QUEST "


def router_fixture(instance, lock):
    source = ROOT / "development/content/quests" / router_tutorial.ASSET
    data = source.read_bytes()
    if sha256(source) != lock["package_sha256"][router_tutorial.ASSET]:
        raise ValueError("The test source differs from the packaged XP Vacuum guide")
    tutorial = json.loads(data)
    script = QUEST_FIXTURE.read_text(encoding="utf-8")
    script = (script.replace("3F3F3174BD9D03BD", tutorial["quest_id"])
              .replace("ATMX_HNN_QUEST", XP_TUTORIAL_MARKER.rstrip())
              .replace("Tutorial", "RouterTutorial").replace("tutorialMeasured", "routerTutorialMeasured")
              .replace("Data Center quest", "XP Vacuum quest")
              .replace("title: title,", "title: title, subtitle: String(translations.getStringTranslation("
                       "quest, 'en_us', RouterTutorialKey.QUEST_SUBTITLE).orElseThrow()),"))
    target = instance / "kubejs/server_scripts/atmx_router_quest_tutorial_test_only.js"
    with target.open("x", encoding="utf-8", newline="\n") as output:
        output.write(script)
    lines = []
    for page in tutorial["pages"]:
        if lines:
            lines.append("{@pagebreak}")
        lines.extend(page)
    return {"id": lock["quest_id"], "title": tutorial["title"], "subtitle": tutorial["subtitle"],
            "tasks": 1, "rewards": 1, "lines": lines}


def observe_router_quest(instance, log, result, tutorial, expected):
    if (instance / router_tutorial.LANG).exists():
        raise ValueError("FTB did not merge the XP Vacuum translation")
    checksum = sha256(instance / router_tutorial.MERGED_LANG)
    if checksum != tutorial["installed_sha256"][router_tutorial.LANG]:
        raise ValueError("FTB changed the XP Vacuum translation during the packaged boot")
    result["xp_quest"] = verify_witness(log, expected, marker=XP_TUTORIAL_MARKER)
    result["xp_quest_translation_sha256"] = checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version")
    args = parser.parse_args()
    if not re.fullmatch(r"0\.1\.0-preview\.\d+", args.version):
        parser.error("Use an installed preview version")
    evidence_path = ROOT / f"reference/audits/staged-{args.version}-package.json"
    package = read(evidence_path)
    instance = ROOT / "testing" / f"release-server-{args.version}"
    evidence = ROOT / "benchmarks" / instance.name
    if instance.resolve() != instance or evidence.resolve() != evidence or evidence.exists() or (instance / "baseline-world").exists():
        raise ValueError("Use a fresh clean package installation")
    lock = read(instance / "release-lock.json")
    expected = locked_jars(lock)
    if (
        package["clean_server_install"] != "PASSED"
        or package["version"] != lock["version"] or lock["version"] != args.version
        or package["server_instance"] != instance.relative_to(ROOT).as_posix()
        or not lock.get("replacements") or len(expected) != 472
        or inventory(instance) != expected or read(instance / "whitelist.json") != []
    ):
        raise ValueError("The witness must use the exact installed Preview release")
    if any(settings(instance).get(key) != value for key, value in active_settings(PORT).items()):
        raise ValueError("The packaged witness requires the isolated authenticated test listener")
    for path, checksum in package["artifacts"].items():
        if sha256(ROOT / path) != checksum:
            raise ValueError(f"Archive differs from the install check: {path}")
    verify_overlay(lock, instance)
    fixtures = FIXTURES.copy()
    tutorial = lock.get("quest_tutorial")
    xp_tutorial = lock.get("xp_quest_tutorial")
    navigation = lock.get("quest_navigation")
    verify_ctov = "config/openloader/packs/atmx_ctov_wares_filter/pack.mcmeta" in lock["overlay_sha256"]
    if tutorial:
        fixtures["kubejs/server_scripts/atmx_hnn_quest_tutorial_test_only.js"] = QUEST_FIXTURE
    verify_xp_hopper = HOPPER_ARTIFACT.name in expected
    verify_xp_router = verify_xp_hopper or ROUTER_ARTIFACT.name in expected
    if verify_xp_router:
        fixtures["kubejs/server_scripts/atmx_xp_router_test_only.js"] = ROUTER_FIXTURE

    def observe_xp(console, restored):
        results = {"xp_router": observe_router(console, restored, fixed=True)}
        if verify_xp_hopper:
            results["xp_hopper"] = observe_hopper(console, restored, z=HOPPER_Z)
        return results

    extra = observe_xp if verify_xp_router else None
    for relative, fixture in fixtures.items():
        destination = instance / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as output:
            output.write(fixture.read_bytes())
    if verify_xp_hopper:
        hopper_script = instance / "kubejs/server_scripts/atmx_xp_hopper_test_only.js"
        with hopper_script.open("xb") as output:
            output.write(hopper_fixture(HOPPER_Z))
    if xp_tutorial:
        expected_router_quest = router_fixture(instance, xp_tutorial)
    if navigation:
        destination = instance / "kubejs/server_scripts/atmx_quest_navigation_test_only.js"
        group = navigation["group"]
        with destination.open("x", encoding="utf-8", newline="\n") as output:
            output.write(f'const navigationExpectedGroup = "{group}"\n')
            output.write(NAVIGATION_FIXTURE.read_text(encoding="utf-8"))
        expected_navigation = {"group": group, "title": navigation["group_title"],
                               "chapters": navigation["expected_chapters"]}
    with (instance / "user_jvm_args.txt").open("a", encoding="utf-8", newline="\n") as output:
        output.write("\n-Duser.language=en\n-Duser.country=US\n")
    evidence.mkdir()
    first = {"name": "first-boot"}
    result = {
        "status": "FAILED", "version": args.version, "instance": package["server_instance"],
        "authenticated_players": 0, "complete_jar_count": len(expected),
        "install_lock_sha256": sha256(instance / "release-lock.json"), "runs": [first],
    }
    try:
        run(instance, evidence, first, startup_timeout=330, verify_restart=True, extra=extra)
        verify_runtime(first, evidence / "server.console.log")
        if tutorial:
            first["quest"] = verify_witness(evidence / "server.console.log", expected_quest())
            first["quest_translation_sha256"] = sha256(instance / MERGED_LANG)
            first["quest_table_sha256"] = sha256(instance / COMBINED_LANG)
        if xp_tutorial:
            observe_router_quest(instance, evidence / "server.console.log", first, xp_tutorial, expected_router_quest)
        if navigation:
            first["navigation"] = verify_navigation(evidence / "server.console.log", expected_navigation)
        second = resume_saved_center(instance, evidence / "restart.console.log", startup_timeout=330, extra=extra)
        second["name"] = "restart"
        verify_runtime({**first}, evidence / "restart.console.log")
        result["runs"].append(second)
        if tutorial:
            second["quest"] = verify_witness(evidence / "restart.console.log", expected_quest())
            second["quest_translation_sha256"] = sha256(instance / MERGED_LANG)
            second["quest_table_sha256"] = sha256(instance / COMBINED_LANG)
            if (instance / LANG).exists() or any(
                row["quest_translation_sha256"] != tutorial["installed_sha256"][LANG]
                for row in result["runs"]
            ):
                raise ValueError("FTB changed the installed quest tutorial across boots")
        if xp_tutorial:
            observe_router_quest(instance, evidence / "restart.console.log", second, xp_tutorial, expected_router_quest)
        if navigation:
            second["navigation"] = verify_navigation(evidence / "restart.console.log", expected_navigation)
        if verify_xp_hopper:
            verify_hopper(first["xp_hopper"], second["xp_hopper"], corrected=True)
            result["xp_hopper_jar_sha256"] = expected[HOPPER_ARTIFACT.name]
            result["xp_hopper_fixture_sha256"] = sha256(hopper_script)
        if verify_ctov:
            for row, filename in zip(result["runs"], ("server.console.log", "restart.console.log"), strict=True):
                console = (evidence / filename).read_text(encoding="utf-8", errors="replace")
                if WAREHOUSE_ERRORS.search(console):
                    raise ValueError("Full startup still decoded an inactive Wares table")
                row["inactive_wares_warehouse_startup_errors"] = 0
        for row in result["runs"]:
            row["graceful_exit_code"] = row["exit"]
        result["status"] = "PASSED"
    except Exception as error:
        result["reason"] = str(error)
        package["clean_installed_server_lifecycle"] = "FAILED"
        package["lifecycle_witness"] = (evidence / "lifecycle.json").relative_to(ROOT).as_posix()
        write(evidence_path, package)
        raise
    finally:
        write(evidence / "lifecycle.json", result)
    package["clean_installed_server_lifecycle"] = "PASSED"
    package["hnn_witness"] = (evidence / "lifecycle.json").relative_to(ROOT).as_posix()
    if tutorial:
        package["quest_tutorial_runtime"] = "PASSED"
        package["quest_tutorial_witness"] = package["hnn_witness"]
    if xp_tutorial:
        package["xp_quest_tutorial_runtime"] = "PASSED"
        package["xp_quest_tutorial_witness"] = package["hnn_witness"]
    if navigation:
        package["quest_navigation_runtime"] = "PASSED"
        package["quest_navigation_witness"] = package["hnn_witness"]
    if verify_ctov:
        package["inactive_wares_runtime"] = "PASSED"
        package["inactive_wares_witness"] = package["hnn_witness"]
    if verify_xp_router:
        package["xp_router_runtime"] = "PASSED"
        package["xp_router_witness"] = package["hnn_witness"]
    if verify_xp_hopper:
        package["xp_hopper_runtime"] = "PASSED"
        package["xp_hopper_witness"] = package["hnn_witness"]
    write(evidence_path, package)
    print("PASSED: the exact Preview archives reached both boots and preserved the mature models, selected rewards and power accounting.")


if __name__ == "__main__":
    main()