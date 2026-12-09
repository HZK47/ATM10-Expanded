"""Stage and verify the two exact Lead and Silver Arc Furnace plate recoveries."""
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent
EXPERIMENTS = SOURCE.parent
ARC = run_path(str(EXPERIMENTS / "res02-arc-plate-reclaim/verify.py"))
CAL = run_path(str(EXPERIMENTS / "calorite-arc-slag/build.py"))
IO = CAL["BASE"]
ROOT = ARC["ROOT"]
OUT = ROOT / "testing/res02-arc-lead-silver-reclaim-build"
BASE = ARC["BASE"]
ATO, IE, MI, PM, RAIL = (ARC[key] for key in ("ATO", "IE", "MI", "PM", "RAIL"))
CREATE = CAL["CREATE"]
AU = "almostunified-neoforge-1.21.1-1.4.2.jar"
EMBERS = "embers-reignited-1.21.1-1.5.9.jar"
NC = "NuclearCraft-1.21.1-1.3.14.jar"
TFMG = ARC["TFMG"]
PROVIDERS = {name: ARC["PROVIDERS"][name] for name in (ATO, IE, MI, PM, RAIL)} | {
    CREATE: CAL["PROVIDERS"][CREATE],
    AU: "65202adf4dccf7b3033537e539e23eccc541c6a15ad88d87fa1c5a09ceb3359f",
    EMBERS: "65b07f81563a6bc3c6435d3296bc4b0ab96d6a739b3a3dceb384e2d281e82685",
    NC: "d8ba2eb634f87179341c7183f7dfac75d463d84d5ca7c0189e9d600cc72d1a2f",
    TFMG: ARC["PROVIDERS"][TFMG],
}
GRADES = {"lead": 200, "silver": 100}
PLATE_MEMBERS = {
    grade: {f"{namespace}:{grade}_plate" for namespace in
            ("alltheores", "embers", "modern_industrialization", "nuclearcraft", "railcraft")}
            | {f"immersiveengineering:plate_{grade}"}
    for grade in GRADES
}
PLATE_MEMBERS["lead"].add("tfmg:lead_sheet")
PREFIX = "data/alltheores/recipe/arcfurnace/"
ORIGINALS = {
    PREFIX + "lead/from_plate.json": "381694a131914f9f73f06fe6d3d9d44a5b16fc3a325279eb8cecfc5c733deb25",
    PREFIX + "silver/from_plate.json": "9808a2094089b7bf7d77b69673f52f1ed1f4d6f13cdeb999d611e3074b12f0ad",
}
TAG_PATHS = {f"data/c/tags/item/plates/{grade}.json": grade for grade in GRADES}
LOCK_PINS = {
    "": "3b70c3e6aa445e9bf36bae5021a4a062ae75b8eab17bdefa379e1869f5cccd90",
    "-mobility-1": "35897888f3ea84a9bfb1543a44928445647593a4227e2c787c8433d82590bdf3",
    "-skyfall-1": "6187ecb54204e43627c1850a75dc3e6e0db4ff587871c6c43210008f014d85f6",
    "-stellar-1": "20f3cdb7813c33fb717283a115e4cf4832903ef7bbf6e929c795796be7198588",
}
RECYCLING = "data/immersiveengineering/recipe/arc_recycling_list.json"
ARTIFACT = "atmx-arc-lead-silver-reclaim-0.1.0.zip"
FIXTURE_PASS = "PASS native Arc Furnace fixed 1:1 Lead and Silver, malformed stock and wrong grades refused"
require, digest, read = (ARC[key] for key in ("require", "digest", "read"))


def check_archive_resources(archive):
    for member in archive.namelist():
        require(not member.endswith(tuple(ORIGINALS) + tuple(TAG_PATHS)),
                "Competing overlay or original archive resource: " + member)
        if "/server_scripts/" in member and member.endswith(".js"):
            body = archive.read(member)
            require(all(f"alltheores:arcfurnace/{grade}/from_plate".encode() not in body for grade in GRADES),
                    "An existing script names the exact recovery ID: " + member)


