"""Build the paired shared relic-floor repair and audit exact Integrated.209 consumers."""

from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "testing/defense-residual-integrated209-build"
EXPERIMENTS = HERE.parent
OLD_LANE = EXPERIMENTS / "claude-wave-defense/reliquified-attributed-residual"
OLD_BUILD = runpy.run_path(str(OLD_LANE / "build.py"))
SINKING = OLD_BUILD["SINKING"]
BASE, ARCANE, REFERENCE = (OLD_BUILD[key] for key in ("BASE", "ARCANE", "REFERENCE"))
sys.path[:0] = [str(ROOT / "development/tools"), str(EXPERIMENTS / "provider-reference-remaining"),
                str(EXPERIMENTS / "colony-paid-delivery/stone-bricks-v017/integrated48-compat"),
                str(EXPERIMENTS / "colony-oak-ack-integrated207-compat")]

from artifacts import definitions, verify_abi
from audit_candidate_archives import maven_range_matches
from audit_packaged_data import native_entries
from build_candidate import compose, load_plan
from build_release import SERVER, encode_json, locked_jars, write_zip, sha256 as file_digest
from record_candidate import payload, read_package

PLAN = "integrated-development-candidate-209"
PROFILES = {
    PLAN: "0f217dbf151ca05a25ef975ad52da69d72eba30bfe78b7bde54dda1019826c51",
    PLAN + "-mobility-1": "4c1d35161b7e473f476b67212cc88f1682c5455fb63c76b77efe845fa63d753a",
    PLAN + "-skyfall-1": "1bb6502bfa5b45dd20278ff29fdea6dfcda4b5adda86788427e48853d05cc8ee",
    PLAN + "-stellar-1": "bbfb6ddf84606f63d3c883cffe27bc7cc1dce5c76f7b6fc9d2ff34ae21497f85",
}
CH = "charm-of-sinking-residual"
RELIC = "reliquified-attributed-residual"
CH_ID, REL_ID = "atmxsinkingguard", "atmxrelicresidual"
VERSION = "0.1.1"
CH_OLD, REL_OLD = SINKING["ARTIFACT"], OLD_BUILD["ARTIFACT"]
CH_NEW = CH_OLD.replace("0.1.0", VERSION)
REL_NEW = REL_OLD.replace("0.1.0", VERSION)
CH_PIN = "82e9007d0485f672e435a52f464ba7dcc9b5368ecfb94b5a28e4b1ad2233921e"
REL_PIN = "b5e355c26921a2bed8362e68c83cbb78fb0e9bbc1b7a493cd09cbcf7017fd5f9"
PINS = {**SINKING["PINS"], CH_OLD: CH_PIN}
META = "META-INF/neoforge.mods.toml"
LANG = SINKING["LANG"]
CH_TARGET = SINKING["CHARM"] + "$CommonEvents"
REL_TARGETS = tuple(OLD_BUILD["TARGETS"].values())
HELPER = "dev/atmx/sinkingguard/SinkingResistance.class"
CH_HOOK = "dev/atmx/sinkingguard/mixin/CharmDepthMixin.class"
REL_HOOK = "dev/atmx/relicresidual/RelicResidualHook.class"
RETIRED_MATH = "dev/atmx/relicresidual/AttributedResidual.class"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def checked(path, pin):
    require(path.resolve(strict=True) == path and path.is_relative_to(ROOT), f"Linked or outside input: {path}")
    raw = path.read_bytes()
    require(digest(raw) == pin, f"Pinned input differs: {path.name}")
    return raw


