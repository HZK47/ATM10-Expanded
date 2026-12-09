"""Verify and package the paid Ironwood-to-Knightmetal Axe refit against the exact Integrated.211 pairs.

Static and detached only: no Minecraft launch. Every input is pinned by SHA-256 and the script fails on
any mismatch. Run from the workspace root:

    py -3.13 -B development/experiments/claude-lead211-weapons-knightmetal-axe-refit/build.py
"""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = Path(__file__).resolve().parent
COMPONENT = SOURCE.name
VERSION = "0.1.0-dev.integrated.211"
ARTIFACT = "atmx-knightmetal-axe-refit-0.1.0.zip"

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

# Unmodified upstream ATM10 8.6 server archive, as pinned by every Integrated.211 lock.
UPSTREAM = ("downloads/ServerFiles-8.6.zip", "394e4b385e9e255eb031b2b9777235fea712360f8fe20965f1a85c754963c894")
TF_JAR = "mods/twilightforest-1.21.1-4.8.3345-universal.jar"
PROVIDERS = {
    TF_JAR: "493da16d10210f9f53a3c33b3d8fcb4ae9b14016ee420d753c894562bd9aba35",
    "mods/OpenLoader-neoforge-1.21.1-21.1.5.jar": "c0becabbb2d45c254e959d3a26a0237dacdfccb7cde85de98c4b863057e842ff",
    "mods/Patchouli-1.21.1-93-NEOFORGE.jar": "959af52ed6640c316c3a8469203420be4aeea11ad6603890ba83bf48f5d9f993",
}
UPSTREAM_TOOLS_JS = ("kubejs/server_scripts/Unification/tools.js",
                     "7c26f16b72e22cada986fdeb04ec75a9c70a4274a72f0f5ccd3f21b7a806b7c1")
TF = "data/twilightforest/recipe/"
NATIVE = {
    TF + "equipment/knightmetal_axe.json": "660b093471f90dd144b90774051f9817f9595798f0a96bcad139bb9920460453",
    TF + "equipment/ironwood_axe.json": "95f7ca1520a9d354c80f43c64faea972459cea4c24dba1a565bdeb04ac73c823",
    TF + "equipment/knightmetal_ring.json": "fd770b62b39327f65eaf5f6f14f0380c00b4b7dd03a156b81b0c7e17bca94cc4",
    TF + "material/armor_shard_cluster.json": "e5a2e71fb58bf566f0ee177ea699c01cd46b304a242312e2b2d56d2ef0b62eca",
    TF + "material/smelted_knightmetal_ingot.json": "8b4af401dbcd555d46c6beb395753823abf9e4d9496bd72c56768980ae18e662",
    TF + "material/blasted_knightmetal_ingot.json": "d495af7124ef14b10dd483fd18fc160129bf096a83bcd7e80a6a12330268cc63",
    "data/minecraft/tags/item/axes.json": "fc2cc6feb7307a38bf1e3d85a52c4607ecd6d1b6061c935ee82ba8bc80a14dc4",
    "twilightforest/init/TFItems.class": "0ea17aae2ca0609567e0f97893d53cad0181322f0bf6294db61ec76a32071271",
    "twilightforest/util/TFToolMaterials.class": "90c8b16ed4fa47e02fdc47246bfcedd071fa931105641af9b863746d24f25e43",
    "twilightforest/events/ToolEvents.class": "dcd6ab76a19fb5281164c541abbe1eb6fe99752ca24521373ac9626e84631569",
    "twilightforest/item/KnightmetalAxeItem.class": "febf8c4be503935b020c67ba8bc092adc95141e4edf854a63c719b4830c537fa",
}
JAVAP = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/javap.exe")

