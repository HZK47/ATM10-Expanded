"""Synchronize the exact native earthen quote and minimum without changing machine recipes."""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
import re
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
TINT = SimpleNamespace(**run_path(str(SOURCE.parent / "tinted-glass-production/build.py")))
ROOT, RETRY, PACKED, COMPILER, LAPIS, BLACKSTONE = (
    TINT.ROOT, TINT.RETRY, TINT.PACKED, TINT.COMPILER, TINT.LAPIS, TINT.BLACKSTONE)
sys.path[:0] = [str(ROOT / "development/tools"), str(ROOT / "development/experiments/provider-reference-remaining")]
from build_release import EXPECTED_SERVER, SERVER, locked_jars, sha256 as file_hash
from record_candidate import payload

OUT = ROOT / "testing/replication-earthen-recovery-prices-build"
AUDITS = ROOT / "reference/audits"
MODES = ("", "-stellar-1", "-mobility-1", "-skyfall-1")
PROOF = ROOT / "development/experiments/claude-replication-recovery-audit"
CATALOG = json.loads((PROOF / "catalog.json").read_bytes())
CHECK_ROUTES = run_path(str(PROOF / "verify.py"))["check_recipe_shapes"]
META = TINT.META
MINING = TINT.DISCOVERY
DIRT = "minecraft:dirt"
COARSE = "minecraft:coarse_dirt"
GRAVEL = "minecraft:gravel"
SAND = "minecraft:sand"
MINIMUMS = {DIRT: 10, COARSE: 10}
QUARRY = "kubejs/server_scripts/atm10expanded/replication_quarry_grade_production.js"
AGGREGATE = "kubejs/server_scripts/atm10expanded/replication_engineering_aggregate_production.js"
OLD_SCRIPT = "129bdc738a4df0593035782e659ca3a6135bec7ec28c493555954b628247b299"
AGGREGATE_PIN = "e8e26226d02656e131393b18e1535548c123b63e11ff82952e9063035d2ee81e"
ADMISSION = "kubejs/server_scripts/atm10expanded/replication_hold.js"
VERSIONS = {
    MINING: ("0.1.12", "0.1.13", "e3d55ed432fde99c1b3b5b821f49e4014c3b97103251bf79d6d67fbb750698d3"),
    TINT.LOCAL: ("0.1.19.2", "0.1.19.3", "f52e2eba4b5bb1015ec1534034071592494a65ef87d6b5ae89e38fd9ec974352"),
    TINT.AUTHORITY: ("0.1.1.18.2", "0.1.1.18.3", "87947b93a2155f995dc0c71c57eade8232077b59341ed7384e98eae5d4a93d42"),
    TINT.CUSTODY: ("0.1.25.18.2", "0.1.25.18.3", "34984054bbb4e6003924371365e403a1a115466b3a70066d40bae71b84b333d2"),
    TINT.CUTTING: ("0.1.2.1", "0.1.2.2", "95c1f3415b815e72aa9d83c0d57bd160174532b7a8391ba1b9af483a556d0e9c"),
    "atmxreplicationcraftwitness": ("0.1.3", "0.1.4", "4e41c7aad49733d5b59ca425a2a30b412c830994a1cca557659d58090312c4d1"),
    "atmxreplicationsmelting": ("0.1.3", "0.1.4", "0621baddf2426529456adfbf12197cc4b9424a18989d39be49cf93cbd93acdce"),
    "atmxpoweredmaterialprices": ("0.1.1", "0.1.2", "486b8e22d7df68cfa0fcfb399867b2fbe860d36ea2a129c6f478916fc44e3fe3"),
}
PRODUCTION = {
    "replication": ("Replication-1.21.1-1.2.6.jar", "21a89e215ad6a9ecb8915d68c8be1e9be8846da91f4c0859f2cc189cdd62a90e"),
    "atmxproductionmatter": ("atmx-production-matter-source-0.1.2.jar",
                            "e7aa44af3ef32b0769fa0d1e572ff131d27186a47d76ce30cb568ba51e7b62d0"),
}
MARKER = "PASS exact native earthen floor and original item and block discovery"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def freeze(path, raw):
    check(path.resolve() == path and path.is_relative_to(OUT), f"Unsafe output path: {path}")
    if path.is_file():
        check(path.read_bytes() == raw, f"Frozen output changed: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as file:
        file.write(raw)


def select():
    profiles, selected, floors, native, script = {}, {}, {}, {}, None
    check(file_hash(SERVER) == EXPECTED_SERVER, "The original ATM10 server archive differs")
    with ZipFile(SERVER) as original:
        for mode in MODES:
            evidence = json.loads((AUDITS / f"integrated-development-candidate-206{mode}.json").read_bytes())
            folder = ROOT / evidence["archive_directory"]
            check(folder.resolve(strict=True) == folder and folder.parent == ROOT / "testing/packaged-candidates",
                  "Use exact workspace package pairs")
            check({name: file_hash(folder / name) for name in evidence["archive_sha256"]} == evidence["archive_sha256"],
                  f"The exact package pair differs: {folder.name}")
            with ZipFile(folder / "ATM10-Expanded-Client.zip") as client, ZipFile(folder / "ATM10-Expanded-Server.zip") as server:
                raw = server.read("release-lock.json")
                check(raw == client.read("overrides/atm10-expanded/release-lock.json") and
                      digest(raw) == evidence["shared_lock_sha256"], "The paired lock differs")
                lock = json.loads(raw)
                jars = locked_jars(lock)
                check(lock["version"] == evidence["version"] and lock["neoforge"] == "21.1.266",
                      "The selected release or native versions differ")
                check(digest(server.read("overlay/" + AGGREGATE)) == AGGREGATE_PIN and
                      b"MAX_RECIPE_DEPTH = 0" in server.read("overlay/config/replication/replication.toml") and
                      b"event.remove({ type: 'replication:matter_value' })" in server.read("overlay/" + ADMISSION),
                      "The original aggregate price or inference restrictions changed")
                check(QUARRY not in lock["overlay_sha256"] and digest(server.read("overlay/" + QUARRY)) == OLD_SCRIPT and
                      lock["server_overlay_sha256"][QUARRY] == OLD_SCRIPT and
                      "overrides/atm10-expanded/overlay/" + QUARRY not in client.namelist(),
                      "The previous server price owner differs")
                selected_rows = {entry["mod_id"]: entry for entry in (*lock["additions"], *lock.get("replacements", ()))
                                 if entry["server"]}
                by_file = {entry["filename"]: entry for entry in selected_rows.values()}
                for mod, (_, _, pin) in VERSIONS.items():
                    entry = selected_rows[mod]
                    check(entry["sha256"] == pin and not entry["client"] and entry.get("bundled"),
                          "The prior dedicated artifact differs: " + mod)
                for filename, pin in PRODUCTION.values():
                    check(jars.get(filename) == pin, "The measured native quote provider differs: " + filename)
                for key, (relative, pin) in CATALOG["jars"].items():
                    if key != "vanilla":
                        check(jars.get(Path(relative).name) == pin, "The checked native factory differs: " + relative)
                check(all("overlay/kubejs/" + member not in server.namelist()
                          for _, member, _ in CATALOG["recipes"].values()),
                      "A selected overlay replaced a checked native route")
                if not selected:
                    script = server.read("overlay/" + QUARRY)
                    # These are all of the project-owned dedicated binaries that can consume the new API pins.
                    selected = {mod: (entry["filename"], payload(entry, client, server)[0])
                                for mod, entry in selected_rows.items() if mod.startswith("atmx") and entry.get("bundled")}
                    for mod, (file, pin) in PRODUCTION.items():
                        raw_provider = payload(selected_rows[mod], client, server)[0]
                        check(digest(raw_provider) == pin, "Native quote provider bytes differ")
                        floors[mod] = (file, raw_provider)
                    for key, (relative, pin) in CATALOG["jars"].items():
                        filename = Path(relative).name
                        if key == "vanilla":
                            path = ROOT / CATALOG["package"]["native_instance"] / relative
                            raw_provider = RETRY.verified(path.relative_to(ROOT).as_posix(), pin).read_bytes()
                        elif filename in by_file:
                            raw_provider = payload(by_file[filename], client, server)[0]
                        else:
                            raw_provider = original.read(relative)
                        check(digest(raw_provider) == pin, "Native recipe provider bytes differ: " + filename)
                        native[key] = raw_provider
                else:
                    old_set = {mod: digest(pair[1]) for mod, pair in selected.items()}
                    new_set = {mod: entry["sha256"] for mod, entry in selected_rows.items()
                               if mod.startswith("atmx") and entry.get("bundled")}
                    check(all(old_set.get(mod) == new_set.get(mod) for mod in VERSIONS),
                          "Variant selected a different pricing artifact")
                    extra = {mod for mod, checksum in new_set.items() if old_set.get(mod) != checksum}
                    for mod in extra:
                        check(dependency_ranges(payload(selected_rows[mod], client, server)[0], mod).keys().isdisjoint(VERSIONS),
                              "Variant has an additional dependency to retarget: " + mod)
            profiles[evidence["version"]] = {key: evidence[key] for key in ("archive_sha256", "shared_lock_sha256")}
    return profiles, selected, floors, native, script


def dependency_ranges(raw, mod):
    metadata = PACKED.metadata(raw)
    return {row["modId"]: row.get("versionRange") for row in metadata.get("dependencies", {}).get(mod, ())}


def recipe_evidence(native, script):
    recipes = {}
    for name, (provider, member, pin) in CATALOG["recipes"].items():
        with ZipFile(BytesIO(native[provider])) as artifact:
            raw = artifact.read(member)
        check(digest(raw) == pin, f"The exact native recovery resource differs: {member}")
        recipes[name] = json.loads(raw)
    crusher = CHECK_ROUTES(recipes)

    original = {DIRT: 14, COARSE: 14, "minecraft:red_sand": 16}
    line = script.decode().splitlines()[0]
    check(line.startswith("const atmxQuarryGradeProduction = ")
          and {row["item"]: row["earth"] for row in json.loads(line.split(" = ", 1)[1])} == original
          and b"event.add('replication:cant_be_disintegrated', rule.item)" in script,
          "Exact existing price registration or disintegration protection changed")
    original_rows = [{ "item": item, "earth": earth } for item, earth in original.items()]
    current_rows = [{ "item": item, "earth": earth } for item, earth in (original | MINIMUMS).items()]
    before, after = (json.dumps(rows, separators=(",", ":")).encode() for rows in (original_rows, current_rows))
    check(script.count(before) == 1, "Duplicate native quote declaration")
    rendered = script.replace(before, after, 1)

    def fe(earth):
        return 12000 * earth + 16000

    old_fee, new_fee, gravel_fee, sand_fee = map(fe, (14, 10, 10, 12))
    check(2 * new_fee + 2 * gravel_fee == 4 * new_fee, "Coarse Dirt craft changes paid stock value")
    check(new_fee == gravel_fee and crusher == 1600, "Native one-for-one recovery conditions changed")
    economics = {
        "old_earth_per_item": original,
        "new_earth_per_item": original | MINIMUMS,
        "coarse_craft_previous_quote_gain_FE_equivalent": 4 * old_fee - 2 * old_fee - 2 * gravel_fee,
        "coarse_craft_new_quote_gain_FE_equivalent": 0,
        "native_crusher_closed_stock_conversion_cost_FE_per_four": 4 * crusher,
        "xycraft_declared_recipe_hypothetical_FE_equivalent_difference": sand_fee + new_fee - gravel_fee,
        "equivalence_scope": "Paid stock quote comparison. Native processing and recipes are unchanged.",
        "native_recipe_sha256": {member: pin for _, member, pin in CATALOG["recipes"].values()},
    }
    return rendered, economics


def check_centrifuge_scaffold(work, raw):
    with ZipFile(BytesIO(raw)) as archive:
        classes = [name for name in archive.namelist() if name.endswith("/CentrifugeTickSystem.class")]
    check(len(classes) == 1, "Unexpected XyCraft Centrifuge class layout")
    path = work / "native-xycraft.jar"
    path.write_bytes(raw)
    name = classes[0].removesuffix(".class").replace("/", ".")
    java = RETRY.JAVAC.with_name("javap.exe")
    bytecode = subprocess.check_output([str(java), "-p", "-c", "-classpath", str(path), name],
                                       encoding="utf-8", errors="replace", timeout=30)
    validator = next(block for block in bytecode.split("\n\n") if "isValidState(" in block)
    check(re.search(r"NotImplementedException.*?athrow", validator, re.S),
          "The selected Centrifuge validator changed and needs an updated recovery review")
    return "Exact native Centrifuge state validator throws NotImplementedException. The registered split is a hypothetical stock comparison."


def selected_rows():
    older, packed, assets, _ = PACKED.catalog()
    tinted = json.loads((TINT.OUT / "tinted-glass-integrated148-closure.json").read_bytes())
    check(tinted["replacements"][MINING]["sha256"] == VERSIONS[MINING][2], "The compiled tinted predecessor differs")
    rows = older + packed + [tinted["classifier_row"]]
    revised = deepcopy(rows)
    found = set()
    for row in revised:
        item = row["output"]
        if item in MINIMUMS:
            check(row["price"] == {LAPIS.prior.EARTH: 14} and row["minimum_quarry_earth"] == 14,
                  "The historical earthworks input changed")
            row["price"][LAPIS.prior.EARTH] = MINIMUMS[item]
            row["minimum_quarry_earth"] = MINIMUMS[item]
            found.add(item)
    check(found == MINIMUMS.keys(), "The full exact floor set was not changed")
    return rows, revised, assets


def build_discovery(work, original, before, after):
    clazz = "ReplicationMiningDiscovery"
    code = (BLACKSTONE.mining.SOURCE / f"{clazz}.java").read_text(encoding="utf-8")
    ores, aggregates = LAPIS.prior.aggregate.catalogs()
    native = LAPIS.quartz.quarry.discovery_source(BLACKSTONE.discovery_source(code), ores + aggregates)
    old_call = "            && (personal(player, material) || shared(player, team, material));"
    new_call = "            && (!QuartzRecipeGate.QUARTZ.equals(material.item) || QuartzRecipeGate.active(player.serverLevel()))\n" + old_call
    start = work / "baseline-mining.jar"
    start.write_bytes(original)
    deps = [start, *(RETRY.verified(path.relative_to(ROOT).as_posix(), pin) for path, pin in BLACKSTONE.mining.PINNED.items())]
    deps.extend(BLACKSTONE.mining.LIBRARIES / leaf for leaf in BLACKSTONE.mining.ADDITIONAL)
    compiled = {}
    for phase, rows in (("before", before), ("after", after)):
        generated = BLACKSTONE.one(LAPIS.prior.generated_discovery(native, rows), old_call, new_call)
        compiled[phase] = COMPILER.compile_combined(work / phase, {clazz: generated}, deps)
    enum = LAPIS.quartz.quarry.MINING_CLASS + "$Material.class"
    prior = PACKED.entries(original)
    check(compiled["before"].keys() == compiled["after"].keys() and compiled["before"].keys() <= prior.keys()
          and compiled["before"][enum] == prior[enum] != compiled["after"][enum], "Unable to reproduce the exact frozen enum")
    for member in compiled["before"].keys() - {enum}:
        check(all(COMPILER.inspect(work / phase / "classes", member) == COMPILER.inspect(start, member)
                  for phase in compiled), "Unrelated behavior changed: " + member)
    previous, successor, _ = VERSIONS[MINING]
    prior[enum] = compiled["after"][enum]
    prior[META] = LAPIS.quartz.quarry.metadata(prior[META].decode(), previous, successor).encode()
    path = work / "new-discovery.jar"
    RETRY.write(path, prior)
    return start, path, enum


def verify_floor(work, jars, assets, versions):
    runtime = BLACKSTONE.mining
    args = runtime.NEOFORGE / "win_args.txt"
    RETRY.verified(args.relative_to(ROOT).as_posix(), "e40e7af592644832e7d0a01f6873d01f6321a5935140d8ff9a0a73230b503205")
    line = next(row.removeprefix("-DlegacyClassPath=") for row in args.read_text().splitlines() if row.startswith("-DlegacyClassPath="))
    libs = [(runtime.PROFILE / part).resolve(strict=True) for part in line.split(";")]
    check(all(path.is_relative_to(runtime.PROFILE / "libraries") for path in libs), "Library path outside the detached profile")
    snapshots = []
    for jar, floor in zip(jars, versions, strict=True):
        cp = ";".join(path.as_posix() for path in (jar, assets, *runtime.PINNED, *libs))
        argfile = work / (jar.stem + ".args")
        argfile.write_text(f'-Xmx384m\n--class-path "{cp}"\n"{(SOURCE / "EarthenFloorFixture.java").as_posix()}"\n{floor}\n',
                           encoding="utf-8")
        result = subprocess.run([str(RETRY.JAVAC.with_name("java.exe")), "@" + str(argfile)], cwd=work,
                                capture_output=True, text=True, timeout=75)
        check(result.returncode == 0 and MARKER in result.stdout, result.stdout + result.stderr)
        snapshots.append({row.split()[1]: int(row.split()[2]) for row in result.stdout.splitlines() if row.startswith("FLOOR ")})
    prior, revised = snapshots
    check(len(prior) > 20 and prior.keys() == revised.keys() and
          {item: revised[item] for item in prior if prior[item] != revised[item]} == MINIMUMS,
          "A native material floor changed outside the intended Dirt and Coarse Dirt prices")
    return len(prior)


def successors(work, selected, price_artifact, enum):
    graph = {mod: {dep: value for dep, value in dependency_ranges(raw, mod).items() if dep in VERSIONS}
             for mod, (_, raw) in selected.items()}
    check({mod for mod, row in graph.items() if row} | {MINING} == VERSIONS.keys(),
          "The selected reverse dependency closure differs")
    result = {}
    for mod, (old_version, new_version, old_pin) in VERSIONS.items():
        filename, original = selected[mod]
        check(digest(original) == old_pin and filename.endswith(f"-{old_version}.jar"), "Selected artifact drift: " + mod)
        pins = {dep: VERSIONS[dep][:2] for dep in graph[mod]}
        check(all(graph[mod][dep] == f"[{pin[0]}]" for dep, pin in pins.items()), "Changed prior dependency pin: " + mod)
        raw = price_artifact if mod == MINING else LAPIS.helper["metadata_jar"](original, mod, old_version, new_version, pins)[0]
        before, after = (PACKED.entries(data) for data in (original, raw))
        delta = sorted(key for key in after if after[key] != before.get(key))
        allowable = {META, enum} if mod == MINING else {META}
        check(before.keys() == after.keys() and set(delta) == allowable and
              all(dependency_ranges(raw, mod).get(dep) == f"[{pin[1]}]" for dep, pin in pins.items()),
              "Unexpected payload or metadata changes: " + mod)
        path = OUT / f"{filename.removesuffix(f'-{old_version}.jar')}-{new_version}.jar"
        freeze(path, raw)
        result[mod] = {"path": path.relative_to(ROOT).as_posix(), "sha256": digest(raw), "version": new_version,
                       "predecessor_sha256": old_pin, "changed_members": delta}
    return result


def main():
    profiles, selected, floors, native, script = select()
    overlay, economics = recipe_evidence(native, script)
    old_rows, new_rows, assets = selected_rows()
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=OUT, prefix="earthen-price-") as temporary:
        work = Path(temporary)
        old, new, member = build_discovery(work, selected[MINING][1], old_rows, new_rows)
        checked = verify_floor(work, (old, new), assets, (14, 10))
        PACKED.check_paid_floor(work, floors, selected[TINT.LOCAL][1])
        economics["xycraft_native_execution_evidence"] = check_centrifuge_scaffold(work, native["xycraft"])
        replacements = successors(work, selected, new.read_bytes(), member)
    path = OUT / "overlay" / QUARRY
    freeze(path, overlay)
    record = {"requirements": ["REPL-01", "REPL-02"], "profiles": profiles, "replacements": replacements,
              "overlay": {"path": path.relative_to(ROOT).as_posix(), "destination": QUARRY, "sha256": digest(overlay),
                          "previous_sha256": OLD_SCRIPT, "side": "server"},
              "economics": economics, "detached_native_floor": {"result": "PASSED", "positive_floors_compared": checked},
              "source_sha256": {key: digest((SOURCE / key).read_bytes())
                                for key in ("README.md", "EarthenFloorFixture.java", "build.py")},
              "minecraft_launched": False}
    freeze(OUT / "verification.json", (json.dumps(record, indent=2, sort_keys=True) + "\n").encode())
    print(f"{MARKER}; {checked} native positive floors compared; {len(replacements)} exact artifact successors")


if __name__ == "__main__":
    main()
