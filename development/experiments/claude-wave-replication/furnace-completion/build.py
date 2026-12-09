"""Complete the paid native Furnace family with Cracked Nether Bricks and Sponge (REPL-01, REPL-02).

Successor of the glazed terracotta Furnace catalog 0.1.3 selected in Integrated.205. The builder:

1. reproduces the inherited 45-row compiled catalog and price overlay byte for byte;
2. adds the two exact vanilla Furnace rows from catalog.json, each priced at its already selected
   substrate quote plus the established eight-Earth finished-form premium;
3. runs the complete selected price-script set with the new overlay in the pinned KubeJS Rhino engine;
4. runs the existing detached native Furnace fixture over all 47 recipes.

It writes only to testing/claude-wave-replication/furnace-completion-build and launches no Minecraft.
"""
from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
LANE = SOURCE.parent
ROOT = SOURCE.parents[3]
GLAZED_DIR = ROOT / "development/experiments/replication-glazed-terracotta"
sys.path.insert(0, str(GLAZED_DIR))
sys.path.insert(0, str(LANE))
import conservation_audit as AUDIT  # noqa: E402  (lane-local module, run as a script)

GLAZED = run_path(str(GLAZED_DIR / "build.py"))
FURNACE, RETRY, NATIVE, COMPILER = (GLAZED[name] for name in ("FURNACE", "RETRY", "NATIVE", "COMPILER"))
MOD, OVERLAY, META, CATALOG = (GLAZED[name] for name in ("MOD", "OVERLAY", "META", "CATALOG"))
DYENAMICS, DYES_PIN = GLAZED["DYENAMICS"], GLAZED["DYES_PIN"]

OUT = ROOT / "testing/claude-wave-replication/furnace-completion-build"
PREVIOUS = "atmx-furnace-replication-discovery-0.1.3.jar"
PREVIOUS_PIN = "0621baddf2426529456adfbf12197cc4b9424a18989d39be49cf93cbd93acdce"
PREVIOUS_OVERLAY = "91893b2dfb2e079b5bfd35a2f3dfff370ac6e5d4c806ebcc35b34a552277f3b8"
PREVIOUS_VERSION, VERSION = b'version="0.1.3"', b'version="0.1.4"'
ARTIFACT = "atmx-furnace-replication-discovery-0.1.4.jar"
SELECTED_PRICES = 90


def require(ok, message):
    if not ok:
        raise SystemExit("FAIL " + message)


def sha(raw: bytes) -> str:
    return sha256(raw).hexdigest()


def read_rows(assets, dyes):
    """Inherited 45 rows (11 masonry + 34 glazes) and the two reviewed additions with their native bytes."""
    previous, palette, recipes = GLAZED["read_palette"](assets, dyes)
    inherited = previous + palette
    require(len(inherited) == 45, "The inherited Furnace catalog no longer has 45 rows")
    reviewed = json.loads((SOURCE / "catalog.json").read_bytes())
    require(reviewed["schema"] == 1 and reviewed["premium_earth"] == 8, "Unexpected reviewed catalog schema")
    additions = []
    with ZipFile(assets) as native:
        for row in reviewed["rows"]:
            output, (substrate,) = row["output"], row["inputs"]
            require(row["recipe"] == output and output.startswith("minecraft:") and output not in recipes,
                    "Expected a new exact vanilla recipe named after its output: " + output)
            raw = native.read("data/minecraft/recipe/" + output.split(":", 1)[1] + ".json")
            recipe = json.loads(raw)
            require(recipe["type"] == "minecraft:smelting" and recipe["ingredient"] == {"item": substrate}
                    and recipe["result"] == {"id": output} and recipe["cookingtime"] == 200,
                    "Native one-to-one Furnace bill changed: " + output)
            recipes[output] = raw
            additions.append({"recipe": output, "output": output, "inputs": [substrate], "recipe_sha256": sha(raw),
                              "candidate_reference_floors": [{"item": substrate, "count": 1}]})
    leaves = [row["output"].split(":", 1)[1] for row in inherited + additions]
    require(len(leaves) == len(set(leaves)), "A canonical paid key or advancement would collide")
    return inherited, additions, recipes, reviewed["premium_earth"]


