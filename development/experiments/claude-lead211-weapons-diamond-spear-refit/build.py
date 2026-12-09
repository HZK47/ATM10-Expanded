"""Verify and package the paid Iron-to-Diamond Spear refit against the exact Integrated.211 pairs.

Static and detached only: no Minecraft launch. Every input is pinned by SHA-256 and the script fails on
any mismatch. Run from the workspace root:

    py -3.13 -B development/experiments/claude-lead211-weapons-diamond-spear-refit/build.py
"""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = Path(__file__).resolve().parent
COMPONENT = SOURCE.name
VERSION = "0.1.0-dev.integrated.211"
ARTIFACT = "atmx-iron-spear-refit-0.1.0.zip"

# Exact Integrated.211 pairs (testing/packaged-candidates/<version>/SHA256SUMS.txt).
PAIRS = {
    VERSION: ("34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba",
              "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb"),
    VERSION + "-mobility.1": ("1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d",
                              "563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138"),
    VERSION + "-skyfall.1": ("75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b",
                             "0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5"),
    VERSION + "-stellar.1": ("d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab",
                             "c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43"),
}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
PARENT_SERVER = "releases/staging/0.1.0-preview.20/ATM10-Expanded-Server.zip"

UPSTREAM = ("downloads/ServerFiles-8.6.zip", "394e4b385e9e255eb031b2b9777235fea712360f8fe20965f1a85c754963c894")
IE_JAR = "mods/ImmersiveEngineering-1.21.1-12.4.2-194.jar"
BASELINE = {
    IE_JAR: "45942985a4a4aebf265b8e22a0c54a96208637471f36f2532ff5d4911322debc",
    "mods/OpenLoader-neoforge-1.21.1-21.1.5.jar": "c0becabbb2d45c254e959d3a26a0237dacdfccb7cde85de98c4b863057e842ff",
    "mods/Patchouli-1.21.1-93-NEOFORGE.jar": "959af52ed6640c316c3a8469203420be4aeea11ad6603890ba83bf48f5d9f993",
}
# Backported Spears is a publisher addition inherited from the preview.20 parent, cached by build_candidate.py.
SPEARS = ("downloads/candidates/spear-backport-neoforge-1.8.1-1.21.1.jar",
          "10dddc3060b15b2e5fdb7a068cb6b16b7e3a054573fc04f41722505af3438002")
SPEARS_NATIVE = {
    "data/minecraft/recipe/iron_spear.json": "0636f592e380d0235f47d284234f1a763d2600266e3f43095d3f988a57442870",
    "data/minecraft/recipe/diamond_spear.json": "4275f61ce10e392d5548afcfc91272f2855a16b5008d2f19a2115dcbe5b768d0",
    "data/minecraft/recipe/netherite_spear_smithing.json": "58a4474c69ba9f25a8105fd8b36c647d33d3cbd96935efd8ab074daa9da80797",
    "data/minecraft/tags/item/spears.json": "132375d7a368f002db194cd41e27599754246243f35e896d77c11ba2536a0294",
    "data/minecraft/tags/item/enchantable/lunge.json": "5eb9954a1916934292690bde39d8c3ce487f7e078d781add95bcdb654e2f112b",
    "data/minecraft/tags/item/enchantable/melee_weapon.json": "922d540f4a3e1e0dad0710ed3e47bc018020a88efc489fff16e1fd1e0b0a8a8b",
    "com/notunanancyowen/spears/neoforge/SpearsNeoForge.class": "0823f40245bac0df26dd5b3aeb16f967666024bf80d4dee697fb2c1872e01f40",
    "com/notunanancyowen/spears/Spears.class": "9614dc6048d13972f7b5aa50e47ee27e734ccae811d740a7ecb7d432f955b4b1",
}
IE_RECIPES = "data/immersiveengineering/recipe/"
IE_NATIVE = {
    IE_RECIPES + "crafting/component_steel.json": "773872d9a21de5229db7b01583516a0626f5f754d895f5689c6f36db1178b0f4",
    IE_RECIPES + "blueprint/component_steel.json": "990dcc98423fe5777c1a19cf6d669ca80d2d254ac01cc9d3adbbec8f12365782",
    IE_RECIPES + "crafting/plate_steel_hammering.json": "b8fe9c91f4b55a142adfaced417de9918b3ecc8e6303617d7c6b11e81879dce1",
}
JAVAP = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/javap.exe")