def read_jars(server, original, lock, indexed):
    records = {row["path"].removeprefix("mods/"): row["path"] for row in lock["baseline_server_jars"]}
    rows = {row["filename"]: row for row in (*lock["additions"], *lock.get("replacements", ())) if row["server"]}
    selected = IO["locked_jars"](lock)
    for name, pin in selected.items():
        if (name, pin) in indexed:
            continue
        if name in records:
            with ZipFile(BytesIO(original.read(records[name]))) as jar:
                inspect_jar(jar, name, pin, indexed)
        else:
            row = rows[name]
            member = "overlay/mods/" + name
            if member in server.namelist():
                payload = server.read(member)
                require(sha256(payload).hexdigest() == pin, "Embedded provider differs: " + name)
                with ZipFile(BytesIO(payload)) as jar:
                    inspect_jar(jar, name, pin, indexed)
            else:
                cache = ROOT / row.get("workspace_artifact",
                                       "downloads/candidates/" + row.get("cache_filename", name))
                require(cache.resolve(strict=True) == cache and cache.is_relative_to(ROOT),
                        "Missing exact approved provider: " + name)
                require(digest(cache) == pin, "Cached provider differs: " + name)
                with ZipFile(cache) as jar:
                    inspect_jar(jar, name, pin, indexed)
    return selected


def inspect_jar(jar, name, pin, indexed):
    names = set(jar.namelist())
    members = {}
    for path in names & (set(ORIGINALS) | TAG_PATHS.keys()):
        raw = jar.read(path)
        item = json.loads(raw)
        if path in ORIGINALS:
            require(name == ATO and sha256(raw).hexdigest() == ORIGINALS[path],
                    "Unexpected same-ID recipe owner or original changed: " + name)
        else:
            require(set(item) == {"values"} and all(isinstance(entry, str) and not entry.startswith("#")
                    for entry in item["values"]), "Mutable or nested plate tag: " + name)
        members[path] = item
    for path in names:
        if ("/recipe/" not in path or not path.endswith(".json")
                or not ("/arcfurnace/" in path or "/arc_furnace/" in path) or path in ORIGINALS):
            continue
        recipe = read(jar, path)
        ingredient = recipe.get("input", {}) if recipe.get("type") == "immersiveengineering:arc_furnace" else {}
        if isinstance(ingredient, dict):
            ingredient = ingredient.get("basePredicate", ingredient)
            require(ingredient.get("tag") not in {f"c:plates/{grade}" for grade in GRADES}
                    and ingredient.get("item") not in set.union(*PLATE_MEMBERS.values()),
                    "Another native Arc recipe takes an admitted ordinary plate: " + path)
    indexed[name, pin] = members


def verify_pairs():
    results, indexed = {}, {}
    reference_tags = None
    with ZipFile(BASE) as original:
        require(read(original, "kubejs/" + RECYCLING) == {"replace": True, "values": []},
                "Inherited pack no longer disables the generic Arc recycling generator")
        check_archive_resources(original)
        base_hash = digest(BASE)
        for variant, lock_pin in LOCK_PINS.items():
            receipt = json.loads((ROOT / f"reference/audits/integrated-development-candidate-205{variant}.json").read_bytes())
            pair = ROOT / receipt["archive_directory"]
            require(pair.resolve() == pair and pair.parent == ROOT / "testing/packaged-candidates"
                    and pair.name == receipt["version"], "Expected exact source archive pair")
            require(all(digest(pair / filename) == pin for filename, pin in receipt["archive_sha256"].items()),
                    "Integrated.205 package differs")
            with ZipFile(pair / "ATM10-Expanded-Server.zip") as server, ZipFile(pair / "ATM10-Expanded-Client.zip") as client:
                raw = server.read("release-lock.json")
                require(sha256(raw).hexdigest() == lock_pin == receipt["shared_lock_sha256"]
                        and client.read("overrides/atm10-expanded/release-lock.json") == raw,
                        "Client and server predecessor locks differ")
                lock = json.loads(raw)
                require((lock["version"], lock["minecraft"], lock["neoforge"], lock["upstream"]["server_sha256"])
                        == (receipt["version"], "1.21.1", "21.1.266", base_hash), "Unexpected exact game and original tuple")
                for archive in (server, client):
                    check_archive_resources(archive)
                    require(not any(member.endswith(RECYCLING) for member in archive.namelist()),
                            "A selected overlay changes the Arc recycling generator")
                selected = read_jars(server, original, lock, indexed)
                require(PROVIDERS.items() <= selected.items(), "A selected provider changed")
                tags = defaultdict(set)
                for name, pin in selected.items():
                    for path, content in indexed[name, pin].items():
                        if path in TAG_PATHS:
                            tags[TAG_PATHS[path]].update(content["values"])
                require(tags == PLATE_MEMBERS, "Exact ordinary plate suppliers changed")
                require(reference_tags is None or tags == reference_tags, "Selected plate suppliers vary by profile")
                reference_tags = tags
                results[receipt["version"]] = {"lock_sha256": lock_pin, "archive_sha256": receipt["archive_sha256"],
                                               "server_jars": len(selected)}
                print("PASS", receipt["version"], len(selected), "selected providers and exact recipe ownership", flush=True)
    return results, {grade: sorted(items) for grade, items in reference_tags.items()}


