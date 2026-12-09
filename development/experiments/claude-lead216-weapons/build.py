"""Verify and package the paid Simply Swords Iron-to-Diamond weapon refits against the exact Integrated.214 pairs.

Static and detached only: no Minecraft launch. Every input is pinned by SHA-256 and the script fails on
any mismatch. Run from the workspace root:

    py -3.13 -B development/experiments/claude-lead216-weapons/build.py
"""

import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

SOURCE = Path(__file__).resolve().parent
COMPONENT = SOURCE.name
VERSION = "0.1.0-dev.integrated.214"
ARTIFACT = "atmx-simply-weapon-refit-0.1.0.zip"

# Exact Integrated.214 pairs, as recorded in reference/audits/integrated-development-candidate-214*.json.
AUDITS = {VERSION: "", VERSION + "-mobility.1": "-mobility-1", VERSION + "-skyfall.1": "-skyfall-1",
          VERSION + "-stellar.1": "-stellar-1"}
PAIRS = {
    VERSION: ("e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b",
              "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd",
              "10d7b3158ab0116ea25573bc8f6a78b8ab351ebcabc399b69e18db7c84546d37"),
    VERSION + "-mobility.1": ("cb815c7bb2c61ea7815d59abd27d72d6505198b109270c371204d558b970ad17",
                              "6a0e7fa3f4f4b880b1f813ea9645446bb981f071eba6839390bca12f5f5e8d29",
                              "4a1dd0999276b9d736da8640ba2b5a2e5f3ed5bc1348b133dcd71694f74f5dfb"),
    VERSION + "-skyfall.1": ("8a6e569e46e525e77ad8e85ff84f96255cb33e384c9f445e78d7067f55f504ee",
                             "6838960e519c1e06c95d342bc8f9918abd1a01fc428d1088e052f1cee37e1963",
                             "5bd2f5b305c19a77406105fb8f957632a091dff59e038b54d4f604242e415002"),
    VERSION + "-stellar.1": ("df4bd8dea9b81eaf537efcf19d4e8dfcb715df53c3d8e52e459e8ca6dbcdba41",
                             "2c41b2946d1d5998ba23817869246a3caa534f86b5bb069036b2cf308a57dbdc",
                             "635a767fcaee4250da3535dcfb542daa0cc7413aac1327d860a9ea14178e337a"),
}
PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}

UPSTREAM = ("downloads/ServerFiles-8.6.zip", "394e4b385e9e255eb031b2b9777235fea712360f8fe20965f1a85c754963c894")
IE_JAR = "mods/ImmersiveEngineering-1.21.1-12.4.2-194.jar"
BASELINE = {
    IE_JAR: "45942985a4a4aebf265b8e22a0c54a96208637471f36f2532ff5d4911322debc",
    "mods/OpenLoader-neoforge-1.21.1-21.1.5.jar": "c0becabbb2d45c254e959d3a26a0237dacdfccb7cde85de98c4b863057e842ff",
    "mods/Patchouli-1.21.1-93-NEOFORGE.jar": "959af52ed6640c316c3a8469203420be4aeea11ad6603890ba83bf48f5d9f993",
}
# Simply Swords is added by the project component `simply-swords` (publisher cache used by build_candidate.py).
SIMPLY = ("downloads/candidates/simplyswords-neoforge-1.70.2-1.21.1.jar",
          "5e75bd66ea489079d60c9c1ed98762550fbc0bee88cd7af399f17bbeb56608c3")
# The project's Simply Swords script only removes its spears and re-costs the Iron Sai.
SIMPLY_JS = ("kubejs/server_scripts/atm10expanded/simply_swords.js",
             "5f771f84bfe42c023ba427283009fe3e0247588568f744d458be42efa4902029")
IE_RECIPES = "data/immersiveengineering/recipe/"
IE_NATIVE = {
    IE_RECIPES + "crafting/component_steel.json": "773872d9a21de5229db7b01583516a0626f5f754d895f5689c6f36db1178b0f4",
    IE_RECIPES + "blueprint/component_steel.json": "990dcc98423fe5777c1a19cf6d669ca80d2d254ac01cc9d3adbbec8f12365782",
}

