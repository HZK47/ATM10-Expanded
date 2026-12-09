"""Rebuild the exact 47-row paid Furnace against the four selected Integrated.208 pairs."""
from contextlib import ExitStack
from io import BytesIO
import json
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

import recovery_bounds as recovery

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
CLAUDE = run_path(str(SOURCE.parent / "claude-wave-replication/furnace-completion/build.py"))
FURNACE, RETRY, NATIVE, COMPILER, GLAZED, AUDIT, require, sha = (
    CLAUDE[name] for name in ("FURNACE", "RETRY", "NATIVE", "COMPILER", "GLAZED", "AUDIT", "require", "sha")
)
MOD, OVERLAY, META, CATALOG = (CLAUDE[name] for name in ("MOD", "OVERLAY", "META", "CATALOG"))
PREVIOUS = "atmx-furnace-replication-discovery-0.1.5.jar"
PREVIOUS_SHA = "610ead9f97afc55bcd423b6341a91c8dcc6be561ac4ac3b61a3aca6d6d281fdb"
OLD_SCRIPT = CLAUDE["PREVIOUS_OVERLAY"]
OUTPUT = "atmx-furnace-replication-discovery-0.1.6.jar"
OUT = ROOT / "testing/replication-furnace-integrated208-compat-build"
RELEASE = "0.1.0-dev.integrated.208"
CLIENT, SERVER = "ATM10-Expanded-Client.zip", "ATM10-Expanded-Server.zip"
PROFILES = {
    "": ("8e40c31328ecf122f716b9b447d44152d03f1bfe4896c914c905d1a57d5ec783",
         "d630a077b852898b9469152df37831efc21ed7cc890d5cb4daa8e17b00e4c814",
         "13bdb233d2f53770f86f4c722ce1a789e893798c177275a26eba00e1993b71f7"),
    "-mobility.1": ("808661fa4363450d14ee5beaf56e3f5e742235a8eeafc113b0bc59b2566c6db2",
                    "46fdca52eb8d4a79c8ee4ae7998577e653e42e01459af6abd0a953f0fe9910ca",
                    "4287bcba6d76e343c01d15c061883b484c010a5ac49abbea57789f417eddf3ee"),
    "-skyfall.1": ("caecf6686c21bfc18b2db884438f04b427d5704367e9f8b13d3bd5d5912da72a",
                   "db7e73a4edda65c8c2e7b28d0a5f455c78a1de5eb194f6b75e9cbaab6783f4f9",
                   "8e845f47f17f4bf6237745db1ecc55fdd4e2f5d4c08c59aca03ebd814a5bfb24"),
    "-stellar.1": ("2a60107b0172be53b15d94bed54cca435b7f9d75b99979b7a0bbb3b69d4b8b4b",
                    "c4d5d1f154713bc8fbbc62603db96d2670938014d9a3779a02ca4b6e4b407174",
                    "9f0035800a5a129582064a7bad4abe02728b7d3e5d6f4086ac18395f38a00edf"),
}
EXACT = FURNACE["SELECTED"] | {
    "atmxreplicationmining": ("0.1.13", "35435581b63e0e329cff6e13a886a86439d512e6b3e03d037ce62c3328a65913"),
    "atmxlocalreplication": ("0.1.19.4", "fd883d99a4c46836b18a1c3179ffbda08e4a04277f8536447366a349bda923cc"),
    "atmxreplicationstonecutting": ("0.1.2.2", "e50af23799d2991019d0c2508cd734850fe2a4499982c81d94e29df122672e4d"),
    MOD: ("0.1.5", PREVIOUS_SHA),
}
CLAUDE_ARTIFACT = "8abf9bd9ae56ade8e870f83d858b69489c2e6d776e4d0cc188a0a9143329a26b"
CLAUDE_RECEIPT = "3c5d2a2326a9a4dc46a7991d795b1f3a74fb0cb0287320eb492c25846f74c631"