def inspect_jar(raw, filename, depth=0):
    require(depth < 6, f"Unexpected nested depth: {filename}")
    rows, hook_targets, language = [], [], []
    with ZipFile(BytesIO(raw)) as jar:
        names = set(jar.namelist())
        if LANG in names:
            language.append(filename)
        for info in sorted(jar.namelist()):
            if info.endswith(".class") and "mixin" in info.lower():
                code = jar.read(info)
                for target in (*REL_TARGETS, CH_TARGET):
                    if target.encode() in code or target.replace(".", "/").encode() in code:
                        hook_targets.append((filename, info, target))
        meta = next((name for name in (META, "META-INF/mods.toml") if name in names), None)
        if meta:
            spec = tomllib.loads(jar.read(meta).decode("utf-8-sig"))
            owners = [item["modId"] for item in spec.get("mods", [])]
            deps = spec.get("dependencies", {})
            if isinstance(deps, list):
                if any(row.get("modId") in (CH_ID, REL_ID) for row in deps):
                    require(len(owners) == 1, f"Ambiguous legacy competitor in {filename}")
                deps = {owner: deps for owner in owners}
            for owner, declared in deps.items():
                for row in declared:
                    if row["modId"] in (CH_ID, REL_ID):
                        rows.append((filename, owner, row["modId"], row.get("versionRange", ""),
                                     row.get("type", "required"), row.get("side", "BOTH")))
        nested = "META-INF/jarjar/metadata.json"
        if nested in names:
            for row in json.loads(jar.read(nested))["jars"]:
                path = row["path"]
                nested_data = inspect_jar(jar.read(path), filename + "!/" + path, depth + 1)
                for target, found in zip((rows, hook_targets, language), nested_data, strict=True):
                    target.extend(found)
    return rows, hook_targets, language


def package_evidence(work):
    raw_providers, records, cache, consumers = {}, {}, {}, {}
    old_lock, previous = None, None
    require(file_digest(SERVER) == ARCANE["EXPECTED_SERVER"], "Original server archive changed")
    with ZipFile(SERVER) as original:
        for plan, pin in PROFILES.items():
            receipt = json.loads(checked(ROOT / f"reference/audits/{plan}.json", pin))
            package = read_package(ROOT / receipt["archive_directory"])
            require(package.sums == receipt["archive_sha256"]
                    and digest(package.lock_bytes) == receipt["shared_lock_sha256"]
                    and package.lock["version"] == receipt["version"], f"Exact package lock differs for {plan}")
            inherited = locked_jars(package.lock)
            require(all(inherited.get(name) == expected for name, expected in PINS.items())
                    and not {CH_NEW, REL_OLD, REL_NEW}.intersection(inherited), f"Defense provider mismatch for {plan}")
            rows = (*package.lock["additions"], *package.lock.get("replacements", ()))
            selected = {row["filename"]: row for row in rows if row["server"]}
            client_only = {row["filename"]: row for row in rows if row["client"] and not row["server"]}
            require(selected[CH_OLD]["client"] and selected[CH_OLD]["server"], "The selected Charm must be shared")
            comps = load_plan(plan)["components"]
            if previous is None:
                previous, old_lock = comps[CH], package.lock
                require(previous["compiled"][0]["sha256"] == CH_PIN, "Companion ownership changed")
            else:
                require(comps[CH] == previous, f"Charm ownership differs for {plan}")
            reverse, competing_hooks, language_owners = [], [], []
            with ZipFile(package.directory / "ATM10-Expanded-Server.zip") as server, \
                    ZipFile(package.directory / "ATM10-Expanded-Client.zip") as client:
                require(not any(n.endswith(LANG) for jar in (server, client) for n in jar.namelist()),
                        "Candidate overlay already owns the Reliquified locale path")
                read = native_entries(server, client, original, inherited, selected)
                if not raw_providers:
                    for name in PINS:
                        raw = read(name)
                        raw_providers[name] = work / name
                        raw_providers[name].write_bytes(raw)
                for name in sorted(inherited.keys() | client_only.keys()):
                    checksum = inherited[name] if name in inherited else client_only[name]["sha256"]
                    key = name, checksum
                    if key not in cache:
                        if name in inherited:
                            raw = read(name)
                        elif client_only[name].get("bundled"):
                            raw = client.read(f"overrides/atm10-expanded/overlay/mods/{name}")
                        else:
                            raw, _ = payload(client_only[name], client, server)
                        require(digest(raw) == checksum, f"Selected bytes changed: {name}")
                        cache[key] = inspect_jar(raw, name)
                        if name.startswith("atmx-") and name != CH_OLD:
                            consumers[name] = raw
                    declared, hooks, locales = cache[key]
                    reverse.extend(declared)
                    competing_hooks.extend(hooks)
                    language_owners.extend(locales)
            known = [(CH_OLD, CH_HOOK, CH_TARGET)]
            require(competing_hooks == known, f"Unexpected new relic hook authority for {plan}: {competing_hooks}")
            require(sorted(language_owners) == sorted([SINKING["RA"], CH_OLD]), f"Other locale owner in {plan}: {language_owners}")
            pairs = sorted({(constraint, VERSION) for _, _, _, constraint, _, _ in reverse if constraint and constraint != "*"})
            matches = maven_range_matches(pairs)
            for jar, mod, target, constraint, kind, side in reverse:
                accepts = not constraint or constraint == "*" or matches[(constraint, VERSION)]
                require(accepts == (kind != "incompatible"),
                        f"Unsettled {kind}/{side} dependency from {jar}/{mod} to {target} {constraint}")
            records[plan] = {
                "sums": package.sums,
                "shared_lock_sha256": digest(package.lock_bytes),
                "candidate_receipt_sha256": pin,
                "jars_checked": len(inherited) + len(client_only),
                "reverse_pins": reverse,
                "locale_owners": language_owners,
            }
            print(f"PASS exact defense providers and reverse pins for {plan}", flush=True)
    return raw_providers, records, consumers, previous, old_lock


