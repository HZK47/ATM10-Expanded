"""Compose each exact Integrated.214 plan in memory with the proposed Wither Ward and compare with the packages.

Run from the workspace root: py -3.13 -B development/experiments/claude-lead216-gear03/compose_check.py
Proves the overlay destinations are free, every packaged overlay stays byte-identical (including the
armor-ward Field Manual entry), and no JAR changes. Writes testing/claude-lead216-gear03/compose-check.json.
"""

from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_candidate import compose, load_plan  # noqa: E402
from build_release import locked_jars  # noqa: E402

COMPONENT = "claude-lead216-gear03-wither-ward"
PACKAGES = {  # plan -> (version, client, server)
    "integrated-development-candidate-214": ("0.1.0-dev.integrated.214",
        "e40f594ba898d3a86a94536f1007456fa3713655c463aeeaa83c35e54a8f469b",
        "a6d52cff4e0c2c1d726481c5c4589824997984c7d73e72faa2e02f006b83fcfd"),
    "integrated-development-candidate-214-mobility-1": ("0.1.0-dev.integrated.214-mobility.1",
        "cb815c7bb2c61ea7815d59abd27d72d6505198b109270c371204d558b970ad17",
        "6a0e7fa3f4f4b880b1f813ea9645446bb981f071eba6839390bca12f5f5e8d29"),
    "integrated-development-candidate-214-skyfall-1": ("0.1.0-dev.integrated.214-skyfall.1",
        "8a6e569e46e525e77ad8e85ff84f96255cb33e384c9f445e78d7067f55f504ee",
        "6838960e519c1e06c95d342bc8f9918abd1a01fc428d1088e052f1cee37e1963"),
    "integrated-development-candidate-214-stellar-1": ("0.1.0-dev.integrated.214-stellar.1",
        "df4bd8dea9b81eaf537efcf19d4e8dfcb715df53c3d8e52e459e8ca6dbcdba41",
        "2c41b2946d1d5998ba23817869246a3caa534f86b5bb069036b2cf308a57dbdc"),
}
GUIDE = "overlay/kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/armor_wards_and_mace_sockets.json"
GUIDE_SHA = "240fb816bfe8dc96c53f33919747287b0912c2ad7b183619c8923fbb941f31f3"


def require(condition, message):
    if not condition:
        raise SystemExit("FAILED: " + message)


def digest(raw):
    return sha256(raw).hexdigest()


def main():
    component = json.loads((HERE / "proposed-plan.json").read_bytes())["components"][COMPONENT]
    expected = {"overlay/" + row["destination"]: (ROOT / row["source"]).read_bytes() for row in component["overlays"]}
    report = {}
    for plan_name, (version, client_sha, server_sha) in PACKAGES.items():
        directory = ROOT / "testing/packaged-candidates" / version
        require(digest((directory / "ATM10-Expanded-Client.zip").read_bytes()) == client_sha
                and digest((directory / "ATM10-Expanded-Server.zip").read_bytes()) == server_sha, version + " archive pins")
        with ZipFile(directory / "ATM10-Expanded-Server.zip") as package:
            packaged = {n: package.read(n) for n in package.namelist() if n.startswith("overlay/") and not n.endswith("/")}
            old_lock = json.loads(package.read("release-lock.json"))
        guide = packaged.get(GUIDE)
        plan = load_plan(plan_name)
        require(COMPONENT not in plan["components"], plan_name + " does not already select the ward")
        plan["components"][COMPONENT] = component
        client, server, lock = compose(plan, version + "-wither-static", sorted(plan["components"]))
        composed = {n: d for n, d in server.items() if n.startswith("overlay/")}
        require(not set(packaged) - set(composed) and all(composed[n] == d for n, d in packaged.items()),
                version + " every packaged overlay is byte-identical")
        require(set(composed) - set(packaged) == set(expected)
                and all(composed[n] == d == client["overrides/atm10-expanded/" + n] for n, d in expected.items()),
                version + " adds exactly the five pack files on both sides")
        require(guide is None or digest(guide) == GUIDE_SHA, version + " armor-ward guide entry is the pinned one")
        require(locked_jars(old_lock) == locked_jars(lock), version + " changes no JAR")
        report[version] = {"client_sha256": client_sha, "server_sha256": server_sha, "added": sorted(expected),
                           "guide_entry_present": guide is not None}
        print("PASS compose " + version)
    out = ROOT / "testing/claude-lead216-gear03/compose-check.json"
    out.write_text(json.dumps({"status": "STATIC_COMPOSITION_PASSED", "component": COMPONENT,
                               "proposed_plan_sha256": digest((HERE / "proposed-plan.json").read_bytes()),
                               "profiles": report}, indent=2) + "\n", encoding="utf-8")
    print("PASS " + digest(out.read_bytes()))


if __name__ == "__main__":
    main()