TYPES = ("chakram", "claymore", "cutlass", "glaive", "greataxe", "greathammer", "halberd", "katana", "longsword",
         "rapier", "scythe", "twinblade", "warglaive")
NAMESPACE = "atmx_simply_refit"
PACK = "config/openloader/packs/atmx_simply_weapon_refit"
RECIPES = {kind: f"{PACK}/data/{NAMESPACE}/recipe/refit_iron_{kind}.json" for kind in TYPES}
MANUAL = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/"
GUIDE = MANUAL + "entries/simply_weapon_refit.json"
OVERLAY = tuple(sorted((PACK + "/pack.mcmeta", *RECIPES.values(), GUIDE)))
SAI_REFIT = "config/openloader/packs/atmx_simply_sai_refit/data/atmx_sai_refit/recipe/refit_iron_sai.json"
STEEL, BLOCK = "immersiveengineering:component_steel", "minecraft:diamond_block"
DIAMONDS_PER_BLOCK = 9
WATCHED = re.compile(rb"simplyswords:(?:iron|diamond)_(?:" + "|".join(TYPES).encode() + rb")\b|"
                     + NAMESPACE.encode() + rb"|atmx_simply_weapon_refit")
# Integrated.214 overlays that name these weapons only as loot rewards (not recipes): the early-gear dungeon cache.
KNOWN_MENTIONS = {
    "config/openloader/packs/atmx_early_gear/data/atmx_early_gear/advancement/dungeon_arms_cache.json":
        "63245f61c6975e6611ae425a1faf750c5aebbe124a40a66ee85fb67216c65248",
    "config/openloader/packs/atmx_early_gear/data/atmx_early_gear/loot_table/dungeon_arms_cache.json":
        "8d17229ff0448b9ae9dc4bac2d60c8b15848e2d305ed5448a332a657223ec0e5",
}
# The only Simply Swords config the profile ships. LootConfig has no item or recipe toggle; it tunes loot only.
SIMPLY_CONFIG = ("config/simplyswords/loot.toml", "a10bdb5ecf21fc342cdf6096058ba8cb449c1acb73b7be3f46bdf41c3e939380")
# Vanilla Block of Diamond recipe: no provider, overlay or script may override or remove it.
BLOCK_RECIPE = "data/minecraft/recipe/diamond_block.json"
# Upstream scripts that only consume the block as a machine ingredient.
UPSTREAM_BLOCK_USERS = {
    "kubejs/server_scripts/modpack/runic_multis/recipes/auto_forge.js":
        "6200a33bf51a089b9b57504375e1c9c0e4ca65d393597015c6aac7e19180bb6c",
    "kubejs/server_scripts/mods/modular_machinery/recipes/atm/auto_hephaestus_forge.js":
        "0bbd69be05d24fb1380e550dce7ee87e68fbd0d46ca06772ee150f392be385f1",
}
# Supplement publisher JARs that build_candidate.py reads from the assembly-control component.
SUPPLEMENT_DIR = "development/experiments/assembly-control/artifacts/"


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


def expected_recipe(kind):
    return {"neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": mod}
                                    for mod in ("simplyswords", "immersiveengineering")],
            "type": "minecraft:smithing_transform", "template": {"item": STEEL},
            "base": {"item": f"simplyswords:iron_{kind}"}, "addition": {"item": BLOCK},
            "result": {"id": f"simplyswords:diamond_{kind}", "count": 1}}


