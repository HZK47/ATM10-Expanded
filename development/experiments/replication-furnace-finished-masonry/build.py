"""Extend the existing exact-output native Furnace witness and canonical paid prices."""

from hashlib import file_digest, sha256
import json
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
POLICY = SOURCE.parent / "replication-policy"
OLDER = run_path(str(POLICY / "paid-roster-reachability/furnace-cracked-stonework/build.py"))
FURNACE, RETRY, NATIVE, COMPILER, AUDIT = (
    OLDER[name] for name in ("FURNACE", "RETRY", "NATIVE", "COMPILER", "AUDIT")
)
OUT = ROOT / "testing/replication-furnace-finished-masonry-build"
MOD = FURNACE["MOD"]
OVERLAY = FURNACE["OVERLAY"]
PARENT = "atmx-furnace-replication-discovery-0.1.1.jar"
ARTIFACT = "atmx-furnace-replication-discovery-0.1.2.jar"
PARENT_SHA = "7db0dbca455cff334a880617cc9009eedbc39d8bc6609727a2e4c30e1e0d4fe8"
OLD_PRICE_SHA = "2828283386f85815526f8956c4c64cb4b9e68e319876c3c8c7841c10dd704f21"
STAIR_RECIPE = "kubejs/data/railcraft/recipe/crusher/crushing_brick_stairs.json"
STAIR_SHA = "560d4d533afdc0fb43dd1b72708890b62015dcead8d3dfcb7c467d2882506fef"
NATIVE_CRAFTS = {
    "red_sandstone": ("red_sand", "2815c968379ee17dc09c78e98b3fbf1f6d0b8fa36d9abdfb434fc1684aafd344"),
    "quartz_block": ("quartz", "7b1cbfe78591dc46931a1fc7ffbd2c14307715bb5a7e51db3f019ee81e6602b3"),
}
CATALOG = OLDER["CATALOG"]
META = OLDER["META"]


def digest(raw):
    return sha256(raw).hexdigest()