def provider_bytes(profile, row):
    member = "overlay/mods/" + row["filename"]
    if member in profile.server.namelist():
        return profile.server.read(member)
    for path in (ROOT / "downloads/candidates").rglob(row["filename"]):
        return path.read_bytes()
    return (ROOT / "downloads/ServerFiles-8.6/mods" / row["filename"]).read_bytes()


def selected(work, additions):
    """Check the four Integrated.205 profiles and return native authorities, profiles and the selected prices."""
    names = {row["output"].split(":", 1)[1] for row in additions}
    wanted = {mod: pin for mod, (_, pin) in FURNACE["SELECTED"].items()} | {MOD: PREVIOUS_PIN}
    deps, profiles, shared = {}, {}, None
    for version in AUDIT.PROFILES:
        profile = AUDIT.open_profile(version)
        folder = ROOT / "testing/packaged-candidates" / version
        with ZipFile(folder / "ATM10-Expanded-Client.zip") as client:
            require(client.read("overrides/atm10-expanded/release-lock.json") == profile.server.read("release-lock.json"),
                    "Client and server locks differ: " + version)
        lock = profile.lock
        baseline = {Path(row["path"]).name: row["sha256"] for row in lock["baseline_server_jars"]}
        rows = {row["mod_id"]: row for row in AUDIT.selected_rows(lock)}
        installed = baseline | {row["filename"]: row["sha256"] for row in rows.values()}
        require(installed.get(DYENAMICS) == DYES_PIN
                and all(installed.get(name) == pin for name, pin in FURNACE["NATIVE_SHA"].items()),
                "Selected native Furnace authority differs: " + version)
        require(sha(profile.server.read("overlay/" + OVERLAY)) == PREVIOUS_OVERLAY, "Missing exact .205 Furnace overlay")
        resources = lock["overlay_sha256"] | lock["server_overlay_sha256"]
        require(not any(path.endswith(f"/recipe/{name}.json") for path in resources for name in names),
                "A selected data pack replaces a proposed native Furnace recipe")
        require(rows[MOD]["filename"] == PREVIOUS and not rows[MOD]["client"], "Unexpected predecessor placement")
        for mod, pin in wanted.items():
            require(rows[mod]["sha256"] == pin, "Selected native authority changed: " + mod)
            if mod not in deps:
                data = provider_bytes(profile, rows[mod])
                require(sha(data) == pin, "Provider bytes differ: " + mod)
                deps[mod] = work / rows[mod]["filename"]
                deps[mod].write_bytes(data)
        sources, _ = AUDIT.provider_sources(profile)
        loaded = AUDIT.mod_ids(sources)
        observed = AUDIT.capture_prices(profile, loaded, work)
        prices, problems = AUDIT.price_table(observed, profile.server.read("overlay/config/replication/replication.toml"))
        require(not problems and len(prices) == SELECTED_PRICES, "Selected price table differs: " + version)
        require(not any(row["output"] in prices for row in additions), "A proposed output is already priced")
        require(shared is None or prices == shared, "Selected profiles price items differently")
        shared = prices
        profiles[version] = {"archive_sha256": profile.archive_sha256, "shared_lock_sha256": sha(profile.server.read("release-lock.json"))}
        last = (profile, loaded)
    return deps, profiles, shared, last


def price_rows(inherited, additions, prices, premium):
    """Assign each addition its selected substrate quote plus the finished-form premium."""
    references = {}
    for row in additions:
        (floor,) = row["candidate_reference_floors"]
        matter = prices[floor["item"]]["matter"]
        require(list(matter) == ["replication:earth"], "Substrate is not a plain Earth quote: " + floor["item"])
        references[row["output"]] = matter["replication:earth"] * floor["count"]
        row["earth"] = references[row["output"]] + premium
    for row in inherited:
        require(prices[row["output"]]["matter"] == {"replication:earth": row["earth"]}, "Inherited quote changed: " + row["output"])
    return references