PACK = "config/openloader/packs/atmx_knightmetal_axe_refit"
RECIPE = PACK + "/data/atmx_knightmetal_axe/recipe/refit_ironwood_axe.json"
RECIPE_ID = "atmx_knightmetal_axe:refit_ironwood_axe"
NAMESPACE = "atmx_knightmetal_axe"
MANUAL = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
GUIDE = MANUAL + "entries/knightmetal_axe_refit.json"
OVERLAY = (PACK + "/pack.mcmeta", RECIPE, GUIDE)
# The already integrated sword refit whose recipe shape was decoded by the native codec in its own fixture.
SWORD_REFIT = "config/openloader/packs/atmx_knightmetal_sword_refit/data/atmx_knightmetal/recipe/refit_ironwood_sword.json"
WATCHED_ITEMS = (b"twilightforest:ironwood_axe", b"twilightforest:knightmetal_axe", b"twilightforest:knightmetal_ring",
                 NAMESPACE.encode())
CLUSTER, IRONWOOD_AXE = "twilightforest:armor_shard_cluster", "twilightforest:ironwood_axe"
RING, KNIGHTMETAL_AXE = "twilightforest:knightmetal_ring", "twilightforest:knightmetal_axe"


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
    return {"neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "twilightforest"}],
            "type": "minecraft:smithing_transform", "template": {"item": CLUSTER},
            "base": {"item": IRONWOOD_AXE}, "addition": {"item": RING},
            "result": {"id": KNIGHTMETAL_AXE, "count": 1}}


def verify_sources(workspace):
    files = {path: (SOURCE / path).read_bytes() for path in OVERLAY}
    require(json.loads(files[RECIPE]) == expected_recipe(), "exact three-slot refit contract")
    require(json.loads(files[OVERLAY[0]]) == {"pack": {"description": "ATM10 Expanded Knightmetal Axe Refit",
                                                       "pack_format": 48}}, "pack.mcmeta for 1.21.1")
    guide = json.loads(files[GUIDE])
    require(guide["category"] == "atm10expanded:operations" and guide["icon"] == KNIGHTMETAL_AXE
            and all(page["type"] == "patchouli:text" for page in guide["pages"]), "Field Manual entry shape")
    plan = json.loads((SOURCE / "proposed-plan.json").read_bytes())
    require(plan["parent"] == PARENT and list(plan["components"]) == [COMPONENT], "plan parent and component")
    component = plan["components"][COMPONENT]
    require(component["depends_on"] == ["field-manual"]
            and component["requires"] == {"twilightforest": "4.8.3345", "openloader": "21.1.5"},
            "plan dependencies use only parent-provided mods in requires")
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


def verify_pairs(workspace, files):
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
            require(all(jars.get(path) == sha for path, sha in PROVIDERS.items()), "baseline provider pins " + version)
            require(not any(item.get("mod_id") == "twilightforest" for item in lock["additions"] + lock["replacements"]),
                    "Twilight Forest is not replaced " + version)
            for destination in OVERLAY:
                require(destination not in lock["overlay_sha256"] and destination not in lock["server_overlay_sha256"],
                        "lock overlay collision " + destination)
                require("overlay/" + destination not in server.namelist()
                        and prefix + "overlay/" + destination not in client.namelist(), "archive collision " + destination)
            require(MANUAL + "categories/operations.json" in lock["overlay_sha256"], "operations category " + version)
            sword = "overlay/" + SWORD_REFIT
            require(server.read(sword) == client.read(prefix + sword), "integrated sword refit pair " + version)
            sword_recipe = json.loads(server.read(sword))
            shape = expected_recipe()
            for key in ("base", "addition"):
                sword_recipe[key] = shape[key]
            sword_recipe["result"] = shape["result"]
            require(sword_recipe == shape, "same recipe shape as the integrated sword refit " + version)
            ids = recipe_ids(server.namelist(), "overlay/") | recipe_ids(client.namelist(), prefix + "overlay/")
            require(RECIPE_ID not in ids, "recipe ID collision " + version)
            for archive, root in ((server, "overlay/"), (client, prefix + "overlay/")):
                for name in archive.namelist():
                    if not name.startswith(root) or not name.endswith((".json", ".js", ".snbt", ".toml", ".mcmeta")):
                        continue
                    body = archive.read(name)
                    require(not any(item in body for item in WATCHED_ITEMS), "existing overlay touches the axe route " + name)
                    if name.endswith(".js"):
                        require(f"'{RECIPE_ID}'".encode() not in body and f'"{RECIPE_ID}"'.encode() not in body,
                                "KubeJS recipe ID collision " + name)
                    if name.endswith(".json") and b"smithing_transform" in body:
                        recipe = json.loads(body)
                        require(recipe.get("base") != {"item": IRONWOOD_AXE}, "competing Ironwood Axe smithing " + name)
            evidence[version] = {"client_sha256": client_sha, "server_sha256": server_sha, "lock_sha256": digest(raw)}
        print("PASS exact pair, providers and no collisions", version, flush=True)
    return evidence


