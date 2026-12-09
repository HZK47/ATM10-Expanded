"""Build the exact two-effect Ars envelope at Goety's native brew output boundary."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import runpy
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = ROOT / "testing/verify-goety-rail-211/goety-arcane-brew-build"
EXPERIMENTS = HERE.parent
AUTHOR = EXPERIMENTS / "claude-wave-magic/goety-arcane-brews"
OLD = runpy.run_path(str(AUTHOR / "build.py"))
HARNESS = OLD["HARNESS"]
invoke = HARNESS["invoke"]
sys.path[:0] = [str(ROOT / "development/tools"), str(EXPERIMENTS / "provider-reference-remaining")]

from audit_packaged_data import native_entries
from build_candidate import compose, load_plan
from build_release import SERVER, encode_json, locked_jars, write_zip, sha256 as file_digest
from record_candidate import read_package

BASE = "integrated-development-candidate-210"
PROFILES = {
    BASE: "804247291d7fa6b862d864710952f1261154968879081ba1865cf2b3cd3de8d8",
    BASE + "-mobility-1": "9c72757881a452956d27975e569261e283ad54d2ef4008f1283a0397da1f6529",
    BASE + "-skyfall-1": "01e30aeb976955a614e1928fe1e9a19aecae6fae5d8ee399f5b8aabc8b07f6df",
    BASE + "-stellar-1": "61eb9356f95cfba78d1e17e1715a39df41e880f8947629cf374925368b38923b",
}
GOETY = OLD["GOETY"].name
ARS = OLD["ARS"].name
PYLONS = "pylons-1.21.1-5.4.2.jar"
OPENLOADER = "OpenLoader-neoforge-1.21.1-21.1.5.jar"
PINS = {**OLD["PINS"], PYLONS: "aa650d4741dfc5506468d6472d30c2a98f91e38c4f5cde259eda471895d02ba7",
        OPENLOADER: "c0becabbb2d45c254e959d3a26a0237dacdfccb7cde85de98c4b863057e842ff"}
MOD = "atmxgoetyarcanebrews"
ART = "atmx-goety-arcane-brew-limits-0.1.0.jar"
TARGET = "com.Polarice3.Goety.common.blocks.entities.BrewCauldronBlockEntity"
MIXIN = MOD + ".mixins.json"
GUIDE = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/goety_arcane_brews.json"
CATEGORY = GUIDE.replace("entries/goety_arcane_brews.json", "categories/native_magic.json")
FILES = (OLD["MCMETA"], OLD["MANA"], OLD["SPELL"], GUIDE)
ARSCODEC = "com.hollingsworth.arsnouveau.setup.registry.ModPotions"
CLIENT_LIBRARY_ROOT = ROOT / "testing/curseforge-profile-store/Install/libraries"
CLIENT_PATCHES = {
    "net/neoforged/neoforge/21.1.266/neoforge-21.1.266-client.jar":
        "374997701b28d3c9374d5dd5fa8bdd96e4143a6786ccba660246b4451a0be23d",
    "net/minecraft/client/1.21.1-20240808.144430/client-1.21.1-20240808.144430-srg.jar":
        "a649bd3ce77f122d0f83ae1b37b4b303e662470f928b9bee5fbc76580805ffd4",
    "net/minecraft/client/1.21.1-20240808.144430/client-1.21.1-20240808.144430-extra.jar":
        "fd02f80f4eec9dfaa1714cb62595d013cbac03d52d19dd0623d1922b999c40b7",
}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(raw):
    return sha256(raw).hexdigest()


def verify_archive_inputs(work):
    receipts, sources = {}, {}
    candidates = None
    peers = set()
    target_text = TARGET.encode(), TARGET.replace(".", "/").encode()
    with ZipFile(SERVER) as original:
        original_sha = file_digest(SERVER)
        for plan, pin in PROFILES.items():
            receipt_raw = (ROOT / f"reference/audits/{plan}.json").read_bytes()
            require(digest(receipt_raw) == pin, f"Candidate receipt changed for {plan}")
            receipt = json.loads(receipt_raw)
            pack = read_package(ROOT / receipt["archive_directory"])
            lock = pack.lock
            require(pack.sums == receipt["archive_sha256"] and digest(pack.lock_bytes) == receipt["shared_lock_sha256"]
                    and lock["version"] == receipt["version"] and original_sha == lock["upstream"]["server_sha256"],
                    f"The exact original and candidate package locks differ for {plan}")
            pins = locked_jars(lock)
            require(all(pins.get(name) == sha for name, sha in PINS.items()) and ART not in pins,
                    f"A selected native provider has changed in {plan}")
            components = lock["development_candidate"]["components"]
            require("field-manual-native-magic" in components and "goety-servant-utility" in components,
                    f"Native Magic book or pinned Goety is missing in {plan}")
            selected = {row["filename"]: row for row in (*lock["additions"], *lock.get("replacements", ())) if row["server"]}
            require(selected[GOETY]["client"], "Goety provider must be selected on both sides")
            with ZipFile(pack.directory / "ATM10-Expanded-Client.zip") as client, \
                    ZipFile(pack.directory / "ATM10-Expanded-Server.zip") as server:
                read = native_entries(server, client, original, pins, selected)
                for archive, prefix in ((server, "overlay/"), (client, "overrides/atm10-expanded/overlay/")):
                    names = {name.casefold() for name in archive.namelist()}
                    require(not any((prefix + name).casefold() in names for name in FILES)
                            and (prefix + CATEGORY).casefold() in names, f"Overlay ownership differs for {plan}")
                    for entry in archive.namelist():
                        if entry.startswith(prefix) and "/recipe/" in entry and entry.endswith(".json"):
                            require(b'"goety:brewing"' not in archive.read(entry),
                                    f"Review competing selected Goety recipe {entry}")
                if not sources:
                    for name in PINS:
                        source = work / name
                        source.write_bytes(read(name))
                        sources[name] = source
                for name in selected:
                    if not name.startswith("atmx-") or (name, pins[name]) in peers:
                        continue
                    peers.add((name, pins[name]))
                    with ZipFile(BytesIO(read(name))) as candidate:
                        for entry in candidate.namelist():
                            if entry.endswith(".class") and "mixin" in entry.lower():
                                raw = candidate.read(entry)
                                require(not any(marker in raw for marker in target_text),
                                        f"Competing selected Goety cauldron mixin {name}!/{entry}")
            receipts[plan] = {"archive_sha256": pack.sums, "lock_sha256": digest(pack.lock_bytes),
                              "native_providers": PINS, "unchanged_provider_count": len(pins)}
            if plan == BASE:
                candidates = lock
            print(f"PASS exact native providers and overlay paths in {plan}", flush=True)
    return sources, receipts, candidates, len(peers)


def method(text, prefix):
    rows = [row for row in re.split(r"(?m)(?=^  (?:public|private|protected|static) )", text)
            if row.startswith("  " + prefix)]
    (body,) = rows
    return body


def native_checks(sources):
    def inspect(jar, target):
        return invoke("javap", "-p", "-c", "-l", "-classpath", sources[jar], target)

    source = inspect(GOETY, TARGET)
    get_brew = method(source, "public net.minecraft.world.item.ItemStack getBrew(")
    names = ("Level.isClientSide", "java/util/ArrayList", "BrewUtils.setCustomEffects", "BrewUtils.getColor")
    require(all(name in get_brew for name in names)
            and get_brew.count("BrewUtils.setCustomEffects:") == get_brew.count("BrewUtils.getColor:") == 1
            and get_brew.index("Level.isClientSide") < get_brew.index("java/util/ArrayList")
            < get_brew.index("BrewUtils.setCustomEffects:") < get_brew.index("BrewUtils.getColor:"),
            "The output step must use one fresh list before serialization and color")
    constructions = re.findall(r'MobEffectInstance\."<init>":\(Lnet/minecraft/core/Holder;([IZ]+)\)V', get_brew)
    require(constructions == ["I", "I", "I", "II", "IIZZZ"]
            and re.search(r"aload_2\s*\n.*aload_3\s*\n.*BrewUtils.setCustomEffects:", get_brew)
            and re.search(r"aload_2\s*\n.*aload_3\s*\n.*BrewUtils.getColor:", get_brew),
            "The native paired effect lists or display flags no longer match")
    put = method(source, "public com.Polarice3.Goety.common.blocks.entities.BrewCauldronBlockEntity$Mode insertItem(")
    require(put.count("putfield      #102") == 3 and all(token in put for token in ("fconst_2", "float 2.5f", "float 3.0f")),
            "Native three amplifier tiers or costs changed")
    config = inspect(GOETY, "com.Polarice3.Goety.config.BrewConfig")
    serializer = inspect(GOETY, "com.Polarice3.Goety.common.crafting.BrewingRecipe$Serializer")
    require("ars_nouveau" not in config.lower() and "mana_regen" not in config.lower()
            and "spell_damage" not in config.lower() and not re.search(r"// String (amplifier|maximumAmplifier)", serializer),
            "Review a newly supported per-effect amplifier control before using this hook")

    native_ars = inspect(ARS, ARSCODEC)
    potion_methods = re.split(r"(?m)(?=^  (?:public|private|protected|static) )", native_ars)
    for name in ("MANA_REGEN_EFFECT", "SPELL_DAMAGE_EFFECT"):
        records = [body for body in potion_methods if "lambda$static" in body.splitlines()[0] and ("Field " + name + ":") in body]
        strong = [row for row in records if re.search(r'sipush +3600\s*\n.*iconst_1\s*\n.*MobEffectInstance\."<init>":\(Lnet/minecraft/core/Holder;II\)V', row)]
        long = [row for row in records if re.search(r'sipush +9600\s*\n.*MobEffectInstance\."<init>":\(Lnet/minecraft/core/Holder;I\)V', row)]
        require(len(strong) == len(long) == 1, f"Exact Ars strong/long effect durations changed for {name}")
    pylon_card = inspect(PYLONS, "net.permutated.pylons.item.PotionFilterCard")
    pylon_config = inspect(PYLONS, "net.permutated.pylons.ConfigManager$ServerConfig")
    require("MobEffectInstance.getAmplifier:" in pylon_card and
            re.search(r"String infusionMaximumPotency\s*\n.*iconst_3", pylon_config),
            "Pylons active effect amplifier or native maximum no longer matches")
    facts = OLD["static_checks"]()
    return facts | {"native_goety_enhancement_levels": [0, 1, 2, 3],
                    "native_goety_potency_cost_multipliers": [2.0, 2.5, 3.0],
                    "native_ars_max_amplifier": 1, "native_ars_strong_ticks": 3600, "native_ars_long_ticks": 9600,
                    "pylon_card_uses_active_amplifier": True, "pylon_native_max_amplifier": 3}


def verify_source_files():
    for path, bill in OLD["BILLS"].items():
        content = (HERE / path).read_bytes()
        require(json.loads(content) == bill and content == (AUTHOR / path).read_bytes(),
                f"The reviewed recipe was altered: {path}")
    require((HERE / OLD["MCMETA"]).read_bytes() == (AUTHOR / OLD["MCMETA"]).read_bytes(), "Pack metadata changed")
    guide = json.loads((HERE / GUIDE).read_bytes())
    require(guide["category"] == "atm10expanded:native_magic" and len(guide["pages"]) == 2,
            "The guide must match the existing Native Magic category")


def run_java_args(work, name, tool, arguments):
    args = work / name
    args.write_text("\n".join(arguments) + "\n", encoding="utf-8")
    return invoke(tool, "@" + str(args), cwd=work)


def compile_and_test(work, sources):
    cp = os.pathsep.join((HARNESS["classpath"](work), sources[GOETY].as_posix()))
    classes = work / "classes"
    classes.mkdir()
    quote = lambda value: f'"{value}"'
    compile_args = ["--release", "21", "-proc:none", "-encoding", "UTF-8", "-classpath", quote(cp),
                    "-d", quote(classes.as_posix())]
    run_java_args(work, "compile.args", "javac", compile_args + [
        quote((HERE / name).as_posix()) for name in ("ArcaneBrewLimits.java", "BrewCauldronOutputMixin.java")])
    production = {p.relative_to(classes).as_posix(): p.read_bytes() for p in classes.rglob("*.class")}
    metadata = (HERE / "neoforge.mods.toml").read_bytes()
    declared = tomllib.loads(metadata.decode())
    expected_versions = {"goety": "[3.2.3]", "ars_nouveau": "[5.13.5]", "minecraft": "[1.21.1]", "neoforge": "[21.1.266]"}
    require({row["modId"]: row["versionRange"] for row in declared["dependencies"][MOD]} == expected_versions and
            all(row["side"] == "BOTH" and row["type"] == "required" for row in declared["dependencies"][MOD]),
            "The adapter requires exact both-side native providers")
    jar = work / ART
    write_zip(jar, production | {MIXIN: (HERE / MIXIN).read_bytes(), "META-INF/neoforge.mods.toml": metadata})
    bytecode = invoke("javap", "-p", "-v", "-classpath", jar, "dev.atmx.goetyarcane.mixin.BrewCauldronOutputMixin")
    require("require=1" in bytecode and "allow=1" in bytecode and "BrewUtils;setCustomEffects(" in bytecode
            and bytecode.index("ArcaneBrewLimits.clamp:") < bytecode.index("Operation.call:"),
            "Compiled Mixin must clamp the exact native output once")
    original_fixture = (AUTHOR / "GoetyArcaneBrewFixture.java").read_bytes()
    require(digest(original_fixture) == "b1c9be001bc0f79a80d5235aa7b3f31c0451b1ec9320c1f1498b775d23b4382a",
            "Original native codec fixture changed")
    data = original_fixture.replace(b"Dist.DEDICATED_SERVER", b"Dist.valueOf(args[3])")
    require(data.count(b"Dist.valueOf(args[3])") == 1, "Exact codec side-selection input changed")
    copied_fixture = work / "GoetyArcaneBrewFixture.java"
    copied_fixture.write_bytes(data)
    control = work / "instant_mana.json"
    with ZipFile(sources[GOETY]) as native:
        control.write_bytes(native.read(OLD["CONTROL"]))
    fixture_cp = os.pathsep.join((jar.as_posix(), cp))
    fixture_classes = work / "fixture"
    fixture_classes.mkdir()
    run_java_args(work, "compile-fixture.args", "javac", compile_args[:5] + [
        "-classpath", quote(fixture_cp), "-d", quote(fixture_classes.as_posix()),
        quote(copied_fixture.as_posix()), quote((HERE / "ArcaneBrewBoundaryFixture.java").as_posix())])
    server_cp = os.pathsep.join((fixture_classes.as_posix(), fixture_cp))
    client_patches = []
    for rel, pin in CLIENT_PATCHES.items():
        path = CLIENT_LIBRARY_ROOT / rel
        require(path.resolve(strict=True) == path and file_digest(path) == pin, f"Installed client library differs: {rel}")
        client_patches.append(path.as_posix())
    common_cp = [name for name in server_cp.split(os.pathsep)
                 if not Path(name).name.startswith("server-1.21.1") and Path(name).name != "neoforge-21.1.266-server.jar"]
    client_cp = os.pathsep.join((*client_patches, *common_cp))
    results = {}
    for side, runtime_cp in (("DEDICATED_SERVER", server_cp), ("CLIENT", client_cp)):
        output = run_java_args(work, f"fixture-{side}.args", "java", [
            "-Xmx256m", "-classpath", quote(runtime_cp), "ArcaneBrewBoundaryFixture",
            quote((HERE / OLD["MANA"]).as_posix()), quote((HERE / OLD["SPELL"]).as_posix()), quote(control.as_posix()), side])
        lines = [line[line.index("PASS"):] for line in output.splitlines() if "PASS " in line]
        require(len(lines) == 2 and OLD["MARKER"] in lines[0] and lines[1].endswith(side), f"Detached {side} checks differ")
        results[side] = lines
    return jar.read_bytes(), results


def publish(path, raw):
    require(path.resolve() == path and path.is_relative_to(OUT), f"Unexpected output path {path}")
    if path.exists():
        require(path.read_bytes() == raw, f"Frozen output differs: {path}")
    else:
        with path.open("xb") as target:
            target.write(raw)


def main():
    require(OUT.resolve() == OUT, "Use the isolated project output")
    OUT.mkdir(exist_ok=True)
    verify_source_files()
    with TemporaryDirectory(prefix="verify-arcane-brew-", dir=OUT) as folder:
        work = Path(folder)
        sources, candidates, old, peers = verify_archive_inputs(work)
        facts = native_checks(sources)
        artifact, detached = compile_and_test(work, sources)
    publish(OUT / ART, artifact)
    candidate = load_plan(BASE)
    component = {
        "depends_on": ["field-manual-native-magic", "goety-servant-utility"],
        "requires": {"ars_nouveau": "5.13.5", "openloader": "21.1.5"},
        "compiled": [{"mod_id": MOD, "version": "0.1.0", "side": "both",
                      "path": (OUT / ART).relative_to(ROOT).as_posix(), "sha256": digest(artifact),
                      "source": HERE.relative_to(ROOT).as_posix()}],
        "overlays": [{"source": (HERE / path).relative_to(ROOT).as_posix(), "destination": path} for path in FILES],
    }
    proposal = {"name": "ATM10 Expanded Goety Arcane Brews", "parent": candidate["parent"],
                "components": {"goety-arcane-brews": component}}
    candidate["components"].update(proposal["components"])
    client, server, lock = compose(candidate, "0.1.0-dev.integrated.210-arcane-brews-static",
                                   sorted(candidate["components"]))
    require(locked_jars(lock) == locked_jars(old) | {ART: digest(artifact)}
            and old.get("server_overlay_sha256") == lock.get("server_overlay_sha256"), "An unrelated provider changed")
    changed = {path for path, data in lock["overlay_sha256"].items() if data != old["overlay_sha256"].get(path)}
    require(changed == {*FILES, "mods/" + ART} and old["overlay_sha256"].keys() <= lock["overlay_sha256"].keys(),
            "Normal packager changed an unrelated overlay")
    for path, raw in {**{p: (HERE / p).read_bytes() for p in FILES}, "mods/" + ART: artifact}.items():
        require(client["overrides/atm10-expanded/overlay/" + path] == server["overlay/" + path] == raw,
                f"Prepared client and server do not agree on {path}")
    plan_raw = encode_json(proposal)
    publish(OUT / "proposed-plan.json", plan_raw)
    result = {
        "status": "STATIC_VERIFICATION_PASSED", "selection": "UNSELECTED", "runtime": "NOT RUN",
        "requirements": ["MAGIC-01", "ALCH-01"], "artifact": ART, "sha256": digest(artifact),
        "proposal_sha256": digest(plan_raw), "baseline_profiles": candidates, "reviewed_project_companions": peers,
        "native": facts, "detached": detached, "client_library_sha256": CLIENT_PATCHES,
        "configuration_and_unrelated_assets": "unchanged",
        "scope": "One shared Goety output hook, two exact recipe rows, and one Field Manual entry.",
        "source_sha256": {name: digest((HERE / name).read_bytes()) for name in (
            "build.py", "ArcaneBrewBoundaryFixture.java", "ArcaneBrewLimits.java", "BrewCauldronOutputMixin.java",
            "neoforge.mods.toml", MIXIN, "README.md", *FILES)},
    }
    raw = encode_json(result)
    publish(OUT / "verification.json", raw)
    for side, evidence in detached.items():
        print(side, *evidence, sep="\n")
    print(f"{digest(artifact)}  {ART}")
    print(f"{digest(plan_raw)}  proposed-plan.json")
    print(f"{digest(raw)}  verification.json")


if __name__ == "__main__":
    main()