def selected(stack, suffix, expected, work):
    version = RELEASE + suffix
    profile = AUDIT.open_profile(version)
    stack.callback(profile.server.close)
    client_sha, server_sha, lock_sha = expected
    lock_bytes = profile.server.read("release-lock.json")
    require(profile.archive_sha256 == {CLIENT: client_sha, SERVER: server_sha} and sha(lock_bytes) == lock_sha,
            "Independent .208 profile lock differs: " + version)
    with ZipFile(ROOT / "testing/packaged-candidates" / version / CLIENT) as client:
        require(client.read("overrides/atm10-expanded/release-lock.json") == lock_bytes,
                "Integrated client/server lock mismatch: " + version)
    rows = {row["mod_id"]: row for row in AUDIT.selected_rows(profile.lock)}
    installed = {Path(row["path"]).name: row["sha256"] for row in profile.lock["baseline_server_jars"]}
    installed |= {row["filename"]: row["sha256"] for row in rows.values()}
    pins = {**FURNACE["NATIVE_SHA"], CLAUDE["DYENAMICS"]: CLAUDE["DYES_PIN"], **recovery.PINS}
    require(all(installed.get(name) == pin for name, pin in pins.items()), "Native provider drift: " + version)
    require(rows[MOD]["filename"] == PREVIOUS and not rows[MOD]["client"]
            and sha(profile.server.read("overlay/" + OVERLAY)) == OLD_SCRIPT, "Furnace predecessor changed")
    paths = {}
    for mod, (release, pin) in EXACT.items():
        row = rows[mod]
        require(row["release_version"] == release and row["sha256"] == pin, "Selected mod differs: " + mod)
        if not suffix:
            raw = CLAUDE["provider_bytes"](profile, row)
            require(sha(raw) == pin, "Native authority bytes differ: " + mod)
            paths[mod] = work / row["filename"]
            paths[mod].write_bytes(raw)

    sources, unavailable = AUDIT.provider_sources(profile)
    scripts = {}
    for name in sorted(profile.server.namelist()):
        if "/server_scripts/" in name and name.endswith(".js"):
            raw = profile.server.read(name)
            if AUDIT.MATTER.encode() in raw or AUDIT.DENY.encode() in raw:
                scripts[name.removeprefix("overlay/")] = raw
    require(OVERLAY in scripts, "Existing server overlay missing")
    loaded = AUDIT.mod_ids(sources)
    observed = AUDIT.run_scripts(scripts, loaded, work, "before" + suffix)
    config = profile.server.read("overlay/config/replication/replication.toml")
    prices, problems = AUDIT.price_table(observed, config)
    require(not problems, "Existing price violations: " + str(problems))
    return profile, paths, dict(sources), unavailable, installed, scripts, loaded, config, prices


def reverse_dependencies(sources, inspected):
    for filename, data in sources.items():
        if filename in inspected:
            continue
        inspected.add(filename)
        with ZipFile(BytesIO(data) if isinstance(data, bytes) else data) as jar:
            for member in (META, "META-INF/mods.toml"):
                if member not in jar.namelist():
                    continue
                raw = jar.read(member)
                if MOD.encode() not in raw:
                    continue
                doc = tomllib.loads(raw.decode("utf-8-sig"))
                for owner, edges in doc.get("dependencies", {}).items():
                    require(not any(edge.get("modId") == MOD for edge in edges),
                            "Reverse Furnace dependency requires a coordinated retarget: " + filename + ":" + owner)