def javap_constants(jar_bytes, scratch):
    """Confirm the tier and axe attribute constants with the JDK disassembler when it is installed."""
    if not JAVAP.exists():
        print("SKIP javap constant check (JDK not found)", flush=True)
        return None
    with ZipFile(io.BytesIO(jar_bytes)) as jar:
        for name in ("twilightforest/init/TFItems.class", "twilightforest/util/TFToolMaterials.class"):
            target = scratch / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(jar.read(name))
    def dump(name):
        text = subprocess.check_output([str(JAVAP), "-c", "-p", "-constants", str(scratch / name)], text=True, timeout=60)
        return re.sub(r"\s+", " ", re.sub(r"^\s*\d+: ", "", text, flags=re.M))  # drop bytecode offsets
    tiers = dump("twilightforest/util/TFToolMaterials.class")
    for tier, values in (("IRONWOOD", r"sipush 512 .{0,40}float 6\.5f fconst_2 bipush 25"),
                         ("KNIGHTMETAL", r"sipush 512 .{0,40}float 8\.0f .{0,40}float 3\.0f bipush 8")):
        require(re.search(r"INCORRECT_FOR_" + tier + r"_TOOL:\S+ " + values + r".{0,400}?Field " + tier + ":", tiers),
                "native tier constants " + tier)
    items = dump("twilightforest/init/TFItems.class")
    require(re.search(r"class net/minecraft/world/item/AxeItem .{0,400}TFToolMaterials\.IRONWOOD:\S+ ldc_w #\d+ // float 6\.0f "
                      r".{0,20}float -3\.1f .{0,80}AxeItem\.createAttributes", items), "Ironwood Axe attributes")
    require(re.search(r"class twilightforest/item/KnightmetalAxeItem .{0,600}float 6\.0f .{0,400}Tier\.getSpeed:\(\)F .{0,40}float 0\.05f fmul "
                      r".{0,20}float 3\.4f fsub .{0,80}AxeItem\.createAttributes", items), "Knightmetal Axe attributes")
    stats = {"ironwood_axe": {"durability": 512, "attack_damage_hp": 1 + 6.0 + 2.0, "attacks_per_second": round(4 - 3.1, 2),
                              "enchantment_value": 25},
             "knightmetal_axe": {"durability": 512, "attack_damage_hp": 1 + 6.0 + 3.0,
                                 "attacks_per_second": round(4 + 8.0 * 0.05 - 3.4, 2), "enchantment_value": 8}}
    print("PASS javap tier and attribute constants", json.dumps(stats), flush=True)
    return stats


