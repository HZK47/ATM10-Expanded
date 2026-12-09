"""Extend the exact paid Furnace catalog to vanilla and Dyenamics glazes."""
from hashlib import file_digest
from io import BytesIO
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from recovery import require, sha, take_snapshot


SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
PRIOR = run_path(str(SOURCE.parent / "replication-furnace-finished-masonry/build.py"))
FURNACE, RETRY, NATIVE, COMPILER, AUDIT = (
    PRIOR[name] for name in ("FURNACE", "RETRY", "NATIVE", "COMPILER", "AUDIT")
)
MOD, OVERLAY, META, CATALOG = (PRIOR[name] for name in ("MOD", "OVERLAY", "META", "CATALOG"))
OUT = ROOT / "testing/replication-glazed-terracotta-build"
DYENAMICS = "dyenamics-1.21.1-3.5.0.jar"
DYES_PIN = "06e5af2f5f636e35f34710987b21e34a186986c703fc0d352838fd6ef4ba9729"
PREVIOUS = "atmx-furnace-replication-discovery-0.1.2.jar"
PREVIOUS_PIN = "383adaa2f4151c5c34cce1d1b896915de4efb71cda3eb18696529bd1b4a4091c"
PREVIOUS_OVERLAY = "f6f218f77debbd1bc1c495e836164129f871b8c534fff0baf529fea3d172ea73"
ARTIFACT = "atmx-furnace-replication-discovery-0.1.3.jar"
EARTH = 68