def verify_overlay(inherited, additions, last, work):
    """Reproduce the selected overlay, then price the full selected script set with the new overlay in Rhino."""
    require(sha(FURNACE["overlay"](inherited)) == PREVIOUS_OVERLAY, "The inherited 45-row overlay did not reproduce")
    script = FURNACE["overlay"](inherited + additions)
    profile, loaded = last
    scripts = {}
    for name in sorted(profile.server.namelist()):
        if "/server_scripts/" in name and name.endswith(".js"):
            raw = profile.server.read(name)
            if AUDIT.MATTER.encode() in raw or AUDIT.DENY.encode() in raw:
                scripts[name.removeprefix("overlay/")] = raw
    require(OVERLAY in scripts, "Selected overlay path changed")
    scripts[OVERLAY] = script
    observed = AUDIT.run_scripts(scripts, loaded, work, "furnace-completion")
    prices, problems = AUDIT.price_table(observed, profile.server.read("overlay/config/replication/replication.toml"))
    require(not problems and len(prices) == SELECTED_PRICES + len(additions), "New price table violations: " + str(problems))
    for row in inherited + additions:
        require(prices[row["output"]]["matter"] == {"replication:earth": row["earth"]}
                and prices[row["output"]]["source"] == OVERLAY, "Unexpected new Furnace quote: " + row["output"])
    return script, len(prices)


def compile_catalog(work, paths, assets, inherited, additions, recipes):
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
        original = {name: previous_jar.read(name) for name in previous_jar.namelist()}
    unchanged = COMPILER["compile_combined"](work / "previous", {"SmeltCatalog": FURNACE["java_table"](inherited)}, deps)
    require(unchanged == {CATALOG: original[CATALOG]}, "The inherited 45-row Furnace catalog did not reproduce")
    rows = inherited + additions
    modified = COMPILER["compile_combined"](work / "completion", {"SmeltCatalog": FURNACE["java_table"](rows)}, deps)
    added = {k: v for k, v in FURNACE["additional_resources"](rows).items() if k not in original}
    require(set(modified) == {CATALOG} and len(added) == len(additions) and all("/advancement/" in k for k in added),
            "Unexpected compiled class or resource change")
    require(original[META].count(PREVIOUS_VERSION) == 1, "Predecessor metadata differs")
    jar = work / ARTIFACT
    RETRY.write(jar, original | modified | added | {META: original[META].replace(PREVIOUS_VERSION, VERSION)})
    fixture, shell = GLAZED["native_fixture"](work, jar, patched, mc, assets, deps, recipes, rows)
    return jar.read_bytes(), hooks, fixture, shell, sorted(added)


def main():
    require(OUT.resolve().is_relative_to(ROOT / "testing/claude-wave-replication"), "Unexpected build directory")
    OUT.mkdir(parents=True, exist_ok=True)
    assets = RETRY.verified(str(FURNACE["ASSETS"]), FURNACE["ASSET_SHA"])
    dyes = RETRY.verified("downloads/ServerFiles-8.6/mods/" + DYENAMICS, DYES_PIN)
    inherited, additions, recipes, premium = read_rows(assets, dyes)
    with TemporaryDirectory(prefix="furnace-completion-", dir=OUT) as folder:
        work = Path(folder)
        paths, profiles, prices, last = selected(work, additions)
        references = price_rows(inherited, additions, prices, premium)
        script, priced = verify_overlay(inherited, additions, last, work)
        jar, hooks, fixture, shell, advancements = compile_catalog(work, paths, assets, inherited, additions, recipes)
    target = OUT / "server-overlay" / OVERLAY
    target.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "requirements": ["REPL-01", "REPL-02"], "artifact": ARTIFACT, "artifact_sha256": sha(jar),
        "replaces": {"artifact": PREVIOUS, "sha256": PREVIOUS_PIN, "server_overlay_sha256": PREVIOUS_OVERLAY},
        "profiles": profiles, "server_overlay_path": OVERLAY, "server_overlay_sha256": sha(script),
        "added_rows": additions, "substrate_reference_earth": references, "premium_earth": premium,
        "advancements_added": advancements, "selected_prices_after": priced,
        "detached_native_fixture": fixture, "native_authority": hooks, "native_fixture_shell_sha256": shell,
        "source_sha256": {p.name: sha(p.read_bytes()) for p in sorted(SOURCE.iterdir()) if p.is_file()},
        "minecraft_launched": False,
    }
    (OUT / ARTIFACT).write_bytes(jar)
    target.write_bytes(script)
    (OUT / "verification.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(f"{fixture} for {len(recipes)} recipes; {priced} selected paid prices with the new overlay.")
    print(record["artifact_sha256"], OUT / ARTIFACT)
    print(record["server_overlay_sha256"], target)


if __name__ == "__main__":
    main()