PACK = "config/openloader/packs/atmx_spear_refit"
RECIPE = PACK + "/data/atmx_spear_refit/recipe/refit_iron_spear.json"
RECIPE_ID = "atmx_spear_refit:refit_iron_spear"
NAMESPACE = "atmx_spear_refit"
MANUAL = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
GUIDE = MANUAL + "entries/iron_spear_refit.json"
OVERLAY = (PACK + "/pack.mcmeta", RECIPE, GUIDE)
# The integrated Sai refit uses the same template and addition; its recipe was decoded by the native codec.
SAI_REFIT = "config/openloader/packs/atmx_simply_sai_refit/data/atmx_sai_refit/recipe/refit_iron_sai.json"
IRON, DIAMOND = "minecraft:iron_spear", "minecraft:diamond_spear"
STEEL = "immersiveengineering:component_steel"
WATCHED = (IRON.encode(), DIAMOND.encode(), NAMESPACE.encode())
# Known Integrated.211 overlays that name a spear without changing the Iron or Diamond Spear recipes:
# the spear-compat Diamond-to-Electrum upgrade (a downstream consumer) and two Plague Field Manual entries.
KNOWN_SPEAR_MENTIONS = {
    "config/openloader/packs/atmx_spear_compat/data/oreganized/recipe/electrum_spear.json":
        "29baa0277189b8d1ab738eda037453ff5b5632b77865141afe57d7d960dbc4ce",
    MANUAL + "entries/plague_spear_charge.json": "da798ddd365ade36ec314ebbeab554f6e206ff9fb27c17d4a3af8c1497241168",
    MANUAL + "entries/plague_spear_jab.json": "a04ab7ba2445357a9b1e86f87a876a36df28d05d71289ce7f30f911329b99a61",
}


def digest(raw):
    return sha256(raw).hexdigest()


def require(condition, description):
    if not condition:
        raise SystemExit("FAIL " + description)


def pin_file(path, expected):
    hasher = sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            hasher.update(block)
    require(hasher.hexdigest() == expected, f"pinned SHA-256 of {path}")
    return path


def expected_recipe():
    return {"neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": mod}
                                    for mod in ("spears", "immersiveengineering")],
            "type": "minecraft:smithing_transform", "template": {"item": STEEL},
            "base": {"item": IRON}, "addition": {"item": "minecraft:diamond"},
            "result": {"id": DIAMOND, "count": 1}}


def verify_sources(workspace):
    files = {path: (SOURCE / path).read_bytes() for path in OVERLAY}
    require(json.loads(files[RECIPE]) == expected_recipe(), "exact three-slot refit contract")
    require(json.loads(files[OVERLAY[0]]) == {"pack": {"description": "ATM10 Expanded Iron Spear Refit",
                                                       "pack_format": 48}}, "pack.mcmeta for 1.21.1")
    guide = json.loads(files[GUIDE])
    require(guide["category"] == "atm10expanded:operations" and guide["icon"] == DIAMOND
            and all(page["type"] == "patchouli:text" for page in guide["pages"]), "Field Manual entry shape")
    plan = json.loads((SOURCE / "proposed-plan.json").read_bytes())
    require(plan["parent"] == PARENT and list(plan["components"]) == [COMPONENT], "plan parent and component")
    component = plan["components"][COMPONENT]
    require(component["depends_on"] == ["field-manual"]
            and component["requires"] == {"immersiveengineering": "12.4.2-194", "openloader": "21.1.5"}
            and component["requires_inherited_publishers"] == {"spears": {"version": "1.8.1", "sha256": SPEARS[1]}},
            "plan dependencies")
    pairs = {item["destination"]: item["source"] for item in component["overlays"]}
    require(sorted(pairs) == sorted(OVERLAY), "plan overlay destinations")
    for destination, source in pairs.items():
        require(source == f"development/experiments/{COMPONENT}/{destination}"
                and (workspace / source).read_bytes() == files[destination], "plan source " + source)
    print("PASS source files and proposed plan", flush=True)
    return files


