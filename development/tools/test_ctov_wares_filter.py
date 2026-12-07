"""Compare native CTOV loading with and without its inactive Wares loot resources."""
import argparse
import json
import re
import shutil
from zipfile import ZipFile

from build_release import locked_jars, sha256
from smoke_server import Console, READY, ROOT, SAVE

PORT = 25589
RUNTIME = ROOT / "server/runtime"
OVERLAY = ROOT / "development/experiments/ctov-wares-filter/config/openloader/packs/atmx_ctov_wares_filter"
CTOV = "neoforge-ctov-1.21.1-3.6.4.jar"
DEPENDENCIES = (CTOV, "lithostitched-1.8.1-neoforge-21.1.jar",
                "OpenLoader-neoforge-1.21.1-21.1.5.jar", "prickle-neoforge-1.21.1-21.1.11.jar")
ERROR = re.compile(r"Couldn't parse element .*:\s*wares:chests/village/(\w+_warehouse) ")
NAMESPACE = "data/wares/"


def audit_original():
    info = json.loads((OVERLAY / "pack.mcmeta").read_text(encoding="utf-8"))
    filter_rule, = info["filter"]["block"]
    if filter_rule["namespace"] != "wares":
        raise ValueError("The filter must be scoped to Wares loot resources")
    with ZipFile(RUNTIME / "mods" / CTOV) as jar:
        resources = {name.removeprefix(NAMESPACE) for name in jar.namelist()
                     if name.startswith(NAMESPACE + "loot_table/") and name.endswith(".json")}
        tables = {name for name in resources
                  if name.startswith("loot_table/chests/village/") and name.endswith("_warehouse.json")}
        if len(tables) != 7 or {name for name in resources if re.fullmatch(filter_rule["path"], name)} != tables:
            raise ValueError("The filter differs from the seven known incompatible tables")
        additions = [name for name in jar.namelist()
                     if name.startswith("data/ctov/lithostitched/worldgen_modifier/wares/") and name.endswith(".json")]
        if len(additions) != 21 or any(
            {"type": "neoforge:mod_loaded", "modid": "wares"}
            not in json.loads(jar.read(name))["neoforge:conditions"] for name in additions
        ):
            raise ValueError("Every warehouse worldgen entry must remain guarded by the absent mod")
    return {name.rsplit("/", 1)[1].removesuffix(".json") for name in tables}


def exercise(instance, evidence, phase):
    log = evidence / f"{phase}.console.log"
    console = Console(instance, log)
    try:
        ready = console.wait_for(READY, 175)
        console.command("datapack list enabled")
        packs = console.wait_for(r"data pack\(s\) enabled", 30)
        console.command("execute in minecraft:overworld run loot spawn 0 225 0 loot ctov:chests/village/village_smith")
        loot = console.wait_for(r"Dropped \d+ items?", 30)
        console.command("save-all flush")
        saved = console.wait_for(SAVE, 90)
        console.stop()
        relevant = ERROR.findall(log.read_text(encoding="utf-8", errors="replace"))
        return {"ready": ready, "saved": saved, "ctov_smith_loot": loot, "enabled_packs": packs,
                "unparseable_warehouse_tables": sorted(set(relevant)), "exit": 0}
    finally:
        console.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance")
    args = parser.parse_args()
    if not re.fullmatch(r"expanded-ctov-wares-filter-[a-z0-9-]+", args.instance):
        parser.error("Use a fresh named CTOV filter fixture")
    instance = ROOT / "testing" / args.instance
    evidence = ROOT / "benchmarks" / args.instance
    if any(path.exists() or path.resolve() != path for path in (instance, evidence)):
        raise ValueError("Use fresh fixture and evidence directories")
    lock = json.loads((RUNTIME / "release-lock.json").read_text(encoding="utf-8"))
    expected = locked_jars(lock)
    jars = {name: sha256(RUNTIME / "mods" / name) for name in DEPENDENCIES}
    if jars != {name: expected[name] for name in DEPENDENCIES} or any("wares" in name.lower() for name in expected):
        raise ValueError("Use the exact locked CTOV and OpenLoader dependencies without Wares")
    expected_tables = audit_original()
    for relative in ("mods", "tmp"):
        (instance / relative).mkdir(parents=True)
    evidence.mkdir()
    shutil.copytree(RUNTIME / "libraries", instance / "libraries")
    for name in DEPENDENCIES:
        shutil.copy2(RUNTIME / "mods" / name, instance / "mods" / name)
    (instance / "eula.txt").write_text("eula=true\n", encoding="ascii")
    (instance / "whitelist.json").write_text("[]\n", encoding="ascii")
    (instance / "server.properties").write_text(
        f"server-ip=127.0.0.1\nserver-port={PORT}\nonline-mode=true\nwhite-list=true\n"
        "enforce-whitelist=true\nenable-rcon=false\nenable-query=false\nlevel-seed=102621586\n"
        "view-distance=5\nsimulation-distance=4\n",
        encoding="ascii",
    )
    (instance / "user_jvm_args.txt").write_text(
        "-Xms512M\n-Xmx1536M\n-Duser.language=en\n-Duser.country=US\n", encoding="ascii",
    )
    result = {"status": "FAILED", "scope": "Exact reduced CTOV runtime while Wares is absent.",
              "jars": jars, "filter_sha256": sha256(OVERLAY / "pack.mcmeta"), "runs": {}}
    try:
        result["runs"]["baseline"] = exercise(instance, evidence, "baseline")
        if set(result["runs"]["baseline"]["unparseable_warehouse_tables"]) != expected_tables:
            raise ValueError("The original boot did not reproduce all seven incompatible resources")
        shutil.copytree(OVERLAY, instance / "config/openloader/packs" / OVERLAY.name)
        result["runs"]["filtered"] = exercise(instance, evidence, "filtered")
        if result["runs"]["filtered"]["unparseable_warehouse_tables"]:
            raise ValueError("The seven scoped resources were not excluded")
        result["status"] = "PASSED"
        print("PASSED: seven inactive Wares tables were filtered and CTOV smith loot still generated.")
    except Exception as error:
        result["reason"] = str(error)
        raise
    finally:
        (evidence / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