def inspect_materials(payload):
    inputs = {name: (ROOT / "downloads/candidates" if name in (EMBERS, NC, TFMG) else CAL["BASE_MODS"]) / name
              for name in PROVIDERS}
    native_members = {}

    def member(jar, namespace, recipe):
        path = f"data/{namespace}/recipe/{recipe}.json"
        with ZipFile(inputs[jar]) as source:
            raw = source.read(path)
        native_members[f"{jar}!{path}"] = sha256(raw).hexdigest()
        return json.loads(raw)

    for name, pin in PROVIDERS.items():
        IO["check"](inputs[name], pin)
    with ZipFile(BASE) as original:
        config = read(original, "config/almostunified/duplicates.json")
        require(config["default_duplicate_rules"]["rules"]["energy"] == "HigherRule", "Original energy selection rule differs")
    for grade, ticks in GRADES.items():
        ingot, plate = (f"c:{form}/{grade}" for form in ("ingots", "plates"))
        old = member(ATO, "alltheores", f"arcfurnace/{grade}/from_plate")
        require(old == {"neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "immersiveengineering"}],
                        "type": "immersiveengineering:arc_furnace", "additives": [[]], "energy": 51200,
                        "input": {"tag": plate}, "results": [{"item": f"alltheores:{grade}_ingot"}], "time": 100},
                "Original native recovery changed")
        require(json.loads(payload[f"kubejs/{PREFIX}{grade}/from_plate.json"]) == old | {"additives": []},
                "Only the unused additive placeholder may change")
        ato_press = member(ATO, "alltheores", f"metalpress/{grade}/plate")
        ie_press = member(IE, "immersiveengineering", f"metalpress/plate_{grade}")
        create_press = member(CREATE, "create", f"pressing/compat/immersiveengineering/plate_{grade}")
        rail = member(RAIL, "railcraft", f"rolling/{grade}_plate")
        require((ato_press["input"], ato_press["result"], ato_press["energy"])
                == ({"tag": ingot}, {"item": f"alltheores:{grade}_plate"}, 51200)
                and (ie_press["input"], ie_press["result"], ie_press["energy"]) == ({"tag": ingot}, {"tag": plate}, 2400)
                and ato_press["mold"] == ie_press["mold"] == "immersiveengineering:mold_plate"
                and create_press["ingredients"] == [{"tag": ingot}]
                and create_press["results"] == [{"id": f"immersiveengineering:plate_{grade}"}]
                and rail["key"] == {"a": {"tag": ingot}}
                and sum(row.count("a") for row in rail["pattern"]) == rail["result"]["count"] == 4,
                "Different forward plate quantities")
        compressor = member(MI, "modern_industrialization", f"materials/{grade}/compressor/main")
        double = member(MI, "modern_industrialization", f"materials/{grade}/compressor/double_ingot")
        pack = member(MI, "modern_industrialization", f"materials/{grade}/packer/double_ingot")
        pressurizer = member(NC, "nuclearcraft", f"pressurizer/{grade}")
        embers_press = member(EMBERS, "embers", f"create/pressing/{grade}_plate")
        embers_stamp = member(EMBERS, "embers", f"stamping/plates/{grade}")
        require(compressor["item_inputs"] == [{"tag": ingot, "amount": 1}]
                and compressor["item_outputs"] == [{"item": f"modern_industrialization:{grade}_plate", "amount": 1}]
                and double["item_inputs"] == [{"item": f"modern_industrialization:{grade}_double_ingot", "amount": 1}]
                and double["item_outputs"] == [{"item": f"modern_industrialization:{grade}_plate", "amount": 2}]
                and pack["item_inputs"][0] == {"tag": ingot, "amount": 2}
                and pack["item_outputs"] == double["item_inputs"]
                and pressurizer["item_inputs"] == [{"tag": ingot, "count": 1}]
                and pressurizer["item_outputs"] == [{"tag": plate}]
                and embers_press["ingredients"] == [{"tag": ingot}]
                and embers_press["results"] == [{"id": f"embers:{grade}_plate"}]
                and embers_stamp["fluid"] == {"tag": f"c:molten_{grade}", "amount": 90}
                and embers_stamp["output"] == {"tag": plate}, "Different third-party plate supplier floor")
        for form, item_tag in (("ingots", ingot), ("plates", plate)):
            embers_melt = member(EMBERS, "embers", f"melting/{form}/{grade}")
            require(embers_melt["input"] == {"tag": item_tag}
                    and embers_melt["output"] == {"tag": f"c:molten_{grade}", "amount": 90},
                    "Different Embers material floor")
            molten = member(PM, "productivemetalworks", f"melting/{form}/{grade}")
            cast = member(PM, "productivemetalworks", f"casting/{form}/alltheores/{grade}")
            require(molten["ingredient"] == {"tag": item_tag}
                    and molten["result"] == [{"amount": 90, "id": f"productivemetalworks:molten_{grade}"}]
                    and cast["fluid"] == {"amount": 90, "tag": f"c:molten_{grade}"}
                    and cast["result"] == {"id": f"alltheores:{grade}_{form.removesuffix('s')}", "count": 1},
                    f"Inconsistent same-grade remelt/cast for {grade} {form}")
        macerate = member(MI, "modern_industrialization", f"materials/{grade}/macerator/plate")
        require(macerate["item_inputs"] == [{"tag": plate, "amount": 1}]
                and macerate["item_outputs"] == [{"item": f"modern_industrialization:{grade}_dust", "amount": 1}]
                and (macerate["eu"], macerate["duration"]) == (2, ticks), "Different native dry dust alternative")
    tfmg = member(TFMG, "tfmg", "pressing/lead_ingot")
    require(tfmg["ingredients"] == [{"tag": "c:ingots/lead"}]
            and tfmg["results"] == [{"id": "tfmg:lead_sheet"}], "Different TFMG Lead Sheet bill")
    return native_members