def recipe_ids(names, prefix):
    found = set()
    for name in names:
        match = re.match(re.escape(prefix) + r"(?:.*/)?data/([^/]+)/recipe/(.+)\.json$", name)
        if match:
            found.add(f"{match.group(1)}:{match.group(2)}")
    return found


def spears_row(lock):
    rows = [row for row in lock["additions"] if row["mod_id"] == "spears"]
    require(len(rows) == 1 and rows[0]["sha256"] == SPEARS[1] and rows[0]["release_version"] == "1.8.1"
            and rows[0]["server"] and rows[0]["client"], "Backported Spears 1.8.1 publisher addition")


def verify_parent(workspace):
    with ZipFile(pin_file(workspace / PARENT_SERVER, PARENT["server_sha256"])) as parent:
        spears_row(json.loads(parent.read("release-lock.json")))
    print("PASS preview.20 parent already provides Backported Spears 1.8.1", flush=True)


def verify_pairs(workspace):
    evidence = {}
    for version, (client_sha, server_sha) in PAIRS.items():
        folder = workspace / "testing/packaged-candidates" / version
        sums = dict(reversed(line.split()) for line in (folder / "SHA256SUMS.txt").read_text().splitlines() if line)
        require(sums == {"ATM10-Expanded-Client.zip": client_sha, "ATM10-Expanded-Server.zip": server_sha},
                "SHA256SUMS " + version)
        client_path = pin_file(folder / "ATM10-Expanded-Client.zip", client_sha)
        server_path = pin_file(folder / "ATM10-Expanded-Server.zip", server_sha)
        with ZipFile(client_path) as client, ZipFile(server_path) as server:
            prefix = "overrides/atm10-expanded/"
            raw = server.read("release-lock.json")
            require(raw == client.read(prefix + "release-lock.json"), "paired lock " + version)
            lock = json.loads(raw)
            require(lock["version"] == version and lock["development_candidate"]["parent"] == PARENT,
                    "lock version and parent " + version)
            require("field-manual" in lock["development_candidate"]["components"]
                    and COMPONENT not in lock["development_candidate"]["components"], "component selection " + version)
            require(lock["upstream"]["server_sha256"] == UPSTREAM[1], "upstream server pin " + version)
            jars = {item["path"]: item["sha256"] for item in lock["baseline_server_jars"]}
            require(all(jars.get(path) == sha for path, sha in BASELINE.items()), "baseline provider pins " + version)
            spears_row(lock)
            for destination in OVERLAY:
                require(destination not in lock["overlay_sha256"] and destination not in lock["server_overlay_sha256"],
                        "lock overlay collision " + destination)
                require("overlay/" + destination not in server.namelist()
                        and prefix + "overlay/" + destination not in client.namelist(), "archive collision " + destination)
            require(MANUAL + "categories/operations.json" in lock["overlay_sha256"], "operations category " + version)
            sai = "overlay/" + SAI_REFIT
            require(server.read(sai) == client.read(prefix + sai), "integrated Sai refit pair " + version)
            sai_recipe = json.loads(server.read(sai))
            shape = expected_recipe()
            require(sai_recipe["template"] == shape["template"] and sai_recipe["addition"] == shape["addition"]
                    and sai_recipe["type"] == shape["type"], "same template and addition as the integrated Sai refit")
            ids = recipe_ids(server.namelist(), "overlay/") | recipe_ids(client.namelist(), prefix + "overlay/")
            require(RECIPE_ID not in ids, "recipe ID collision " + version)
            for archive, root in ((server, "overlay/"), (client, prefix + "overlay/")):
                for name in archive.namelist():
                    if not name.startswith(root) or not name.endswith((".json", ".js", ".snbt", ".toml", ".mcmeta")):
                        continue
                    body = archive.read(name)
                    if any(item in body for item in WATCHED):
                        require(KNOWN_SPEAR_MENTIONS.get(name[len(root):]) == digest(body)
                                and NAMESPACE.encode() not in body, "existing overlay touches the spear route " + name)
                    if name.endswith(".js"):
                        require(f"'{RECIPE_ID}'".encode() not in body and f'"{RECIPE_ID}"'.encode() not in body,
                                "KubeJS recipe ID collision " + name)
                        require(b"component_steel" not in body, "KubeJS changes the Steel Mechanical Component " + name)
                    if name.endswith(".json") and b"smithing_transform" in body:
                        require(json.loads(body).get("base") != {"item": IRON}, "competing Iron Spear smithing " + name)
            evidence[version] = {"client_sha256": client_sha, "server_sha256": server_sha, "lock_sha256": digest(raw)}
        print("PASS exact pair, providers and no collisions", version, flush=True)
    return evidence