def verify_sources(workspace):
    files = {path: (SOURCE / path).read_bytes() for path in OVERLAY}
    for kind, path in RECIPES.items():
        require(json.loads(files[path]) == expected_recipe(kind), "exact three-slot refit contract " + kind)
    require(json.loads(files[PACK + "/pack.mcmeta"]) == {"pack": {
        "description": "ATM10 Expanded Simply Swords Iron Weapon Refits", "pack_format": 48}}, "pack.mcmeta")
    guide = json.loads(files[GUIDE])
    require(guide["category"] == "atm10expanded:operations" and guide["icon"] == "simplyswords:diamond_longsword"
            and all(page["type"] == "patchouli:text" for page in guide["pages"]), "Field Manual entry shape")
    plan = json.loads((SOURCE / "proposed-plan.json").read_bytes())
    require(plan["parent"] == PARENT and list(plan["components"]) == [COMPONENT], "plan parent and component")
    component = plan["components"][COMPONENT]
    require(component["depends_on"] == ["simply-swords", "field-manual"]
            and component["requires"] == {"immersiveengineering": "12.4.2-194", "openloader": "21.1.5",
                                          "patchouli": "1.21.1-93-NEOFORGE"}
            and "requires_inherited_publishers" not in component, "plan dependencies")
    pairs = {item["destination"]: item["source"] for item in component["overlays"]}
    require(sorted(pairs) == list(OVERLAY), "plan overlay destinations")
    for destination, source in pairs.items():
        require(source == f"development/experiments/{COMPONENT}/{destination}"
                and (workspace / source).read_bytes() == files[destination], "plan source " + source)
    print("PASS source files and proposed plan", len(OVERLAY), "overlays", flush=True)
    return files


def recipe_ids(names, prefix):
    found = set()
    for name in names:
        match = re.match(re.escape(prefix) + r"(?:.*/)?data/([^/]+)/recipe/(.+)\.json$", name)
        if match:
            found.add(f"{match.group(1)}:{match.group(2)}")
    return found


