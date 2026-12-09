"""Generate and statically verify the Mekanism Generators fission meltdown hold against Integrated.211 and .212.

Run from the workspace root: py -3.13 -B development/experiments/claude-lead211-nuclear-fission-meltdown-hold/verify.py
Writes only testing/claude-lead211-nuclear/. No Minecraft launch.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_candidate import compose, load_plan
from build_release import locked_jars

OUT = ROOT / "testing/claude-lead211-nuclear"
DEST = "config/Mekanism/generators.toml"
SOURCE = OUT / DEST
UPSTREAM_SHA = "8e732ae6ab7114f6b06ddd5b5ebca8f98c110637cfb581ebbe4f510f508c945a"
SERVER_FILES = ROOT / "downloads/ServerFiles-8.6.zip"
CLIENT_PACK = ROOT / "downloads/All-the-Mods-10-8.6.zip"
JAR = ROOT / "downloads/ServerFiles-8.6/mods/MekanismGenerators-1.21.1-10.7.19.85.jar"
JAR_SHA = "0e5783b111e756f27b48c62b2f0e02fff750c77f7985ff809bfadc5f444ba4ac"
JAVAP = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/javap.exe")
PLAN_STEM = "integrated-development-candidate-"
# (version, variant suffix) -> receipt sha, client zip, server zip, shared lock
PIN = {
    "211": {
        "": ("ea3597288b0d6ada1c379265baffa6e4b59c9e6fbfefadee403acfd128d28e7b", "34ea0d6449639ca8852ca51d758cc0380871f09f4b7345d5ef817aa2a5d4acba", "5c999a5816c48de7fced6df2ad6490abf2c12184a63b19c20c9459fcd39540fb", "36bd9e7ea135bc1794ad3da06f30a75676f746bef78442060726a830c2415b03"),
        "-stellar-1": ("4e699cff4745ae38f68e435939a9fcfe3f7dd2cd05aaac4d165848ac3e253486", "d97bc121d4e3e70b6200f5be80052a91871b55565870a952a4b38627bc5457ab", "c5131fdd497bd4ef5fe9f4b5e6a7a702a338bd74e63426fbe3afe190465efb43", "3dc382d8910c96741c3279bcc1f17a6726eceab34fab666a4f01705919ab997c"),
        "-mobility-1": ("9838f0d80cf40d2f0437bcc11ed3a3023dbacc1cd5491eb65453952553e30bb9", "1b1df54f62ae64b5c91498f5b56425e86571659064f0e23b17ae03f8ff07893d", "563d47d1090eaeec53d055ac30c44a17b1c6edfe91d0a6a8f58966ce0e7a7138", "337a5af1d7a9b56e51775fca0a9efe29e8471c3c75a114feae69f0ba26eb875c"),
        "-skyfall-1": ("ee29a8c24fd0f7e5567223484b76364689134a00f883bf9bfefe91a23d7d8c47", "75b14e2e2cbeed0e5d0ae6907d6ebb8106dc429432bbabb899f08f102170d44b", "0973a82c644aa8b83f95e54c8710e935b71c31cced1c412bb01914e416f5e7b5", "7fa884cfd47dc989f38a621ae28f271135293eed6f02766f8c9dcd0eb16f57aa"),
    },
    "212": {
        "": ("8baf4733b491fc0eea0fe3c962b128ca2caee99e9bba9c8c35a59804d0111fd5", "566af4cd111685d22babacdf2661d16f0914d32899c873c710bd62a932d88f32", "d6725c9de0ad6dc91b42fbbe853b1133813eb24429293d65b9e13a6d08ea8652", "bbc5457b47c26851e8e5e56399c20adc561fa026e10086a7cbc56a5e18de3271"),
        "-stellar-1": ("33fda36ef304f3d3829c0dc96f5683a250c258682ac2060e321fa58b2de4b723", "06d69aabde8c5a111f2f4e5ad7231a5f9c7992fe1ef4046acfc60253ab1b9695", "d8b50f6b5e6d0d9695edb12a142db9d4b0d716000d0a9d80a1fbb9239217bda4", "b07ccf7a50a7a932c35ce973567f96808e9a6542426c87921f0f0ed550a7812d"),
        "-mobility-1": ("6b70ca50d9d06f00864f53639ba898af397922184a328ad35027f657b825883f", "fcfb9a25cfd734d7ff8f96b27835c423cada97ad251eef441b094673bd62fcf2", "d237335c989567e4a83aafb83e672d152798419543c11cbd888e8baab78dd1c1", "8a0503c5f855ef1dcd48e9c22e340838fbe7f5df4b1aa89a19677a471b023302"),
        "-skyfall-1": ("f4f85bcdf0f67441a868e72644db168b56978668e74a9114fba867d8f3b8a79a", "b402bda93258e7a88b7a83e0c17f1f2d27ada0b7218913e78fd0bc44dd20e736", "7efcbcebfdf3977c1d4116d64426bb9280861a71d5b1d6ee30a7a03ac7c9166e", "d977eeb5af91a809c9c4cd4f9e08ca7cf9781312523a4ff87a2eeeaa05978e4e"),
    },
}


def digest(raw):
    return sha256(raw).hexdigest()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def generate():
    """Full upstream file with exactly one value changed: fission_reactor.meltdowns enabled true -> false."""
    with ZipFile(SERVER_FILES) as server, ZipFile(CLIENT_PACK) as client:
        upstream = server.read(DEST)
        require(digest(upstream) == UPSTREAM_SHA and digest(client.read("overrides/" + DEST)) == UPSTREAM_SHA,
                "Upstream generators.toml differs between ServerFiles and the client pack or from the pin")
    text = upstream.decode("utf-8")
    pattern = re.compile(r"(\[fission_reactor\.meltdowns\]\r?\n(?:[^\[]*?\r?\n)*?\t\tenabled = )true(\r?\n)")
    updated, count = pattern.subn(r"\1false\2", text, count=1)
    require(count == 1 and updated != text, "Meltdown key not found exactly once")
    old, new = text.splitlines(), updated.splitlines()
    changed = [(a, b) for a, b in zip(old, new) if a != b]
    require(len(old) == len(new) and changed == [("\t\tenabled = true", "\t\tenabled = false")],
            "Only the meltdown enabled line may change")
    raw = updated.encode("utf-8")
    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    if SOURCE.exists():
        require(SOURCE.read_bytes() == raw, "Frozen generated overlay differs")
    else:
        SOURCE.write_bytes(raw)
    return raw


def bytecode_check():
    require(digest(JAR.read_bytes()) == JAR_SHA, "MekanismGenerators JAR differs")
    listing = subprocess.run([str(JAVAP), "-p", "-c", "-classpath", str(JAR),
                              "mekanism.generators.common.content.fission.FissionReactorMultiblockData"],
                             capture_output=True, text=True, check=True).stdout
    # With meltdowns disabled at an over-limit reactor, the native code calls setForceDisable(true), not createMeltdown.
    gate = listing.count("GeneratorsConfig.fissionMeltdownsEnabled")
    require(gate == 2 and "setForceDisable:(Z)V" in listing and "createMeltdown:(Lnet/minecraft/world/level/Level;)V" in listing,
            "Native meltdown gate changed")
    require("iconst_1" in listing[listing.index("fissionMeltdownChance"):] , "Force-disable branch not found")
    return gate


def main():
    raw = generate()
    gate = bytecode_check()
    plan = json.loads((HERE / "proposed-plan.json").read_bytes())
    comp = plan["components"]["fission-meltdown-hold"]
    entry = comp["overlays"][0]
    require(plan["parent"] == {"version": "0.1.0-preview.20",
            "client_sha256": "b3fd5f4071614ed107e4f1f777456e9200ade2198d5b8244b221ecce3b1e588d",
            "server_sha256": "d3e663f519348190521fa8a46e3aa0717f7d35f6a8542053a8ed2d784a1b887f"}
            and entry["destination"] == DEST and entry["sha256"] == digest(raw) and entry["upstream_sha256"] == UPSTREAM_SHA
            and entry["source"] == SOURCE.relative_to(ROOT).as_posix() and len(comp["overlays"]) == 1
            and comp["requires"] == {"mekanismgenerators": "10.7.19"}, "Plan pins differ")

    report = {}
    for version, variants in PIN.items():
        for suffix, (receipt_sha, client_sha, server_sha, lock_sha) in variants.items():
            name = PLAN_STEM + version + suffix
            receipt_raw = (ROOT / f"reference/audits/{name}.json").read_bytes()
            require(digest(receipt_raw) == receipt_sha, f"Receipt changed: {name}")
            receipt = json.loads(receipt_raw)
            folder = ROOT / receipt["archive_directory"]
            require(receipt["archive_sha256"] == {"ATM10-Expanded-Client.zip": client_sha, "ATM10-Expanded-Server.zip": server_sha}
                    and receipt["shared_lock_sha256"] == lock_sha, f"Receipt hashes differ: {name}")
            for label, archive_name, pin in (("client", "ATM10-Expanded-Client.zip", client_sha), ("server", "ATM10-Expanded-Server.zip", server_sha)):
                require(digest((folder / archive_name).read_bytes()) == pin, f"{label} ZIP bytes differ: {name}")
            with ZipFile(folder / "ATM10-Expanded-Client.zip") as client, ZipFile(folder / "ATM10-Expanded-Server.zip") as server:
                lock = json.loads(server.read("release-lock.json"))
                require(digest(server.read("release-lock.json")) == lock_sha, f"Lock differs: {name}")
                jar = [r for r in lock["baseline_server_jars"] if r["path"] == "mods/MekanismGenerators-1.21.1-10.7.19.85.jar"]
                require(len(jar) == 1 and jar[0]["sha256"] == JAR_SHA, f"MekanismGenerators not the pinned baseline JAR: {name}")
                require(DEST not in lock.get("upstream_config_replacements", {}) and DEST not in lock["overlay_sha256"]
                        and DEST not in lock.get("server_overlay_sha256", {}), f"Destination already owned by the lock: {name}")
                for label, archive, prefix in (("server", server, "overlay/"), ("client", client, "overrides/atm10-expanded/overlay/")):
                    names = {n.casefold() for n in archive.namelist()}
                    require(prefix.casefold() + DEST.casefold() not in names
                            and "overrides/" + DEST.casefold() not in names and DEST.casefold() not in names,
                            f"Destination present in {label} archive: {name}")
            if version == "211":
                candidate = load_plan(name)
                require("fission-meltdown-hold" not in candidate["components"], "Component already selected")
                candidate["components"].update(plan["components"])
                built_client, built_server, built_lock = compose(candidate, "0.1.0-dev.scratch-verify.nuclear", sorted(candidate["components"]))
                require(built_client["overrides/atm10-expanded/overlay/" + DEST] == built_server["overlay/" + DEST] == raw
                        and built_lock["upstream_config_replacements"][DEST] == UPSTREAM_SHA
                        and locked_jars(built_lock) == locked_jars(lock), f"Composed overlay differs: {name}")
            report[name] = {"receipt_sha256": receipt_sha, "client_zip": client_sha, "server_zip": server_sha,
                            "lock_sha256": lock_sha, "destination_free": True,
                            "composed_in_memory": version == "211"}
            print("PASS", name, flush=True)
    result = {"status": "STATIC_VERIFICATION_PASSED", "runtime": "NOT RUN", "requirement": "MP-03",
              "destination": DEST, "upstream_sha256": UPSTREAM_SHA, "overlay_sha256": digest(raw),
              "changed_key": "fission_reactor.meltdowns.enabled: true -> false",
              "native_meltdown_gate_references": gate, "mekanism_generators_sha256": JAR_SHA,
              "proposal_sha256": digest((HERE / "proposed-plan.json").read_bytes()), "variants": report}
    (OUT / "verification.json").write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode())
    print(digest((OUT / "verification.json").read_bytes()), "verification.json")


if __name__ == "__main__":
    main()