def new_manifest(raw, mod_id, add_dependency=False):
    old = tomllib.loads(raw.decode())
    line = b'version="0.1.0"'
    require(raw.count(line) == 1, f"Unexpected prior version in {mod_id}")
    revised = raw.replace(line, f'version="{VERSION}"'.encode())
    expected = deepcopy(old)
    expected["mods"][0]["version"] = VERSION
    if add_dependency:
        revised += (f'\n[[dependencies.{mod_id}]]\nmodId="{CH_ID}"\ntype="required"\n'
                    f'versionRange="[{VERSION}]"\nordering="AFTER"\nside="BOTH"\n').encode()
        expected["dependencies"][mod_id].append(
            {"modId": CH_ID, "type": "required", "versionRange": f"[{VERSION}]", "ordering": "AFTER", "side": "BOTH"}
        )
    require(tomllib.loads(revised.decode()) == expected, f"Manifest edits unexpectedly expand scope for {mod_id}")
    return revised


def read_entries(raw):
    with ZipFile(BytesIO(raw)) as archive:
        return {entry.filename: archive.read(entry) for entry in archive.infolist() if not entry.is_dir()}


def check_replaced(before, after, added=(), removed=(), replaced=()):
    require(after.keys() - before.keys() == set(added) and before.keys() - after.keys() == set(removed),
            "Unexpected JAR resource added or removed")
    require({name for name in before.keys() & after.keys() if before[name] != after[name]} == set(replaced),
            "Unexpected JAR resource bytes changed")