def verify_pairs(workspace):
    evidence = {}
    ours = {f"{NAMESPACE}:refit_iron_{kind}" for kind in TYPES}
    bases = {f"simplyswords:iron_{kind}" for kind in TYPES}
    for version, (client_sha, server_sha, lock_sha) in PAIRS.items():
        audit = json.loads((workspace / f"reference/audits/integrated-development-candidate-214{AUDITS[version]}.json")
                           .read_bytes())
        require(audit["version"] == version and audit["shared_lock_sha256"] == lock_sha
                and audit["archive_sha256"] == {"ATM10-Expanded-Client.zip": client_sha,
                                                "ATM10-Expanded-Server.zip": server_sha}, "audit record " + version)
        folder = workspace / "testing/packaged-candidates" / version
        client_path = pin_file(folder / "ATM10-Expanded-Client.zip", client_sha)
        server_path = pin_file(folder / "ATM10-Expanded-Server.zip", server_sha)
        with ZipFile(client_path) as client, ZipFile(server_path) as server:
            prefix = "overrides/atm10-expanded/"
            raw = server.read("release-lock.json")
            require(raw == client.read(prefix + "release-lock.json") and digest(raw) == lock_sha, "paired lock " + version)
            lock = json.loads(raw)
            selected = lock["development_candidate"]["components"]
            require(lock["version"] == version and lock["development_candidate"]["parent"] == PARENT,
                    "lock version and parent " + version)
            require({"simply-swords", "field-manual", "simply-sai-refit"} <= set(selected)
                    and COMPONENT not in selected, "component selection " + version)
            require(lock["upstream"]["server_sha256"] == UPSTREAM[1], "upstream server pin " + version)
            jars = {item["path"]: item["sha256"] for item in lock["baseline_server_jars"]}
            require(all(jars.get(path) == sha for path, sha in BASELINE.items()), "baseline provider pins " + version)
            rows = [row for row in lock["additions"] if row["mod_id"] == "simplyswords"]
            require(len(rows) == 1 and rows[0]["sha256"] == SIMPLY[1], "Simply Swords addition row " + version)
            for destination in OVERLAY:
                require(destination not in lock["overlay_sha256"] and destination not in lock["server_overlay_sha256"],
                        "lock overlay collision " + destination)
                require("overlay/" + destination not in server.namelist()
                        and prefix + "overlay/" + destination not in client.namelist(), "archive collision " + destination)
            require(MANUAL + "categories/operations.json" in lock["overlay_sha256"], "operations category " + version)
            script = "overlay/" + SIMPLY_JS[0]
            require(digest(server.read(script)) == SIMPLY_JS[1] == digest(client.read(prefix + script)),
                    "project Simply Swords script " + version)
            sai = json.loads(server.read("overlay/" + SAI_REFIT))
            require(sai["template"] == {"item": STEEL} and sai["type"] == "minecraft:smithing_transform",
                    "same template as the integrated Sai refit " + version)
            ids = recipe_ids(server.namelist(), "overlay/") | recipe_ids(client.namelist(), prefix + "overlay/")
            require(not ids & ours, "recipe ID collision " + version)
            configs = sorted(name for name in server.namelist() if name.startswith("overlay/config/simplyswords")
                             and not name.endswith("/"))
            require(configs == ["overlay/" + SIMPLY_CONFIG[0]]
                    and digest(server.read(configs[0])) == SIMPLY_CONFIG[1]
                    == digest(client.read(prefix + "overlay/" + SIMPLY_CONFIG[0])), "Simply Swords config " + version)
            loot = server.read(configs[0])
            require(b"disabledUniqueWeaponLoot = []" in loot and not WATCHED.search(loot),
                    "Simply Swords config disables none of the refit types " + version)
            for name in server.namelist():
                require(not name.endswith(BLOCK_RECIPE), "overlay overrides the Block of Diamond " + name)
                if name.endswith(".jar"):
                    with ZipFile(io.BytesIO(server.read(name))) as jar:
                        require(BLOCK_RECIPE not in jar.namelist(), "packaged JAR overrides the Block of Diamond " + name)
                elif name.startswith("overlay/") and name.endswith(".js"):
                    require(b"minecraft:diamond_block" not in server.read(name), "KubeJS touches the Block of Diamond " + name)
            require(not any(name.endswith(BLOCK_RECIPE) for name in client.namelist()), "client overlay block " + version)
            for row in lock["additions"] + lock["replacements"]:
                filename = row.get("cache_filename", row["filename"])
                if any(name.endswith("/" + filename) for name in server.namelist()):
                    continue
                path = workspace / ("downloads/candidates/" + filename)
                if not path.exists():
                    path = workspace / (SUPPLEMENT_DIR + filename)
                with ZipFile(pin_file(path, row["sha256"])) as jar:
                    require(BLOCK_RECIPE not in jar.namelist(), "addition overrides the Block of Diamond " + filename)
            for archive, root in ((server, "overlay/"), (client, prefix + "overlay/")):
                for name in archive.namelist():
                    if not name.startswith(root) or not name.endswith((".json", ".js", ".snbt", ".toml", ".mcmeta")):
                        continue
                    body = archive.read(name)
                    if WATCHED.search(body):
                        require(KNOWN_MENTIONS.get(name[len(root):]) == digest(body), "existing overlay touches " + name)
                    if name.endswith(".js"):
                        require(b"simplyswords" not in body or name == root + SIMPLY_JS[0],
                                "another KubeJS script changes Simply Swords " + name)
                        require(not any(f"'{rid}'".encode() in body or f'"{rid}"'.encode() in body for rid in ours)
                                and b"component_steel" not in body, "KubeJS collision " + name)
                    if name.endswith(".json") and b"smithing_transform" in body:
                        require(json.loads(body).get("base", {}).get("item") not in bases, "competing smithing " + name)
            evidence[version] = {"client_sha256": client_sha, "server_sha256": server_sha, "lock_sha256": lock_sha}
        print("PASS exact pair, providers and no collisions", version, flush=True)
    return evidence