def javap_spear_tiers(jar_bytes, scratch):
    """Confirm the registered tiers and first registration arguments of both spears."""
    if not JAVAP.exists():
        print("SKIP javap constant check (JDK not found)", flush=True)
        return None
    name = "com/notunanancyowen/spears/neoforge/SpearsNeoForge.class"
    target = scratch / name
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(io.BytesIO(jar_bytes)) as jar:
        target.write_bytes(jar.read(name))
    text = subprocess.check_output([str(JAVAP), "-c", "-p", "-constants", str(target)], text=True, timeout=60)
    text = re.sub(r"\s+", " ", re.sub(r"^\s*\d+: ", "", text, flags=re.M))
    arguments = {}
    for spear, tier in (("iron_spear", "IRON"), ("diamond_spear", "DIAMOND")):
        match = re.search(r"String " + spear + r" .{0,400}?Tiers\." + tier + r":\S+ ((?:ldc(?:_w)? #\d+ // float \S+ ){9})"
                          r"invokestatic #\d+ // Method com/notunanancyowen/spears/Spears\.registerSpearRaw", text)
        require(match, "native registration of " + spear)
        arguments[spear] = [float(value.rstrip("f")) for value in re.findall(r"float (\S+)", match.group(1))]
    require(arguments["iron_spear"][0] == 0.95 and arguments["diamond_spear"][0] == 1.05, "native swing seconds")
    # registerSpearRaw: attack damage modifier = tier bonus; attack speed = 1 / first argument (attacks per second).
    tiers = {"IRON": {"durability": 250, "damage_bonus": 2.0}, "DIAMOND": {"durability": 1561, "damage_bonus": 3.0}}
    stats = {spear: {"tier": tier, "durability": tiers[tier]["durability"],
                     "jab_damage_hp": 1 + tiers[tier]["damage_bonus"],
                     "attacks_per_second": round(1 / arguments[spear][0], 3), "registration_floats": arguments[spear]}
             for spear, tier in (("iron_spear", "IRON"), ("diamond_spear", "DIAMOND"))}
    print("PASS javap spear registration", json.dumps(stats), flush=True)
    return stats