def file_hash(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_catalog(assets):
    original, recipes = FURNACE["catalog"](assets)
    inherited = json.loads((POLICY / "paid-roster-reachability/furnace-cracked-stonework/catalog.json").read_bytes())["rows"]
    additions = json.loads((SOURCE / "catalog.json").read_bytes())
    require(additions["schema"] == 1 and len(additions["rows"]) == 4, "Expected four reviewed exact rows")
    with ZipFile(assets) as native:
        for block, (ingredient, checksum) in NATIVE_CRAFTS.items():
            raw = native.read(f"data/minecraft/recipe/{block}.json")
            expected = {"type": "minecraft:crafting_shaped", "category": "building",
                        "key": {"#": {"item": "minecraft:" + ingredient}}, "pattern": ["##", "##"],
                        "result": {"count": 1, "id": "minecraft:" + block}}
            require(digest(raw) == checksum and json.loads(raw) == expected, f"Changed native substrate craft: {block}")
        for row in (*inherited, *additions["rows"]):
            output = row["output"]
            require(output == row["recipe"] and len(row["inputs"]) == 1 and output not in recipes,
                    "Expected an exact native recipe for a single plain output")
            member = "data/minecraft/recipe/" + output.split(":", 1)[1] + ".json"
            raw = native.read(member)
            recipe = json.loads(raw)
            require(digest(raw) == row["recipe_sha256"] and recipe["type"] == "minecraft:smelting"
                    and recipe["ingredient"] == {"item": row["inputs"][0]}
                    and recipe["result"] == {"id": output} and recipe["cookingtime"] == 200,
                    f"Exact native Furnace bill changed: {output}")
            recipes[output] = raw
    return original + inherited, additions["rows"], recipes


def priced_items(observed):
    output = {}
    for row in observed["registered"]:
        recipe = row["recipe"]
        if recipe["type"] != AUDIT["TYPE"]:
            continue
        item = recipe["input"]["item"]
        require(item not in output, f"Repeated paid price {item}")
        output[item] = row
    return output


def selected(work, added):
    sys.path.insert(0, str(ROOT / "development/experiments/provider-reference-remaining"))
    from record_candidate import payload
    from build_release import locked_jars

    mod_pins = {name: pin for name, (_, pin) in FURNACE["SELECTED"].items()} | {MOD: PARENT_SHA}
    baseline = FURNACE["NATIVE_SHA"]
    deps, profiles = {}, {}
    paid = None
    for variant in ("", "-stellar-1", "-mobility-1", "-skyfall-1"):
        receipt = ROOT / f"reference/audits/integrated-development-candidate-198{variant}.json"
        current = json.loads(receipt.read_bytes())
        folder = ROOT / current["archive_directory"]
        c, s = (folder / f"ATM10-Expanded-{side}.zip" for side in ("Client", "Server"))
        require(all(file_hash(path) == current["archive_sha256"][path.name] for path in (c, s)),
                "Selected package archive hash differs")
        with ZipFile(c) as client, ZipFile(s) as server:
            prefix = "overrides/atm10-expanded/"
            locked = server.read("release-lock.json")
            require(locked == client.read(prefix + "release-lock.json") and digest(locked) == current["shared_lock_sha256"],
                    "Selected package release locks differ")
            lock = json.loads(locked)
            installed = locked_jars(lock)
            require(all(installed.get(name) == pin for name, pin in baseline.items()),
                    "Selected native price, Furnace or recovery provider differs")
            mods = {row["mod_id"]: row for row in lock["additions"] if row.get("server")}
            require(not mods[MOD]["client"] and mods[MOD]["filename"] == PARENT,
                    "Unexpected original Furnace deployment")
            for name, pin in mod_pins.items():
                row = mods[name]
                require(row["sha256"] == pin, f"Exact native authority changed: {name}")
                if name not in deps:
                    data = payload(row, client, server)[0]
                    require(digest(data) == pin, f"Changed selected provider bytes: {name}")
                    deps[name] = work / row["filename"]
                    deps[name].write_bytes(data)
            require(digest(server.read("overlay/" + OVERLAY)) == OLD_PRICE_SHA, "Prior Furnace price script differs")
            require(digest(server.read("overlay/" + STAIR_RECIPE)) == STAIR_SHA, "The selected Brick stair recovery differs")
            files = lock["overlay_sha256"] | lock["server_overlay_sha256"]
            names = {*NATIVE_CRAFTS, *(row["output"].split(":")[1] for row in added)}
            require(all(f"kubejs/data/minecraft/recipe/{name}.json" not in files for name in names),
                    "Another selected overlay replaces a native craft or smelt")
            observed = AUDIT["active_scripts"](server, mods)
            prices = priced_items(observed)
            require(len(prices) == 52 and all(row["output"] not in prices for row in added),
                    "The original paid catalog differs or already prices a proposed output")
            if paid is not None:
                require(paid == prices, "Selected variants price native substrates differently")
            paid = prices
        profiles[current["version"]] = {"archive_sha256": current["archive_sha256"],
                                        "shared_lock_sha256": current["shared_lock_sha256"]}
    return deps, profiles, paid


def verify_prices(old_rows, added, existing):
    references = {}
    for row in added:
        costs = []
        for stock in row["candidate_reference_floors"]:
            matter = existing[stock["item"]]["recipe"]["matter"]
            require(len(matter) == 1 and matter[0]["type"] == "replication:earth" and stock["count"] > 0,
                    f"Unrecognized Earth reference floor: {stock['item']}")
            costs.append(matter[0]["amount"] * stock["count"])
        floor = max(costs)
        require(row["earth"] == floor + 8, f"Paid quote differs from its measured floor: {row['output']}")
        references[row["output"]] = floor
    script = FURNACE["overlay"](old_rows + added)
    call = subprocess.run(
        ["node", str(POLICY / "paid-roster-reachability/capture_prices.cjs")],
        input=json.dumps({"loaded": [MOD, *FURNACE["SELECTED"]], "scripts": {OVERLAY: script.decode()}}),
        check=True, capture_output=True, text=True, timeout=30,
    )
    output = json.loads(call.stdout)
    priced = priced_items(output)
    require(all(output["seen"].values()) and len(priced) == len(old_rows) + len(added),
            "The new Furnace prices did not register their exact rows")
    for row in old_rows + added:
        item = row["output"]
        actual = priced[item]
        require(item in output["denied"] and actual["id"] == "atm10expanded:production_price/" + item.split(":")[1]
                and actual["recipe"]["matter"] == [{"type": "replication:earth", "amount": row["earth"]}],
                f"Changed canonical Earth quote or disintegration exclusion: {item}")
        if item in existing:
            require(actual["recipe"] == existing[item]["recipe"], "Original Furnace quote changed")
    return script, references


def build_companion(work, paths, assets, old_rows, added, recipes):
    deps = [RETRY.verified(path.relative_to(ROOT).as_posix(), checksum) for path, checksum in NATIVE.PINNED.items()
            if not path.name.startswith("atmx-")]
    deps += [RETRY.verified("downloads/ServerFiles-8.6/mods/" + name, checksum)
             for name, checksum in FURNACE["NATIVE_SHA"].items() if name.startswith("ftb-chunks-")]
    deps += [NATIVE.LIBRARIES / name for name in NATIVE.ADDITIONAL]
    mc = next(path for path in deps if path.name.endswith("-srg.jar"))
    patched = next(path for path in deps if path.name == "neoforge-21.1.266-server.jar")
    fast = RETRY.verified("downloads/ServerFiles-8.6/mods/" + FURNACE["FF"], FURNACE["NATIVE_SHA"][FURNACE["FF"]])
    hooks = FURNACE["native_paths"](patched, fast, paths)
    deps = [*paths.values(), *deps]
    with ZipFile(paths[MOD]) as old:
        prior = {name: old.read(name) for name in old.namelist()}
    original_catalog = COMPILER["compile_combined"](
        work / "parent-catalog", {"SmeltCatalog": FURNACE["java_table"](old_rows)}, deps)
    require(original_catalog == {CATALOG: prior[CATALOG]}, "Inherited seven-row Furnace catalog did not reproduce")
    rows = old_rows + added
    classes = COMPILER["compile_combined"](work / "extended-catalog", {"SmeltCatalog": FURNACE["java_table"](rows)}, deps)
    additions = {name: data for name, data in FURNACE["additional_resources"](rows).items() if name not in prior}
    require(set(classes) == {CATALOG} and len(additions) == len(added) and all("/advancement/" in n for n in additions),
            "Unexpected inherited code or advancement replacement")
    require(prior[META].count(b'version="0.1.1"') == 1, "Selected original version changed")
    members = prior | classes | additions | {META: prior[META].replace(b'version="0.1.1"', b'version="0.1.2"')}
    jar = work / ARTIFACT
    RETRY.write(jar, members)
    verify = FURNACE["run_fixture"]
    verify.__globals__["EXACT"] = FURNACE["EXACT"] | {row["output"]: tuple(row["inputs"]) for row in rows}
    fixture, shell = verify(work, jar, patched, mc, assets, deps, recipes)
    return jar.read_bytes(), hooks, fixture, shell


def main():
    require(OUT.resolve() == OUT, "Expected isolated Furnace masonry output")
    assets = RETRY.verified(str(FURNACE["ASSETS"]), FURNACE["ASSET_SHA"])
    old_rows, added, recipes = read_catalog(assets)
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="furnace-masonry-", dir=OUT) as folder:
        work = Path(folder)
        paths, profiles, existing = selected(work, added)
        script, proof = verify_prices(old_rows, added, existing)
        jar, hooks, fixture, shell = build_companion(work, paths, assets, old_rows, added, recipes)
    target = OUT / "server-overlay" / OVERLAY
    target.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "requirements": ["REPL-01", "REPL-02"],
        "artifact": ARTIFACT,
        "artifact_sha256": digest(jar),
        "provider_sha256": FURNACE["NATIVE_SHA"] | {PARENT: PARENT_SHA},
        "profiles": profiles,
        "replacement_server_overlay_path": target.relative_to(ROOT).as_posix(),
        "replacement_server_overlay_sha256": digest(script),
        "replaced_server_overlay_sha256": OLD_PRICE_SHA,
        "added_rows": added,
        "reviewed_reference_floors_earth": proof,
        "native_substrate_craft_sha256": {name: pin for name, (_, pin) in NATIVE_CRAFTS.items()},
        "exact_selected_original_recipe_count": len(existing),
        "native_authority": hooks,
        "detached_native_fixture": fixture,
        "detached_fixture_shell_sha256": shell,
        "source_sha256": {name: file_hash(SOURCE / name) for name in ("build.py", "catalog.json", "README.md")},
        "minecraft_launched": False,
    }
    frozen = {OUT / ARTIFACT: jar, target: script,
              OUT / "verification.json": (json.dumps(record, indent=2) + "\n").encode()}
    for path, data in frozen.items():
        require(path.resolve() == path and path.is_relative_to(OUT), "Build output escaped isolated directory")
        OLDER["ARCANE"]["freeze"](path, data)
    print(fixture)
    print(f"{OUT / ARTIFACT} {record['artifact_sha256']}")


if __name__ == "__main__":
    main()