def verify_native(workspace):
    witness, costs = {}, {}
    with ZipFile(pin_file(workspace / SIMPLY[0], SIMPLY[1])) as jar:
        require(not any(name.startswith(f"data/{NAMESPACE}/") for name in jar.namelist()), "provider namespace collision")
        for kind in TYPES:
            loaded = {}
            for tier in ("iron", "diamond", "netherite"):
                name = f"data/simplyswords/recipe/{tier}_{kind}.json"
                body = jar.read(name)
                witness[name] = digest(body)
                loaded[tier] = json.loads(body)
            iron, diamond, netherite = loaded["iron"], loaded["diamond"], loaded["netherite"]
            require(iron["type"] == diamond["type"] == "minecraft:crafting_shaped"
                    and iron["pattern"] == diamond["pattern"], "matching native crafts " + kind)
            material = {key for key, value in diamond["key"].items() if value == {"item": "minecraft:diamond"}}
            require(len(material) == 1 and iron["key"][next(iter(material))] == {"item": "minecraft:iron_ingot"}
                    and diamond["result"] == {"id": f"simplyswords:diamond_{kind}", "count": 1},
                    "diamonds replace the iron ingots " + kind)
            count = "".join(diamond["pattern"]).count(next(iter(material)))
            require(1 < count < DIAMONDS_PER_BLOCK, "a Block of Diamond exceeds the fresh cost " + kind)
            costs[kind] = count
            require(netherite["type"] == "minecraft:smithing_transform"
                    and netherite["base"] == {"item": f"simplyswords:diamond_{kind}"}
                    and netherite["template"] == {"item": "minecraft:netherite_upgrade_smithing_template"},
                    "native Netherite upgrade continues the line " + kind)
    with ZipFile(pin_file(workspace / UPSTREAM[0], UPSTREAM[1])) as archive:
        ie_bytes = archive.read(IE_JAR)
        require(digest(ie_bytes) == BASELINE[IE_JAR], "Immersive Engineering JAR inside upstream archive")
        require(not any(name.startswith("config/simplyswords") for name in archive.namelist()),
                "upstream ships no Simply Swords config")
        for name in archive.namelist():
            require(not name.endswith(BLOCK_RECIPE), "upstream file overrides the Block of Diamond " + name)
            if name.startswith("kubejs/") and name.endswith(".js"):
                body = archive.read(name)
                require(not WATCHED.search(body) and b"component_steel" not in body and b"simplyswords" not in body,
                        "upstream KubeJS changes the refit route " + name)
                if b"minecraft:diamond_block" in body:
                    require(UPSTREAM_BLOCK_USERS.get(name) == digest(body), "upstream KubeJS touches the block " + name)
            elif name.startswith("mods/") and name.endswith(".jar"):
                with ZipFile(io.BytesIO(archive.read(name))) as jar:
                    require(BLOCK_RECIPE not in jar.namelist(), "upstream JAR overrides the Block of Diamond " + name)
    with ZipFile(io.BytesIO(ie_bytes)) as jar:
        for name, expected in IE_NATIVE.items():
            require(digest(jar.read(name)) == expected, "IE witness " + name)
            witness[name] = expected
        native = json.loads(jar.read(IE_RECIPES + "crafting/component_steel.json"))
        require(native["pattern"] == ["i i", " c ", "i i"] and native["result"] == {"count": 1, "id": STEEL},
                "Steel Mechanical Component: four steel plates and one copper ingot")
    print("PASS native Simply Swords and Immersive Engineering data; fresh diamonds per weapon", costs, flush=True)
    return witness, costs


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
    parser.add_argument("--output", type=Path, default=None, help="default: testing/claude-lead216-weapons")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    output = (args.output or workspace / "testing/claude-lead216-weapons").resolve()
    files = verify_sources(workspace)
    pairs = verify_pairs(workspace)
    witness, costs = verify_native(workspace)
    artifact = write_artifact(output, files)
    evidence = {
        "component": COMPONENT, "requirements": ["COMBAT-01"],
        "recipe_ids": sorted(f"{NAMESPACE}:refit_iron_{kind}" for kind in TYPES),
        "overlay_sha256": {name: digest(files[name]) for name in OVERLAY},
        "plan_sha256": digest((SOURCE / "proposed-plan.json").read_bytes()),
        "artifact": {"name": ARTIFACT, "sha256": digest(artifact.read_bytes())},
        "integrated_214_pairs": pairs, "upstream_server_sha256": UPSTREAM[1], "baseline": BASELINE,
        "simply_swords_jar_sha256": SIMPLY[1], "native_witness_sha256": witness,
        "fresh_diamonds_per_weapon": costs,
        "refit_cost": "1 Steel Mechanical Component + 1 Block of Diamond (9 diamonds) + the iron weapon",
        "runtime": "not launched (testing hold)",
    }
    (output / "verify-evidence.json").write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    print("PASS artifact", artifact, evidence["artifact"]["sha256"], flush=True)


if __name__ == "__main__":
    main()