def build_catalog(work, paths, assets, inherited, additions, recipes):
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
    with ZipFile(paths[MOD]) as original_jar:
        original = {name: original_jar.read(name) for name in original_jar.namelist()}
    rebuilt = COMPILER["compile_combined"](work / "exact-208", {"SmeltCatalog": FURNACE["java_table"](inherited)}, deps)
    require(rebuilt == {CATALOG: original[CATALOG]}, "Selected 45-row catalog changed")

    claude_jar = RETRY.verified(str(CLAUDE["OUT"] / CLAUDE["ARTIFACT"]), CLAUDE_ARTIFACT)
    RETRY.verified(str(CLAUDE["OUT"] / "verification.json"), CLAUDE_RECEIPT)
    authored_rows = inherited + [row | {"earth": {recovery.CRACKED: 64, recovery.SPONGE: 44}[row["output"]]} for row in additions]
    rebuilt = COMPILER["compile_combined"](work / "exact-author", {"SmeltCatalog": FURNACE["java_table"](authored_rows)}, deps)
    with ZipFile(claude_jar) as author:
        require(rebuilt == {CATALOG: author.read(CATALOG)}, "Claude's exact compiled catalog failed reproduction")
        resources = {n: author.read(n) for n in author.namelist() if n not in original}
    require(len(resources) == 2 and all(n.startswith("data/atmxreplication/advancement/furnace/v1/") for n in resources),
            "Unexpected resource additions")
    require(original[META].count(b'version="0.1.5"') == 1, "Selected predecessor metadata differs")

    rows = inherited + additions
    modified = COMPILER["compile_combined"](work / "completed", {"SmeltCatalog": FURNACE["java_table"](rows)}, deps)
    require(set(modified) == {CATALOG}, "Unexpected new compiled classes")
    final = original | modified | resources | {META: original[META].replace(b'version="0.1.5"', b'version="0.1.6"')}
    jar = work / OUTPUT
    RETRY.write(jar, final)
    with ZipFile(jar) as sealed:
        require(sealed.testzip() is None and {n: sealed.read(n) for n in sealed.namelist()} == final, "Resealed native JAR differs")
    fixture, shell = GLAZED["native_fixture"](work, jar, patched, mc, assets, deps, recipes, rows)
    import subprocess
    code = subprocess.check_output([str(RETRY.JAVAC.with_name("javap.exe")), "-p", "-c", "-classpath", str(patched),
                                    "net.minecraft.world.level.block.entity.AbstractFurnaceBlockEntity"], text=True, timeout=60)
    require(code.index("Field net/minecraft/world/level/block/Blocks.WET_SPONGE") < code.index("Field net/minecraft/world/item/Items.WATER_BUCKET")
            < code.index("ItemStack.shrink:", code.index("Field net/minecraft/world/item/Items.WATER_BUCKET")),
            "Native wet sponge bucket fill no longer observes the one-item burn")
    return jar.read_bytes(), {n: sha(b) for n, b in final.items() if original.get(n) != b}, hooks, fixture, shell


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    assets = RETRY.verified(str(FURNACE["ASSETS"]), FURNACE["ASSET_SHA"])
    dyes = RETRY.verified("downloads/ServerFiles-8.6/mods/" + CLAUDE["DYENAMICS"], CLAUDE["DYES_PIN"])
    inherited, additions, recipes, premium = CLAUDE["read_rows"](assets, dyes)
    require(sha(FURNACE["overlay"](inherited)) == OLD_SCRIPT, "Selected inherited script differs")
    profiles, inspected = {}, set()
    base_recovery, compiled_paths = None, None
    with TemporaryDirectory(prefix="replication-furnace-208-", dir=OUT) as directory, ExitStack() as stack:
        work = Path(directory)
        for suffix, pins in PROFILES.items():
            profile, paths, sources, unavailable, installed, scripts, loaded, config, before = selected(stack, suffix, pins, work)
            reverse_dependencies(sources, inspected)
            bounds = recovery.proof(profile, sources, installed, before, assets, require)
            require(base_recovery is None or bounds == base_recovery, "Recovery differs by selected profile")
            base_recovery = bounds
            if not suffix:
                compiled_paths = paths
            proposed = {recovery.CRACKED: bounds["nether_bricks_earth"] + premium,
                        recovery.SPONGE: max(bounds["wet_sponge_earth"] + premium, bounds["sponge_recovery_max_earth"])}
            require(proposed == {recovery.CRACKED: 64, recovery.SPONGE: 72}, "Paid conservation floors changed")
            for row in additions:
                require(row["output"] not in before, "New item already has a selected quote")
                row["earth"] = proposed[row["output"]]
            for row in inherited:
                require(before[row["output"]]["matter"] == {"replication:earth": row["earth"]}, "Inherited quote differs")
            resources = profile.lock["overlay_sha256"] | profile.lock["server_overlay_sha256"]
            require(not any(n.endswith(("/recipe/cracked_nether_bricks.json", "/recipe/sponge.json"))
                            for n in resources), "A profile overrides a selected native Furnace recipe")
            script = FURNACE["overlay"](inherited + additions)
            scripts[OVERLAY] = script
            observed = AUDIT.run_scripts(scripts, loaded, work, "after" + suffix)
            after, problems = AUDIT.price_table(observed, config)
            delta = {item: value for item, value in after.items() if before.get(item) != value}
            require(not problems and set(delta) == set(proposed) and set(before) <= set(after),
                    "Unexpected price difference: " + str(problems) + " " + str(delta))
            for item, earth in proposed.items():
                require(after[item] == {"matter": {"replication:earth": earth},
                                        "key": "atm10expanded:production_price/" + item.split(":")[1],
                                        "source": OVERLAY}, "Native canonical paid key differs: " + item)
            profiles[profile.version] = {"client_sha256": pins[0], "server_sha256": pins[1], "lock_sha256": pins[2],
                                         "paid_quotes_before": len(before), "paid_quotes_after": len(after),
                                         "unavailable_publisher_jars_in_reverse_scan": sorted(unavailable)}
        jar, changed, hooks, fixture, shell = build_catalog(work, compiled_paths, assets, inherited, additions, recipes)

    record = {
        "requirements": ["REPL-01", "REPL-02"], "mod_id": MOD, "side": "server", "version": "0.1.6",
        "artifact": OUTPUT, "artifact_sha256": sha(jar), "minecraft_launched": False,
        "replaces": {"filename": PREVIOUS, "sha256": PREVIOUS_SHA, "server_overlay_sha256": OLD_SCRIPT},
        "claude_audited_inputs": {"jar_sha256": CLAUDE_ARTIFACT, "receipt_sha256": CLAUDE_RECEIPT},
        "profiles": profiles, "selected_dependencies": EXACT, "added_rows": additions, "recovery": base_recovery,
        "server_overlay_path": OVERLAY, "server_overlay_sha256": sha(script), "changed_jar_members": changed,
        "declared_reverse_edges": [], "unique_available_jars_scanned_for_reverse_edges": len(inspected),
        "detached_native_fixture": fixture, "native_authority": hooks, "native_fixture_shell_sha256": shell,
        "source_sha256": {p.name: sha(p.read_bytes()) for p in sorted(SOURCE.iterdir()) if p.is_file()},
    }
    for relative, content in ((OUTPUT, jar), ("server-overlay/" + OVERLAY, script),
                              ("verification.json", (json.dumps(record, sort_keys=True, indent=2) + "\n").encode())):
        target = OUT / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            require(target.read_bytes() == content, "Existing verified artifact differs: " + str(target))
        else:
            target.write_bytes(content)
        print(sha(content), target.relative_to(ROOT).as_posix())
    print(f"{fixture} for {len(recipes)} recipes")


if __name__ == "__main__":
    main()
