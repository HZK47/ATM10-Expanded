"""Static verification of the Eidolon Trailblazer Draught against the exact Integrated.211 archives.

Run from the workspace root: py -3.13 -B development/experiments/claude-lead211-magic-eidolon-trailblazer/verify.py
Reads only. Writes testing/claude-lead211-magic/verification.json. No Minecraft launch.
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
from build_release import locked_jars

OUT = ROOT / "testing/claude-lead211-magic"
PLAN = "integrated-development-candidate-211"
PIN = {  # variant plan stem -> (receipt sha256, client zip sha256, server zip sha256, shared lock sha256)
    PLAN: ("ea3597288b0d6ada1c379265baffa6e4b59c9e6fbfefadee403acfd128d28e7b",
           "34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba",
           "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb",
           "36bd9e7ea135bc1794ad3da06f30a75676f746bef78442060726a830c2415b03"),
    PLAN + "-stellar-1": ("4e699cff4745ae38f68e435939a9fcfe3f7dd2cd05aaac4d165848ac3e253486",
           "d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab",
           "c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43",
           "3dc382d8910c96741c3279bcc1f17a6726eceab34fab666a4f01705919ab997c"),
    PLAN + "-mobility-1": ("9838f0d80cf40d2f0437bcc11ed3a3023dbacc1cd5491eb65453952553e30bb9",
           "1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d",
           "563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138",
           "337a5af1d7a9b56e51775fca0a9efe29e8471c3c75a114feae69f0ba26eb875c"),
    PLAN + "-skyfall-1": ("ee29a8c24fd0f7e5567223484b76364689134a00f883bf9bfefe91a23d7d8c47",
           "75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b",
           "0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5",
           "7fa884cfd47dc989f38a621ae28f271135293eed6f02766f8c9dcd0eb16f57aa"),
}
EIDOLON = "eidolon_repraised-1.21.1-0.5.0.9.jar"
EIDOLON_SHA = "32ccfcd3e5de61679eecd17a67063735924eff35d4c9da7b6e5e2b0a2cfe0f54"
PUBLISHER = ROOT / "downloads/candidates" / EIDOLON
PACK = "config/openloader/packs/atmx_eidolon_trailblazer"
RECIPE = PACK + "/data/atmx_eidolon_trailblazer/recipe/trailblazer_draught.json"
GUIDE = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/eidolon_trailblazer_draught.json"
PREFIXES = {"server": "overlay/", "client": "overrides/atm10-expanded/overlay/"}
PYLONS_THRESHOLD_TICKS = 1200


def digest(raw):
    return sha256(raw).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def signature(recipe):
    """Step signature: per step the stirs and the sorted ingredient identity."""
    return [(step.get("stirs", 0), sorted(json.dumps(i, sort_keys=True) for i in step.get("items", [])) + [json.dumps({k: v for k, v in step.items() if k != "stirs"}, sort_keys=True)]) for step in recipe["steps"]]


def main():
    recipe_raw = (HERE / RECIPE).read_bytes()
    recipe = json.loads(recipe_raw)
    ours = signature(recipe)
    effects = recipe["result"]["components"]["minecraft:potion_contents"]["custom_effects"]
    require(recipe["type"] == "eidolon_repraised:crucible" and len(effects) == 2
            and {e["id"] for e in effects} == {"minecraft:speed", "minecraft:jump_boost"}
            and all(e["amplifier"] == 0 and 0 < e["duration"] < PYLONS_THRESHOLD_TICKS for e in effects),
            "Effects must be two level-I effects below the Pylons threshold")

    # Publisher template: same recipe type and Enchanted Ash two-stir step shape as native Crucible recipes.
    require(digest(PUBLISHER.read_bytes()) == EIDOLON_SHA, "Eidolon publisher JAR bytes differ")
    with ZipFile(PUBLISHER) as jar:
        publisher_crucibles = {}
        for name in jar.namelist():
            if name.startswith("data/eidolon_repraised/recipe/") and name.endswith(".json"):
                data = json.loads(jar.read(name))
                if data.get("type") == "eidolon_repraised:crucible":
                    publisher_crucibles[name] = data
        require(len(publisher_crucibles) >= 10, "Publisher Crucible recipes not found")
        require("data/eidolon_repraised/recipe/gilding_melon.json" in publisher_crucibles, "Template recipe missing")
        for name, data in publisher_crucibles.items():
            require(signature(data) != ours, f"Duplicate of publisher Crucible recipe {name}")
        require(all(s.get("stirs", 0) in (0, 1, 2) for s in recipe["steps"]), "Unexpected stirs")

    guide = json.loads((HERE / GUIDE).read_bytes())
    require(guide["category"] == "atm10expanded:operations" and len(guide["pages"]) == 3, "Guide shape differs")
    proposal = json.loads((HERE / "proposed-plan.json").read_bytes())
    require(proposal["parent"] == {"version": "0.1.0-preview.20",
            "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
            "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}, "Parent pins differ")
    comp = proposal["components"]["eidolon-trailblazer-draught"]
    destinations = {row["destination"] for row in comp["overlays"]}
    require(destinations == {PACK + "/pack.mcmeta", RECIPE, GUIDE}, "Overlay set differs")

    report = {}
    for plan, (receipt_sha, client_sha, server_sha, lock_sha) in PIN.items():
        receipt_raw = (ROOT / f"reference/audits/{plan}.json").read_bytes()
        require(digest(receipt_raw) == receipt_sha, f"Receipt changed: {plan}")
        receipt = json.loads(receipt_raw)
        directory = ROOT / receipt["archive_directory"]
        require(receipt["archive_sha256"] == {"ATM10-Expanded-Client.zip": client_sha, "ATM10-Expanded-Server.zip": server_sha}
                and receipt["shared_lock_sha256"] == lock_sha, f"Receipt archive hashes differ: {plan}")
        names = {}
        with ZipFile(directory / "ATM10-Expanded-Client.zip") as client, ZipFile(directory / "ATM10-Expanded-Server.zip") as server:
            for label, path in (("client", directory / "ATM10-Expanded-Client.zip"), ("server", directory / "ATM10-Expanded-Server.zip")):
                require(digest(path.read_bytes()) == (client_sha if label == "client" else server_sha), f"{label} ZIP hash differs: {plan}")
            lock = json.loads(server.read("release-lock.json"))
            require(digest(server.read("release-lock.json")) == lock_sha, f"Lock hash differs: {plan}")
            provider = [row for row in lock["additions"] if row["filename"] == EIDOLON]
            require(len(provider) == 1 and provider[0]["sha256"] == EIDOLON_SHA and provider[0]["client"] and provider[0]["server"],
                    f"Eidolon not selected on both sides: {plan}")
            require({"eidolon-ritual-utility", "field-manual"} <= set(lock["development_candidate"]["components"]),
                    f"Dependencies missing: {plan}")
            for label, archive in (("server", server), ("client", client)):
                prefix = PREFIXES[label]
                members = {n.casefold() for n in archive.namelist()}
                for dest in destinations:
                    require((prefix + dest).casefold() not in members, f"Overlay collision {label}: {dest}")
                require(not any(("/atmx_eidolon_trailblazer/" in n.casefold() or "trailblazer_draught" in n.casefold())
                                for n in archive.namelist()), f"Trailblazer id or pack already present {label}")
                crucibles = 0
                for n in archive.namelist():
                    if n.startswith(prefix) and "/recipe/" in n and n.endswith(".json"):
                        raw = archive.read(n)
                        if b"eidolon_repraised:crucible" in raw:
                            crucibles += 1
                            require(signature(json.loads(raw)) != ours and b"Trailblazer" not in raw,
                                    f"Overlay Crucible duplicate {n}")
                names[label] = crucibles
        # Compose in memory on the exact variant plan, then compare overlay bytes on both sides.
        candidate = load_plan(plan)
        require("eidolon-trailblazer-draught" not in candidate["components"], "Component already selected")
        candidate["components"].update(proposal["components"])
        built_client, built_server, built_lock = compose(candidate, "0.1.0-dev.scratch-verify.trailblazer", sorted(candidate["components"]))
        for dest in destinations:
            source = ROOT / next(row["source"] for row in comp["overlays"] if row["destination"] == dest)
            require(built_client["overrides/atm10-expanded/overlay/" + dest] == built_server["overlay/" + dest] == source.read_bytes(),
                    f"Composed overlay differs: {dest}")
        require(locked_jars(built_lock) == locked_jars(lock), f"Provider set changed: {plan}")
        report[plan] = {"receipt_sha256": receipt_sha, "client_zip": client_sha, "server_zip": server_sha,
                        "lock_sha256": lock_sha, "existing_overlay_crucible_recipes": names, "static_result": "PASS"}
        print("PASS", plan, flush=True)

    OUT.mkdir(exist_ok=True)
    result = {"status": "STATIC_VERIFICATION_PASSED", "runtime": "NOT RUN", "requirement": "MAGIC-01",
              "recipe_id": "atmx_eidolon_trailblazer:trailblazer_draught", "recipe_sha256": digest(recipe_raw),
              "guide_sha256": digest((HERE / GUIDE).read_bytes()), "proposal_sha256": digest((HERE / "proposed-plan.json").read_bytes()),
              "publisher_crucible_recipes_checked": len(publisher_crucibles), "variants": report}
    (OUT / "verification.json").write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(digest((OUT / "verification.json").read_bytes()), "verification.json")


if __name__ == "__main__":
    main()