def verify_native(workspace, scratch):
    witness = {}
    spears_bytes = pin_file(workspace / SPEARS[0], SPEARS[1]).read_bytes()
    with ZipFile(io.BytesIO(spears_bytes)) as jar:
        for name, expected in SPEARS_NATIVE.items():
            require(digest(jar.read(name)) == expected, "spear witness " + name)
            witness[name] = expected
        require(not any(name.startswith(f"data/{NAMESPACE}/") for name in jar.namelist()), "provider namespace collision")
        recipe = lambda name: json.loads(jar.read(f"data/minecraft/recipe/{name}.json"))
        for item, material in ((IRON, "minecraft:iron_ingot"), (DIAMOND, "minecraft:diamond")):
            fresh = recipe(item.split(":")[1])
            require(fresh["pattern"] == ["  X", " # ", "#  "] and fresh["key"] == {"#": {"item": "minecraft:stick"},
                    "X": {"item": material}} and fresh["result"] == {"count": 1, "id": item}, "fresh cost of " + item)
        netherite = recipe("netherite_spear_smithing")
        require(netherite["base"] == {"item": DIAMOND}
                and netherite["template"] == {"item": "minecraft:netherite_upgrade_smithing_template"},
                "native Netherite upgrade unchanged")
        spears = json.loads(jar.read("data/minecraft/tags/item/spears.json"))["values"]
        require(IRON in spears and DIAMOND in spears, "both items stay in minecraft:spears (Lunge, melee, sharp)")
    with ZipFile(pin_file(workspace / UPSTREAM[0], UPSTREAM[1])) as archive:
        ie_bytes = archive.read(IE_JAR)
        require(digest(ie_bytes) == BASELINE[IE_JAR], "Immersive Engineering JAR inside upstream archive")
        for name in archive.namelist():
            if name.startswith("kubejs/") and name.endswith(".js"):
                body = archive.read(name)
                require(not any(item in body for item in WATCHED) and b"component_steel" not in body,
                        "upstream KubeJS changes the refit route " + name)
    with ZipFile(io.BytesIO(ie_bytes)) as jar:
        for name, expected in IE_NATIVE.items():
            require(digest(jar.read(name)) == expected, "IE witness " + name)
            witness[name] = expected
        native = json.loads(jar.read(IE_RECIPES + "crafting/component_steel.json"))
        require(native["pattern"] == ["i i", " c ", "i i"] and native["result"] == {"count": 1, "id": STEEL}
                and native["key"] == {"i": {"tag": "c:plates/steel"}, "c": {"tag": "c:ingots/copper"}},
                "Steel Mechanical Component: four steel plates and one copper ingot")
        blueprint = json.loads(jar.read(IE_RECIPES + "blueprint/component_steel.json"))
        require(blueprint["inputs"] == [{"basePredicate": {"tag": "c:plates/steel"}, "count": 2},
                                        {"tag": "c:ingots/copper"}], "Workbench components blueprint")
    stats = javap_spear_tiers(spears_bytes, scratch)
    print("PASS native spear and Immersive Engineering data", flush=True)
    return witness, stats


def write_artifact(output, files):
    output.mkdir(parents=True, exist_ok=True)
    target = output / ARTIFACT
    with ZipFile(target, "w", ZIP_DEFLATED) as archive:
        for name in OVERLAY:
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, files[name])
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workspace", type=Path, default=SOURCE.parents[2])
    parser.add_argument("--output", type=Path, default=None, help="default: testing/claude-lead211-weapons/spear")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    output = (args.output or workspace / "testing/claude-lead211-weapons/spear").resolve()
    files = verify_sources(workspace)
    verify_parent(workspace)
    pairs = verify_pairs(workspace)
    with TemporaryDirectory() as scratch:
        witness, stats = verify_native(workspace, Path(scratch))
    artifact = write_artifact(output, files)
    evidence = {
        "component": COMPONENT, "requirements": ["COMBAT-02", "COMBAT-01"], "recipe_id": RECIPE_ID,
        "overlay_sha256": {name: digest(files[name]) for name in OVERLAY},
        "plan_sha256": digest((SOURCE / "proposed-plan.json").read_bytes()),
        "artifact": {"name": ARTIFACT, "sha256": digest(artifact.read_bytes())},
        "integrated_211_pairs": pairs, "upstream_server_sha256": UPSTREAM[1], "baseline": BASELINE,
        "inherited_publisher": {"spears": SPEARS[1]}, "native_witness_sha256": witness, "native_stats": stats,
        "cost": {"fresh_diamond_spear": "1 diamond + 2 sticks",
                 "refit": "1 Steel Mechanical Component (4 steel plates + 1 copper ingot) + 1 diamond + the Iron Spear"},
        "runtime": "not launched (testing hold)",
    }
    (output / "verify-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print("PASS artifact", artifact, evidence["artifact"]["sha256"], flush=True)


if __name__ == "__main__":
    main()