def verify_native(workspace, scratch):
    upstream = pin_file(workspace / UPSTREAM[0], UPSTREAM[1])
    witness = {}
    with ZipFile(upstream) as archive:
        jar_bytes = archive.read(TF_JAR)
        require(digest(jar_bytes) == PROVIDERS[TF_JAR], "Twilight Forest JAR inside upstream archive")
        tools = archive.read(UPSTREAM_TOOLS_JS[0])
        require(digest(tools) == UPSTREAM_TOOLS_JS[1], "upstream Unification/tools.js")
        for name in archive.namelist():
            if name.startswith("kubejs/") and name.endswith(".js"):
                body = archive.read(name)
                require(not any(item in body for item in WATCHED_ITEMS) and b"armor_shard_cluster" not in body,
                        "upstream KubeJS changes the axe route " + name)
    with ZipFile(io.BytesIO(jar_bytes)) as jar:
        for name, expected in NATIVE.items():
            require(digest(jar.read(name)) == expected, "native witness " + name)
            witness[name] = expected
        require(not any(name.startswith(f"data/{NAMESPACE}/") for name in jar.namelist()), "provider namespace collision")
        recipe = lambda path: json.loads(jar.read(TF + path))
        fresh = recipe("equipment/knightmetal_axe.json")
        require(fresh["pattern"] == ["##", "#X", " X"] and fresh["key"]["#"] == {"tag": "c:ingots/knightmetal"}
                and fresh["result"] == {"count": 1, "id": KNIGHTMETAL_AXE}, "fresh Knightmetal Axe costs three ingots")
        donor = recipe("equipment/ironwood_axe.json")
        require(donor["key"]["#"] == {"tag": "c:ingots/ironwood"}
                and donor["result"]["components"] == {"minecraft:enchantments": {"levels": {"minecraft:fortune": 1}}},
                "Ironwood Axe costs three ingots and carries Fortune I")
        ring = recipe("equipment/knightmetal_ring.json")
        require(ring["pattern"] == [" - ", "- -", " - "] and ring["key"]["-"] == {"tag": "c:ingots/knightmetal"}
                and ring["result"] == {"count": 1, "id": RING}, "Knightmetal Loop costs four ingots")
        cluster = recipe("material/armor_shard_cluster.json")
        require(cluster["ingredients"] == [{"item": "twilightforest:armor_shard"}] * 9, "cluster costs nine shards")
        for path in ("material/smelted_knightmetal_ingot.json", "material/blasted_knightmetal_ingot.json"):
            cook = recipe(path)
            require(cook["ingredient"] == {"item": CLUSTER} and cook["result"]["count"] == 1, "one ingot per cluster")
        axes = json.loads(jar.read("data/minecraft/tags/item/axes.json"))["values"]
        require(IRONWOOD_AXE in axes and KNIGHTMETAL_AXE in axes, "both items stay in minecraft:axes")
        lang = json.loads(jar.read("assets/twilightforest/lang/en_us.json"))
        require(lang["item.twilightforest.knightmetal_ring"] == "Knightmetal Loop"
                and lang["item.twilightforest.knightmetal_axe.desc"] == "Extra damage to unarmored targets",
                "native names used by the guide")
        events = jar.read("twilightforest/events/ToolEvents.class")
        require(b"KNIGHTMETAL_AXE" in events and b"getArmorValue" in events, "native unarmored-target bonus hook")
    stats = javap_constants(jar_bytes, scratch)
    print("PASS native Twilight Forest recipes, tags and witnesses", flush=True)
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
    parser.add_argument("--output", type=Path, default=None, help="default: testing/claude-lead211-weapons")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    output = (args.output or workspace / "testing/claude-lead211-weapons").resolve()
    files = verify_sources(workspace)
    pairs = verify_pairs(workspace, files)
    with TemporaryDirectory() as scratch:
        witness, stats = verify_native(workspace, Path(scratch))
    artifact = write_artifact(output, files)
    evidence = {
        "component": COMPONENT, "requirements": ["COMBAT-01", "PROG-01"], "recipe_id": RECIPE_ID,
        "overlay_sha256": {name: digest(files[name]) for name in OVERLAY},
        "plan_sha256": digest((SOURCE / "proposed-plan.json").read_bytes()),
        "artifact": {"name": ARTIFACT, "sha256": digest(artifact.read_bytes())},
        "integrated_211_pairs": pairs, "upstream_server_sha256": UPSTREAM[1], "providers": PROVIDERS,
        "native_witness_sha256": witness, "native_stats": stats,
        "cost_ingot_equivalents": {"fresh_knightmetal_axe": 3, "refit": 5, "refit_also_consumes": IRONWOOD_AXE},
        "runtime": "not launched (testing hold)",
    }
    (output / "verify-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print("PASS artifact", artifact, evidence["artifact"]["sha256"], flush=True)


if __name__ == "__main__":
    main()
