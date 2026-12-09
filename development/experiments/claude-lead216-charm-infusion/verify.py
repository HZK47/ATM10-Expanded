"""Static verification of the Potion Charm permanence bound against the exact Integrated.215 archives.

Run from the workspace root: py -3.13 -B development/experiments/claude-lead216-charm-infusion/verify.py
Reads only. Writes testing/claude-lead216-charm-infusion/verification.json. No Minecraft launch.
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

OUT = ROOT / "testing/claude-lead216-charm-infusion"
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
APO = MODS / "Apotheosis-1.21.1-8.9.0.jar"
AA = next(MODS.glob("ApothicAttributes-1.21.1-*.jar"))
PACK = "config/openloader/packs/atmx_charm_permanence_bound"
TAG = PACK + "/data/apotheosis/tags/potion/potion_charm_blacklist.json"
PREFIXES = {"server": "overlay/", "client": "overrides/atm10-expanded/overlay/"}
KEY = "claude-lead216-charm-infusion"
V = "minecraft:"
# Classification of every charm-eligible potion in the package. FINITE: the two existing components pay durability
# or decline infusion. BLOCKED: this tag. UTILITY: permanence permitted by the existing design (no damage, defense,
# flight or experience effect). INERT: harmful, instant or effect-less, a charm of it grants nothing to the wearer.
FINITE = {V + p for p in ("regeneration", "long_regeneration", "strong_regeneration", "fire_resistance", "long_fire_resistance")} | \
    set()
BLOCKED = {V + p for p in ("strength", "long_strength", "strong_strength", "turtle_master", "long_turtle_master", "strong_turtle_master")} | \
    {"apothic_attributes:" + p for p in ("flying", "long_flying", "extra_long_flying", "vitality", "long_vitality", "strong_vitality",
                                          "knowledge", "long_knowledge", "strong_knowledge",
                                          "resistance", "long_resistance", "strong_resistance",
                                          "absorption", "long_absorption", "strong_absorption")}
UTILITY = {V + p for p in ("night_vision", "long_night_vision", "invisibility", "long_invisibility", "leaping", "long_leaping",
                           "strong_leaping", "swiftness", "long_swiftness", "strong_swiftness", "water_breathing",
                           "long_water_breathing", "luck", "slow_falling", "long_slow_falling")} | \
    {"apothic_attributes:" + p for p in ("haste", "long_haste", "strong_haste")}
INERT = {V + p for p in ("water", "mundane", "thick", "awkward", "healing", "strong_healing", "harming", "strong_harming", "poison",
                         "long_poison", "strong_poison", "slowness", "long_slowness", "strong_slowness", "weakness", "long_weakness",
                         "wind_charged", "weaving", "oozing", "infested")} | \
    {"apothic_attributes:" + p for p in ("fatigue", "long_fatigue", "strong_fatigue", "grievous", "long_grievous", "strong_grievous",
                                          "sundering", "long_sundering", "strong_sundering", "wither", "long_wither", "strong_wither",
                                          "levitation")}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def main():
    tag_raw = (HERE / TAG).read_bytes()
    tag = json.loads(tag_raw)
    require(tag["replace"] is False and set(tag["values"]) == BLOCKED and len(tag["values"]) == len(BLOCKED), "Tag content differs")
    classes = [FINITE, BLOCKED, UTILITY, INERT]
    require(sum(len(c) for c in classes) == len(set().union(*classes)), "Classes overlap")

    with ZipFile(APO) as jar:
        native = json.loads(jar.read("data/apotheosis/tags/potion/potion_charm_blacklist.json"))
        infusion = json.loads(jar.read("data/apotheosis/recipe/infusion/potion_charm.json"))
        cls = jar.read("dev/shadowsoffire/apotheosis/compat/enchanting/CharmInfusionRecipe.class")
        item = jar.read("dev/shadowsoffire/apotheosis/item/PotionCharmItem.class")
        crafting = jar.read("dev/shadowsoffire/apotheosis/recipe/PotionCharmRecipe.class")
    require(native["values"] == [], "Native blacklist not empty")
    require(infusion["type"] == "apotheosis:potion_charm_infusion", "Infusion type differs")
    require(b"isValidPotion" in cls and b"UNBREAKABLE" in cls and b"POTION_CHARM_BLACKLIST" in item and b"isValidPotion" in crafting,
            "Provider blacklist wiring not as read")
    # every apothic potion named in brewing mixes is classified
    with ZipFile(AA) as jar:
        names = set()
        for n in jar.namelist():
            if "brewing_mixes/" in n and n.endswith(".json"):
                d = json.loads(jar.read(n))
                names |= {d["from"], d["to"]}
    apothic = {n for n in names if n.startswith("apothic_attributes:")}
    known = set().union(*classes)
    require(apothic <= known, f"Unclassified Apothic potions: {sorted(apothic - known)}")
    # everything effectful beyond the finite and utility sets is blocked: BLOCKED + FINITE + UTILITY + INERT is the whole list
    permanent_allowed = sorted(UTILITY)

    proposal = json.loads((HERE / "proposed-plan.json").read_bytes())
    comp = proposal["components"][KEY]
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
                clash = [n for n in archive.namelist() if "potion_charm_blacklist" in n.casefold() or "atmx_charm_permanence_bound" in n.casefold()]
                require(not clash, f"Blacklist or pack already present {label}: {clash}")
                for n in archive.namelist():
                    if n.startswith(prefix) and n.endswith(".json") and b"potion_charm" in archive.read(n) and "recipe/infusion" in n:
                        raise ValueError(f"Existing infusion recipe override {label}: {n}")
        candidate = load_plan(plan)
        require(KEY not in candidate["components"], "Component already selected")
        for need in ("finite-combat-buff-sources", "finite-fire-resistance-charms"):
            report.setdefault("_finite_components_selected_" + need, {})[plan] = need in candidate["components"]
        candidate["components"].update(proposal["components"])
        built_client, built_server, _ = compose(candidate, "0.1.0-dev.scratch-verify.charm", sorted(candidate["components"]))
        for dest in destinations:
            source = ROOT / next(r["source"] for r in comp["overlays"] if r["destination"] == dest)
            require(built_client["overrides/atm10-expanded/overlay/" + dest] == built_server["overlay/" + dest] == source.read_bytes(),
                    f"Composed overlay differs: {dest}")
        report[plan] = {"receipt_sha256": receipt_sha, "client_zip": client_sha, "server_zip": server_sha, "static_result": "PASS"}
        print("PASS", plan, flush=True)

    OUT.mkdir(parents=True, exist_ok=True)
    result = {"status": "STATIC_VERIFICATION_PASSED", "runtime": "NOT RUN", "requirement": "MAGIC-01, ALCH-01",
              "tag_sha256": sha256(tag_raw).hexdigest(), "proposal_sha256": sha256((HERE / "proposed-plan.json").read_bytes()).hexdigest(),
              "classes": {"finite": sorted(FINITE), "blocked": sorted(BLOCKED), "utility_permanent_allowed": permanent_allowed,
                          "inert": sorted(INERT)}, "variants": report}
    (OUT / "verification.json").write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(sha256((OUT / "verification.json").read_bytes()).hexdigest(), "verification.json")


if __name__ == "__main__":
    main()