def digest_file(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read_palette(assets, dye_assets):
    old, last, recipes = PRIOR["read_catalog"](assets)
    previous = old + last
    additions = []
    for source, namespace, count in ((assets, "minecraft", 16), (dye_assets, "dyenamics", 18)):
        prefix = f"data/{namespace}/recipe/"
        with ZipFile(source) as jar:
            names = sorted(n for n in jar.namelist() if n.startswith(prefix) and n.endswith("_glazed_terracotta.json"))
            require(len(names) == count, f"Expected {count} native {namespace} glazed recipes")
            for name in names:
                item = namespace + ":" + Path(name).stem
                substrate = item.replace("_glazed_terracotta", "_terracotta")
                raw = jar.read(name)
                recipe = json.loads(raw)
                produced = recipe["result"]
                require(recipe["type"] == "minecraft:smelting" and recipe["ingredient"] == {"item": substrate}
                        and produced.get("id") == item and produced.get("count", 1) == 1
                        and recipe["cookingtime"] == 200, f"Native glaze contract differs: {item}")
                additions.append({"recipe": item, "output": item, "inputs": [substrate],
                                  "earth": EARTH, "recipe_sha256": sha(raw),
                                  "candidate_reference_floors": [{"item": "minecraft:terracotta", "count": 1}]})
                require(item not in recipes, f"Existing Furnace recipe collides: {item}")
                recipes[item] = raw
    leaves = [row["output"].split(":")[1] for row in previous + additions]
    require(len(leaves) == len(set(leaves)), "The canonical paid key or advancement would collide")
    return previous, additions, recipes


def selected(work, palette):
    sys.path.insert(0, str(ROOT / "development/experiments/provider-reference-remaining"))
    from record_candidate import payload
    from build_release import locked_jars

    profiles, deps, installed, baseline, supplements, shared_prices = {}, {}, {}, {}, {}, None
    overlay_paths = [f"kubejs/data/{item.split(':')[0]}/recipe/{item.split(':')[1]}.json" for item in palette]
    wanted = {k: value[1] for k, value in FURNACE["SELECTED"].items()} | {MOD: PREVIOUS_PIN}
    for suffix in ("", "-stellar-1", "-mobility-1", "-skyfall-1"):
        receipt = json.loads((ROOT / f"reference/audits/integrated-development-candidate-204{suffix}.json").read_bytes())
        folder = ROOT / receipt["archive_directory"]
        client_path, server_path = (folder / f"ATM10-Expanded-{s}.zip" for s in ("Client", "Server"))
        require(all(digest_file(p) == receipt["archive_sha256"][p.name] for p in (client_path, server_path)),
                f"Broken candidate archive: {receipt['version']}")
        with ZipFile(client_path) as client, ZipFile(server_path) as server:
            lock_raw = server.read("release-lock.json")
            require(lock_raw == client.read("overrides/atm10-expanded/release-lock.json")
                    and sha(lock_raw) == receipt["shared_lock_sha256"], "Selected pair lock differs")
            lock = json.loads(lock_raw)
            jars = locked_jars(lock)
            require(jars.get(DYENAMICS) == DYES_PIN
                    and all(jars.get(name) == value for name, value in FURNACE["NATIVE_SHA"].items()),
                    "Selected native Furnace authority differs")
            require(sha(server.read("overlay/" + OVERLAY)) == PREVIOUS_OVERLAY, "Missing exact .200 paid Furnace overlay")
            resources = lock["overlay_sha256"] | lock["server_overlay_sha256"]
            require(all(name not in resources for name in overlay_paths), "A selected datapack replaces a palette recipe")
            rows = {row["mod_id"]: row for row in (*lock["additions"], *lock.get("replacements", ())) if row["server"]}
            require(not rows[MOD]["client"] and rows[MOD]["filename"] == PREVIOUS, "Unexpected predecessor placement")
            for mod, pin in wanted.items():
                row = rows[mod]
                require(row["sha256"] == pin, f"Selected native authority changed: {mod}")
                if mod not in deps:
                    data, _ = payload(row, client, server)
                    deps[mod] = work / row["filename"]
                    deps[mod].write_bytes(data)
            observed = AUDIT["active_scripts"](server, rows)
            priced = PRIOR["priced_items"](observed)
            require(len(priced) == 56 and not palette.intersection(priced), "The old price catalog differs")
            require(len(observed["denied"]) == len(set(observed["denied"])), "Unexpected baseline denial aliases")
            require(shared_prices is None or priced == shared_prices, "Price balance differs by candidate")
            shared_prices = priced
            for filename, checksum in jars.items():
                require(filename not in installed or installed[filename] == checksum, f"Provider varies: {filename}")
                installed[filename] = checksum
            for row in lock["baseline_server_jars"]:
                filename = Path(row["path"]).name
                if jars.get(filename) == row["sha256"]:
                    baseline[filename] = row["sha256"]
            for row in rows.values():
                name, pin = row["filename"], row["sha256"]
                if (name, pin) not in supplements:
                    data, _ = payload(row, client, server)
                    supplements[(name, pin)] = data
        profiles[receipt["version"]] = {key: receipt[key] for key in ("archive_sha256", "shared_lock_sha256")}
        # Pack stage includes only overlays and may add recipe data outside KubeJS.
        supplements[(server_path.parent.name + "/" + server_path.name, digest_file(server_path))] = server_path
    originals = ROOT / "downloads/ServerFiles-8.6/mods"
    for filename, checksum in sorted(installed.items()):
        if (filename, checksum) in supplements:
            continue
        path = originals / filename
        require(baseline.get(filename) == checksum and digest_file(path) == checksum, f"Missing exact provider: {filename}")
        supplements[(filename, checksum)] = path
    return deps, profiles, shared_prices, supplements


def native_fixture(work, jar, patched, mc, assets, deps, recipes, additions):
    existing = Path(FURNACE["SOURCE"])
    shell = existing.parent / "exact-stonecutter-witness/NativeStonecutProbe.java"
    shell = shell.read_text(encoding="utf-8").split("    private static void click(", 1)[0]
    tail = (existing / "NativeSmeltProbe.java").read_text(encoding="utf-8")
    boot = "        Bootstrap.bootStrap();"
    require(shell.count("class NativeStonecutProbe {") == 1 and tail.count(boot) == 1, "Furnace fixture hooks changed")
    head = """package dev.atmx.replication.smelting;
import net.minecraft.core.NonNullList;
import net.minecraft.tags.TagKey;
import net.minecraft.world.SimpleContainer;
import net.minecraft.world.inventory.FurnaceMenu;
import net.minecraft.world.inventory.SimpleContainerData;
import net.minecraft.world.item.crafting.SmeltingRecipe;
import net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity;
import net.minecraft.world.level.block.entity.FurnaceBlockEntity;
"""
    src = work / "NativeSmeltProbe.java"
    src.write_text(head + shell.replace("NativeStonecutProbe", "NativeSmeltProbe").replace("Blocks.STONECUTTER", "Blocks.FURNACE")
                   + tail.replace(boot, boot + "\n        PaletteItems.registerFixtureItems(args);"), encoding="utf-8")
    targets = [
        "world/level/block/entity/AbstractFurnaceBlockEntity",
        "world/level/block/entity/AbstractFurnaceBlockEntity$1",
        "world/inventory/AbstractContainerMenu", "world/inventory/AbstractContainerMenu$1",
        "world/inventory/AbstractFurnaceMenu", "world/inventory/FurnaceResultSlot",
    ]
    native_patch = work / "detached-native-furnace.jar"
    with ZipFile(patched) as archive:
        files = [f"net/minecraft/{name}.class" for name in targets]
        RETRY.write(native_patch, {name: archive.read(name) for name in files})
    profile = NATIVE.PROFILE
    args_path = RETRY.verified((profile / "libraries/net/neoforged/neoforge/21.1.266/win_args.txt").relative_to(ROOT).as_posix(),
                               "e40e7af592644832e7d0a01f6873d01f6321a5935140d8ff9a0a73230b503205")
    needle = "-DlegacyClassPath="
    line = next(row.removeprefix(needle) for row in args_path.read_text().splitlines() if row.startswith(needle))
    libraries = [(profile / name).resolve(strict=True) for name in line.split(os.pathsep)]
    require(all(path.is_relative_to(profile / "libraries") and path.suffix == ".jar" for path in libraries),
            "Unexpected native fixture classpath")
    cp = os.pathsep.join(path.as_posix() for path in
                         dict.fromkeys([jar, native_patch, mc, assets, *deps, *libraries]) if path != patched)
    additional = {row["output"]: tuple(row["inputs"]) for row in additions}
    args = []
    for item, raw in recipes.items():
        path = work / (item.replace(":", "-") + ".json")
        path.write_bytes(raw)
        args.extend([path.name, item, additional.get(item, FURNACE["EXACT"].get(item, ("",)))[0]])
    require(all(args), "Missing native fixture substrate")
    classes = work / "fixture"
    classes.mkdir()
    compile_args = work / "compile.args"
    files = f'"{src.as_posix()}"\n"{(SOURCE / "PaletteItems.java").as_posix()}"'
    compile_args.write_text(f'--release 21\n-proc:none\n-classpath "{cp}"\n-d "{classes.as_posix()}"\n{files}\n')
    subprocess.run([str(RETRY.JAVAC), "@" + str(compile_args)], cwd=work, check=True, timeout=75)
    runtime_args = work / "run.args"
    runtime_args.write_text(f'-Xmx384m\n--class-path "{classes.as_posix()}{os.pathsep}{cp}"\n'
                            + "dev.atmx.replication.smelting.NativeSmeltProbe\n" + "\n".join(args) + "\n")
    command = [str(RETRY.JAVAC.with_name("java.exe")), "@" + str(runtime_args)]
    run = subprocess.run(command, cwd=work, text=True, encoding="utf-8", errors="replace", capture_output=True, timeout=90)
    expected = "PASS native burn, normal result pickup, shift and blocked cursor; exact stock, holder and result custody negatives"
    require(run.returncode == 0 and expected in run.stdout, "Detached native glaze proof failed:\n" + run.stdout + run.stderr)
    return expected, sha(shell.encode())


def compile_catalog(work, paths, assets, previous, new, recipes):
    deps = [RETRY.verified(path.relative_to(ROOT).as_posix(), pin) for path, pin in NATIVE.PINNED.items()
            if not path.name.startswith("atmx-")]
    deps += [RETRY.verified("downloads/ServerFiles-8.6/mods/" + name, pin)
             for name, pin in FURNACE["NATIVE_SHA"].items() if name.startswith("ftb-chunks-")]
    deps += [NATIVE.LIBRARIES / name for name in NATIVE.ADDITIONAL]
    mc = next(p for p in deps if p.name.endswith("-srg.jar"))
    patched = next(p for p in deps if p.name == "neoforge-21.1.266-server.jar")
    fast = RETRY.verified("downloads/ServerFiles-8.6/mods/" + FURNACE["FF"], FURNACE["NATIVE_SHA"][FURNACE["FF"]])
    hooks = FURNACE["native_paths"](patched, fast, paths)
    deps = [*paths.values(), *deps]
    with ZipFile(paths[MOD]) as previous_jar:
        original = {n: previous_jar.read(n) for n in previous_jar.namelist()}
    unchanged = COMPILER["compile_combined"](work / "previous", {"SmeltCatalog": FURNACE["java_table"](previous)}, deps)
    require(unchanged == {CATALOG: original[CATALOG]}, "The inherited eleven-row Furnace catalog did not reproduce")
    rows = previous + new
    modified = COMPILER["compile_combined"](work / "palette", {"SmeltCatalog": FURNACE["java_table"](rows)}, deps)
    published = FURNACE["additional_resources"](rows)
    additions = {k: v for k, v in published.items() if k not in original}
    require(set(modified) == {CATALOG} and len(additions) == len(new) and all("/advancement/" in k for k in additions),
            "Unexpected compiled class or resource change")
    require(original[META].count(b'version="0.1.2"') == 1, "Predecessor metadata differs")
    metadata = original[META].replace(b'version="0.1.2"', b'version="0.1.3"')
    jar = work / ARTIFACT
    RETRY.write(jar, original | modified | additions | {META: metadata})
    fixture, shell = native_fixture(work, jar, patched, mc, assets, deps, recipes, rows)
    return jar.read_bytes(), hooks, fixture, shell


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Unexpected isolated build directory")
    OUT.mkdir(exist_ok=True)
    assets = RETRY.verified(str(FURNACE["ASSETS"]), FURNACE["ASSET_SHA"])
    dyes = RETRY.verified("downloads/ServerFiles-8.6/mods/" + DYENAMICS, DYES_PIN)
    previous, new, recipes = read_palette(assets, dyes)
    with TemporaryDirectory(prefix="glazed-terracotta-", dir=OUT) as folder:
        work = Path(folder)
        palette = {row["output"] for row in new}
        paths, profiles, prices, archive_sources = selected(work, palette)
        script, references = PRIOR["verify_prices"](previous, new, prices)
        source_pairs = ((filename, BytesIO(raw) if isinstance(raw, bytes) else raw)
                        for (filename, _), raw in sorted(archive_sources.items()))
        recovery = take_snapshot(source_pairs, assets, palette)
        jar, hooks, fixture, shell = compile_catalog(work, paths, assets, previous, new, recipes)
    target = OUT / "server-overlay" / OVERLAY
    target.parent.mkdir(parents=True, exist_ok=True)
    record = {"requirements": ["REPL-01", "REPL-02"], "artifact": ARTIFACT, "artifact_sha256": sha(jar),
              "profiles": profiles, "provider_sha256": {DYENAMICS: DYES_PIN, PREVIOUS: PREVIOUS_PIN},
              "replacement_server_overlay_path": target.relative_to(ROOT).as_posix(),
              "replacement_server_overlay_sha256": sha(script), "replaced_server_overlay_sha256": PREVIOUS_OVERLAY,
              "added_rows": new, "reviewed_reference_floors_earth": references, "recovery": recovery,
              "detached_native_fixture": fixture, "native_authority": hooks, "native_fixture_shell_sha256": shell,
              "fixture_mod_item_registrations": "Dyenamics item ID stand-ins in a detached native item registry",
              "source_sha256": {p.name: digest_file(p) for p in sorted(SOURCE.iterdir()) if p.is_file()},
              "minecraft_launched": False}
    for path, value in {OUT / ARTIFACT: jar, target: script,
                        OUT / "verification.json": (json.dumps(record, indent=2) + "\n").encode()}.items():
        PRIOR["OLDER"]["ARCANE"]["freeze"](path, value)
    print(f"{fixture} for {len(recipes)} recipes, including {len(new)} new exact glazed colors.")
    print(record["artifact_sha256"], OUT / ARTIFACT)


if __name__ == "__main__":
    main()