def native(work, tags):
    ie = CAL["BASE_MODS"] / IE
    with ZipFile(ie) as provider:
        codecs = []
        for name, pin in CAL["EMBEDDED"].items():
            raw = provider.read("META-INF/jarjar/" + name)
            require(sha256(raw).hexdigest() == pin, "Bundled native codec changed")
            path = work / name
            path.write_bytes(raw)
            codecs.append(path.as_posix())
    plan = {}
    with ZipFile(CAL["BASE_MODS"] / ATO) as provider:
        for grade, items in tags.items():
            member = PREFIX + grade + "/from_plate.json"
            plan[grade] = {"members": items, "stock": read(provider, member),
                           "fixed": json.loads((SOURCE / "kubejs" / member).read_bytes())}
    data = work / "fixture.json"
    data.write_text(json.dumps(plan), encoding="utf-8")
    cp = os.pathsep.join((IO["classpath"](work), ie.as_posix(), *codecs))
    args = work / "fixture.args"
    args.write_text(f'-Xmx256m\n--class-path "{cp}"\n"{(SOURCE / "NativePlateRecoveryFixture.java").as_posix()}"\n'
                    f'"{data.as_posix()}"\n', encoding="utf-8")
    output = IO["invoke"]("java", "@" + str(args), cwd=work)
    require(output.strip().splitlines()[-1] == FIXTURE_PASS, output)
    print(FIXTURE_PASS, flush=True)


def main():
    require(OUT.resolve() == OUT and OUT.is_relative_to(ROOT / "testing"), "Use the scoped build directory")
    payload = {f"kubejs/{path}": (SOURCE / "kubejs" / path).read_bytes() for path in ORIGINALS}
    profiles, tags = verify_pairs()
    members = inspect_materials(payload)
    ARC["native_admission"]()
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUT, prefix="arc-native-") as temporary:
        work = Path(temporary)
        native(work, tags)
        artifact = work / ARTIFACT
        IO["write_zip"](artifact, payload)
        raw = artifact.read_bytes()
    for relative, contents in payload.items():
        path = OUT / "overlay" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        IO["publish"](path, contents)
    IO["publish"](OUT / ARTIFACT, raw)
    result = {"requirement": "RES-02", "profiles": profiles, "provider_sha256": PROVIDERS,
              "native_member_sha256": members, "selected_plate_members": tags,
              "artifact": ARTIFACT, "artifact_sha256": sha256(raw).hexdigest(),
              "overlay_sha256": {name: sha256(contents).hexdigest() for name, contents in payload.items()},
              "native_fixture": FIXTURE_PASS, "minecraft_launched": False,
              "source_sha256": {path.relative_to(SOURCE).as_posix(): digest(path)
                                for path in sorted(SOURCE.rglob("*")) if path.is_file()}}
    IO["publish"](OUT / "verification-full.json", (json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(result["artifact_sha256"], flush=True)


if __name__ == "__main__":
    main()