def compile_successors(work, files):
    native = BASE["classpath"](work)
    old = SINKING["REFERENCE_BUILD"]["TIMEOUT"]["TABLET"]["OLD"]
    extras = work / old["MIXIN_EXTRAS"]
    with ZipFile(next(item for item in native if item.name == "neoforge-21.1.266-universal.jar")) as neo:
        extra_data = neo.read("META-INF/jarjar/" + extras.name)
    require(digest(extra_data) == old["MIXIN_EXTRAS_SHA"], "Exact MixinExtras bytes changed")
    extras.write_bytes(extra_data)
    compile_cp = (*native, extras, *(files[key] for key in (SINKING["RA"], SINKING["RELICS"], SINKING["CURIOS"], SINKING["ARTIFACTS"])))
    ch_classes = BASE["compile_sources"](work, (*compile_cp, files[CH_OLD]),
                                        [HERE / "CharmDepthMixin.java", HERE / "SinkingResistance.java"])
    ch_old = files[CH_OLD].read_bytes()
    before_ch = read_entries(ch_old)
    after_ch = before_ch | {name: (ch_classes / name).read_bytes() for name in (HELPER, CH_HOOK)}
    after_ch[META] = new_manifest(before_ch[META], CH_ID)
    edits = json.loads((HERE / "relic_lang.json").read_bytes())
    lang = json.loads(before_ch[LANG])
    with ZipFile(files[SINKING["RA"]]) as ra:
        publisher_text = json.loads(ra.read(LANG))
    require(set(edits) <= publisher_text.keys() and len(edits) == 5, "One of the exact native tooltip keys changed")
    after_ch[LANG] = encode_json(lang | edits)
    check_replaced(before_ch, after_ch, replaced=(HELPER, CH_HOOK, META, LANG))
    ch_jar = work / CH_NEW
    write_zip(ch_jar, after_ch)
    rel_work = work / "relic"
    rel_work.mkdir()
    rel_classes = BASE["compile_sources"](rel_work, (*compile_cp, ch_jar), [HERE / "RelicResidualHook.java"])
    prior = ROOT / "testing/claude-wave-defense/reliquified-attributed-residual-build" / REL_OLD
    before_relic = read_entries(checked(prior, REL_PIN))
    after_relic = before_relic | {REL_HOOK: (rel_classes / REL_HOOK).read_bytes()}
    del after_relic[RETIRED_MATH]
    after_relic[META] = new_manifest(before_relic[META], REL_ID, add_dependency=True)
    check_replaced(before_relic, after_relic, removed=(RETIRED_MATH,), replaced=(REL_HOOK, META))
    rel_jar = work / REL_NEW
    write_zip(rel_jar, after_relic)

    javap = REFERENCE["javap"]
    ch_hook = javap(str(ch_jar), "dev.atmx.sinkingguard.mixin.CharmDepthMixin", flags=("-p", "-v"))
    rl_hook = javap(str(rel_jar), "dev.atmx.relicresidual.RelicResidualHook", flags=("-p", "-c"))
    require(ch_hook.count("require=1") == ch_hook.count("allow=1") == 2 and "LivingIncomingDamageEvent.isCanceled" in ch_hook,
            "Charm hooks or cancellation check changed")
    signature = "SinkingResistance.representable:(DFF)D"
    require(signature in rl_hook and signature in ch_hook
            and "LivingIncomingDamageEvent.getOriginalAmount" in rl_hook and "getOriginalAmount" in ch_hook,
            "Both adapters must invoke the exact same three-argument original-hit floor")
    markers = ["DamageTypeTags.IS_FALL", "DamageTypes.WITHER", "DamageTypes.IN_FIRE", "DamageTypes.ON_FIRE",
               "DamageTypes.LAVA", "DamageTypes.HOT_FLOOR", "DamageTypes.CAMPFIRE",
               "DamageSource.getEntity", "DamageSource.getDirectEntity", "projectile/Projectile", "DamageTypeTags.IS_PROJECTILE"]
    offsets = [rl_hook.find(marker) for marker in markers]
    require(all(offset >= 0 for offset in offsets) and offsets == sorted(set(offsets)) and "isCanceled" in rl_hook,
            "Direct tagged projectile fallback or environmental exclusions changed")
    java = BASE["JAVA"]
    proof = subprocess.run([str(java), "-Xmx128m", "-cp", str(ch_jar), str(HERE / "SharedFloorFixture.java")],
                           cwd=work, capture_output=True, encoding="utf-8", check=True, timeout=40)
    require(proof.stdout.startswith("PASS "), f"Detached fixture produced no passing result: {proof.stdout}")
    return ch_jar.read_bytes(), rel_jar.read_bytes(), proof.stdout.strip()


