"""Write the lead216 Spider-chain component_replacements proposals and check them against Integrated.215.

Run from development/tools is not needed: py -3.13 -B development/experiments/claude-lead216-spider-chain/make_plans.py
Each proposal replaces existing component keys only; previous_sha256 comes from the composed 215 plan of that variant.
"""
from copy import deepcopy
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
import build_candidate as bc  # noqa: E402

PARENT = {"version": "0.1.0-preview.20",
          "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
          "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
VARIANTS = {"": "", "-mobility-1": "-mobility-1", "-skyfall-1": "-skyfall-1", "-stellar-1": "-stellar-1"}
AUTH_SRC = "development/experiments/claude-lead216-spider-chain/authority"
CONS_SRC = "development/experiments/claude-lead216-spider-chain/consumers"
CONS = json.loads((ROOT / "testing/claude-lead216-spider-chain/consumers/verification.json").read_bytes())
AUTH = json.loads((ROOT / "testing/claude-lead216-spider-chain/authority/verification.json").read_bytes())

STAGE12 = {"physical-spawn-authority": ("atmxspawnadmission", {
    "version": "0.4.2", "path": "testing/claude-lead216-spider-chain/authority/" + AUTH["artifact"],
    "sha256": AUTH["artifact_sha256"], "source": AUTH_SRC})}
KEYS = {"atmxignisrematch": "paid-ignis-rematch", "atmxspawnertiers": "enrolled-spawner-tiers",
        "atmxduplicatorpaid": "industrial-paid-mob-duplicator", "atmxapothicconversion": "apothic-zombie-conversion-custody",
        "atmxmanagedmobcustody": "managed-mob-tool-custody", "atmxapothicstray": "apothic-skeleton-conversion-custody",
        "atmxharbingeremp": "harbinger-emp-commission", "atmxhnnmaterializer": "paid-ordinary-zombie"}
for mod, key in KEYS.items():
    rec = CONS["metadata_successors"][mod]
    STAGE12[key] = (mod, {"version": rec["version"], "path": rec["path"], "sha256": rec["sha256"], "source": CONS_SRC})


MAT = json.loads((ROOT / "testing/claude-lead216-spider-chain/materializer/verification.json").read_bytes())
BRIDGE = json.loads((HERE / "materializer/bridge.json").read_bytes())
STAGE3 = dict(STAGE12)
STAGE3["paid-ordinary-zombie"] = ("atmxhnnmaterializer", {
    "version": "0.1.11", "path": "testing/claude-lead216-spider-chain/materializer/" + MAT["artifact"],
    "sha256": MAT["artifact_sha256"], "source": "development/experiments/claude-lead216-spider-chain/materializer"})
EXTRA_DEPENDS = {"paid-ordinary-zombie": "defective-spider-outcomes"}


def replacement(components, key, mod, new, extra_depends=None):
    previous = components[key]
    definition = deepcopy(previous)
    if extra_depends:
        definition["depends_on"] = [*definition.get("depends_on", []), extra_depends]
    rows = [row for row in definition["compiled"] if row["mod_id"] == mod]
    assert len(rows) == 1, (key, mod)
    rows[0].update(new)
    bc.compiled_addition(rows[0])  # exact mod id, version and SHA-256 of the JAR on disk
    return {"previous_sha256": bc.hash_bytes(bc.encode_json(previous)), "definition": definition}


def write_bridge():
    composed = bc.load_plan("integrated-development-candidate-215")
    assert "defective-spider-outcomes" not in composed["components"]
    zombie = composed["components"]["defective-zombie-outcomes"]
    entry = {"mod_id": BRIDGE["mod_id"], "version": BRIDGE["version"], "path": BRIDGE["path"],
             "source": "development/experiments/claude-lead211-defective-spider", "side": "server", "sha256": BRIDGE["sha256"]}
    bc.compiled_addition(entry)
    plan = {"name": "ATM10 Expanded Defective Spider Outcomes (proposed, 215 base)", "parent": PARENT,
            "components": {"defective-spider-outcomes": {
                "depends_on": ["defective-zombie-outcomes"], "requires": {"placebo": "9.9.4"}, "compiled": [entry],
                "requires_inherited_publishers": {"hostilenetworks": {
                    "version": "6.6.0", "release_version": "1.21.1-6.6.0",
                    "sha256": "e001ae03bf41c033c7fed28980ea1076d75086a4e5292e37627969cbaa5a26d6"}}}}}
    path = HERE / "proposed-plan-spider-bridge.json"
    path.write_text(json.dumps(plan, indent=2) + chr(10), encoding="utf-8", newline=chr(10))
    print(path.name, "new component defective-spider-outcomes")


def write(stage, name, title):
    for variant in VARIANTS:
        base = "integrated-development-candidate-215" + variant
        composed = bc.load_plan(base)
        plan = {"name": f"{title} (proposed, 215{variant} base)", "parent": PARENT, "plans": [base],
                "component_replacements": {key: replacement(composed["components"], key, mod, new,
                                                            EXTRA_DEPENDS.get(key) if stage is STAGE3 else None)
                                           for key, (mod, new) in stage.items()}}
        # replay exactly like build_candidate.load_plan
        for key, rep in plan["component_replacements"].items():
            assert bc.hash_bytes(bc.encode_json(composed["components"][key])) == rep["previous_sha256"]
        path = HERE / f"{name}{variant}.json"
        path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8", newline="\n")
        print(path.name, len(plan["component_replacements"]), "replacements")


if __name__ == "__main__":
    write(STAGE12, "superseded-plan-authority", "ATM10 Expanded spawn authority 0.4.2 with dependent metadata successors")
    write(STAGE3, "proposed-plan-spider", "ATM10 Expanded paid Spider route: authority 0.4.2, dependents and materializer 0.1.11")
    write_bridge()
