"""Static verification of the Eternal Stella charm bound against the exact Integrated.215 archives.

Run from the workspace root: py -3.13 -B development/experiments/claude-lead216-magic/verify.py
Reads only. Writes testing/claude-lead216-magic/verification.json. No Minecraft launch.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_candidate import compose, load_plan

OUT = ROOT / "testing/claude-lead216-magic"
PLAN = "integrated-development-candidate-215"
PIN = {  # variant -> (receipt sha256, client zip sha256, server zip sha256, shared lock sha256)
    PLAN: ("7f963c745d626f8c8f242926577563369a332ac089b09fc2538403218fdad00e",
           "a62504cb0ca37b52b94c83ac48688f9ef9700001d9831ff4a0772f2db621a750",
           "0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6",
           "138e9129f8ac9d5671a79ff5a30d3662cef75d23fdd1c95f14ff648a0753b90b"),
    PLAN + "-mobility-1": ("e3d4d835095b66836da3ef45256f2f3c2acb3283df3f0ddce9ccc516c643b389",
           "4632884a4a06848617a2575df08a3f69e5e1aab8b5741c6f0f5850169792efd8",
           "3ffbb3141e683381266838d7e6ec80b402e6659253f42f584c6689e9a2347e35",
           "06a6a805680b218ef87fbd9a26db9c62d5d4dcc52e0db808c2d35206dee6b532"),
    PLAN + "-skyfall-1": ("1964a6ec9dbfcdab3bd25e09ac8d347f32a1e91ae6da9f253492563d0dd4e78f",
           "b318f6670a880ab0b2b26af220cbea21e632efa886e23febb2f73c7e9e26f561",
           "02524ef6c7be3fe79a0bcf6247955541636909936dfbbe226e1707061f23a3a7",
           "6636df1eaeba59e3efb3d429bcaeb3443ba074d956aa107cb6dd275fc39372a6"),
    PLAN + "-stellar-1": ("02f264a2c29fdeb4d7180a6a8a5ab47be40a7661a6777f593a168e3d9d3cd250",
           "189734a6f50ef71577c65dcd2296981057e30127bc9a7af91fb30377a5a8d94f",
           "28422626d75715f5cfbf6ea1168cb1622053438435dc75c379a04e66dbf7ef8f",
           "73b1b0cc6818dd85939e6a2ef105f3ea8598a82226709021093e7211fad99731"),
}
MODS = ROOT / "downloads/ServerFiles-8.6/mods"
FA = MODS / "forbidden_arcanus-1.21.1-2.6.2.jar"
APO = MODS / "Apotheosis-1.21.1-8.9.0.jar"
PACK = "config/openloader/packs/atmx_eternal_charm_bound"
TAG = PACK + "/data/forbidden_arcanus/tags/item/modifier/eternal_incompatible.json"
PREFIXES = {"server": "overlay/", "client": "overrides/atm10-expanded/overlay/"}
RITUAL = ROOT / "downloads/ServerFiles-8.6/kubejs/data/forbidden_arcanus/forbidden_arcanus/hephaestus_forge/ritual/eternal_stella.json"


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def main():
    tag_raw = (HERE / TAG).read_bytes()
    tag = json.loads(tag_raw)
    require(tag == {"replace": False, "values": ["apotheosis:potion_charm"]}, "Tag content differs")

    with ZipFile(FA) as jar:
        native_tag = json.loads(jar.read("data/forbidden_arcanus/tags/item/modifier/eternal_incompatible.json"))
        modifier = json.loads(jar.read("data/forbidden_arcanus/forbidden_arcanus/item_modifier/eternal.json"))
        smithing = json.loads(jar.read("data/forbidden_arcanus/recipe/smithing/apply_eternal_modifier.json"))
    require(native_tag["values"] == ["minecraft:elytra"], "Native tag changed")
    require(modifier["incompatible_items"] == "#forbidden_arcanus:modifier/eternal_incompatible", "Modifier does not read the tag")
    require(modifier["components_to_remove"] == ["minecraft:damage", "minecraft:max_damage"], "Modifier effect differs")
    require(smithing["modifier"] == "forbidden_arcanus:eternal", "Smithing recipe differs")
    with ZipFile(APO) as jar:
        require("data/apotheosis/recipe/potion_charm.json" in jar.namelist()
                and "assets/apotheosis/models/item/potion_charm.json" in jar.namelist(), "Potion charm item missing")
        infusion = json.loads(jar.read("data/apotheosis/recipe/infusion/potion_charm.json"))
    ritual = json.loads(RITUAL.read_bytes())
    require(ritual["result"]["result_item"]["id"] == "forbidden_arcanus:eternal_stella" and ritual["forge_tier"] == 3
            and ritual["main_ingredient"] == {"item": "allthemodium:allthemodium_ingot"}, "Stella route differs")

    proposal = json.loads((HERE / "proposed-plan.json").read_bytes())
    comp = proposal["components"]["claude-lead216-magic"]
    destinations = {row["destination"] for row in comp["overlays"]}
    require(destinations == {PACK + "/pack.mcmeta", TAG}, "Overlay set differs")

    report = {}
    for plan, (receipt_sha, client_sha, server_sha, lock_sha) in PIN.items():
        receipt_raw = (ROOT / f"reference/audits/{plan}.json").read_bytes()
        require(sha256(receipt_raw).hexdigest() == receipt_sha, f"Receipt changed: {plan}")
        receipt = json.loads(receipt_raw)
        directory = ROOT / receipt["archive_directory"]
        require(receipt["archive_sha256"] == {"ATM10-Expanded-Client.zip": client_sha, "ATM10-Expanded-Server.zip": server_sha}
                and receipt["shared_lock_sha256"] == lock_sha, f"Receipt archive hashes differ: {plan}")
        for label, name, want in (("client", "ATM10-Expanded-Client.zip", client_sha), ("server", "ATM10-Expanded-Server.zip", server_sha)):
            require(sha256((directory / name).read_bytes()).hexdigest() == want, f"{label} ZIP hash differs: {plan}")
        with ZipFile(directory / "ATM10-Expanded-Client.zip") as client, ZipFile(directory / "ATM10-Expanded-Server.zip") as server:
            for label, archive in (("server", server), ("client", client)):
                prefix = PREFIXES[label]
                low = {n.casefold() for n in archive.namelist()}
                for dest in destinations:
                    require((prefix + dest).casefold() not in low, f"Overlay collision {label}: {dest}")
                clash = [n for n in archive.namelist() if "eternal_incompatible" in n.casefold() or "atmx_eternal_charm_bound" in n.casefold()]
                require(not clash, f"Tag or pack already present {label}: {clash}")
                # no overlay already edits the Eternal modifier, Stella ritual or smithing recipe
                for n in archive.namelist():
                    if n.startswith(prefix) and n.endswith(".json") and ("forbidden_arcanus" in n or "kubejs/data" in n):
                        raw = archive.read(n)
                        require(b"forbidden_arcanus:eternal" not in raw, f"Existing Eternal edit {label}: {n}")
        candidate = load_plan(plan)
        require("claude-lead216-magic" not in candidate["components"], "Component already selected")
        candidate["components"].update(proposal["components"])
        built_client, built_server, _ = compose(candidate, "0.1.0-dev.scratch-verify.eternal", sorted(candidate["components"]))
        for dest in destinations:
            source = ROOT / next(r["source"] for r in comp["overlays"] if r["destination"] == dest)
            require(built_client["overrides/atm10-expanded/overlay/" + dest] == built_server["overlay/" + dest] == source.read_bytes(),
                    f"Composed overlay differs: {dest}")
        report[plan] = {"receipt_sha256": receipt_sha, "client_zip": client_sha, "server_zip": server_sha, "static_result": "PASS"}
        print("PASS", plan, flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    result = {"status": "STATIC_VERIFICATION_PASSED", "runtime": "NOT RUN", "requirement": "MAGIC-01, ALCH-01",
              "tag_sha256": sha256(tag_raw).hexdigest(), "proposal_sha256": sha256((HERE / "proposed-plan.json").read_bytes()).hexdigest(),
              "native_tag_values": native_tag["values"], "stella_route": ritual, "apotheosis_infusion_recipe_type": infusion.get("type"),
              "variants": report}
    (OUT / "verification.json").write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(sha256((OUT / "verification.json").read_bytes()).hexdigest(), "verification.json")


if __name__ == "__main__":
    main()