def publish(path, raw):
    require(path.resolve() == path and path.is_relative_to(OUT), f"Unexpected output path {path}")
    if path.exists():
        require(path.read_bytes() == raw, f"Frozen artifact changed: {path.name}")
        return
    with path.open("xb") as output:
        output.write(raw)


def pinned_definition(raw, filename, mod_id):
    return {"mod_id": mod_id, "version": VERSION, "side": "both",
            "path": (OUT / filename).relative_to(ROOT).as_posix(), "sha256": digest(raw),
            "source": HERE.relative_to(ROOT).as_posix()}


def main():
    require(OUT.resolve() == OUT, "Use an isolated project directory")
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="paired-relic-proof-", dir=OUT) as scratch:
        work = Path(scratch)
        files, profiles, consumers, before, old_lock = package_evidence(work)
        native = {"sinking": SINKING["native_evidence"](files), "other_relics": OLD_BUILD["native_evidence"](files)}
        new_ch, new_relic, fixture = compile_successors(work, files)
        abi = verify_abi([files[CH_OLD].read_bytes()], [new_ch], consumers)
        require("dev/atmx/sinkingguard/SinkingResistance" in definitions((new_ch,)), "Shared helper bytes absent")
    publish(OUT / CH_NEW, new_ch)
    publish(OUT / REL_NEW, new_relic)

    after = deepcopy(before)
    after["compiled"][0].update(pinned_definition(new_ch, CH_NEW, CH_ID))
    new_component = {
        "depends_on": [CH],
        "requires": {"relics": "0.12.11", "reliquified_artifacts": "1.0.9"},
        "compiled": [pinned_definition(new_relic, REL_NEW, REL_ID)],
    }
    proposal = {"status": "UNSELECTED", "new_component": {RELIC: new_component},
                "component_replacements": {CH: {"previous_sha256": digest(encode_json(before)), "definition": after}}}
    base = load_plan(PLAN)
    base["components"].update({CH: after, RELIC: new_component})
    client, server, new_lock = compose(base, "0.1.0-dev.integrated.209-relic-static", sorted(base["components"]))
    original = locked_jars(old_lock)
    patched = locked_jars(new_lock)
    require(set(original) - patched.keys() == {CH_OLD} and set(patched) - original.keys() == {CH_NEW, REL_NEW}
            and all(original[k] == patched[k] for k in original.keys() & patched.keys()),
            "Normal composition altered an unrelated JAR")
    for name, payload in ((CH_NEW, new_ch), (REL_NEW, new_relic)):
        path = "overlay/mods/" + name
        require(client["overrides/atm10-expanded/" + path] == server[path] == payload,
                f"Both normal packager sides must have the exact companion {name}")
    raw = encode_json(proposal)
    publish(OUT / "component-proposal.json", raw)
    result = {
        "status": "STATIC_COMPATIBILITY_PASSED", "selection": "UNSELECTED", "runtime": "NOT RUN",
        "requirements": ["COMBAT-03", "GEAR-02"], "profiles": profiles, "native": native, "abi": abi,
        "fixture": fixture, "prior_artifact_sha256": {CH_OLD: CH_PIN, REL_OLD: REL_PIN},
        "successor_artifact_sha256": {CH_NEW: digest(new_ch), REL_NEW: digest(new_relic)},
        "proposal_sha256": digest(raw), "base_compose": "PASS both sides, exact old removal and two additions",
    }
    verification = encode_json(result)
    publish(OUT / "verification.json", verification)
    print(fixture)
    print(f"{digest(raw)}  component-proposal.json")
    print(f"{digest(verification)}  verification.json")


if __name__ == "__main__":
    main()
