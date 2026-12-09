"""Build the dedicated native spear-jab successor against the exact selected stack."""

from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
from runpy import run_path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from source_edits import revise


SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[2]
TESTING = ROOT / "testing"
BUILD = TESTING / "plague-spear-jab-delivery-build"
PARENT = "atmx-plague-native-special-delivery-0.1.3.jar"
OUTPUT = "atmx-plague-native-special-delivery-0.1.4.jar"
ELIGIBILITY = "atmx-plague-hit-eligibility-0.1.3.jar"
SPEARS = "spear-backport-neoforge-1.8.1-1.21.1.jar"
PINNED = {
    PARENT: "ccc2aae35edd2797ca5920390ead7c8f8fa2258bb7914c50bc5c18831d211981",
    ELIGIBILITY: "a3962389a99e4f412fb5b683f867c2a53ba502bbee38f7497dd8a171e7266fd4",
    SPEARS: "10dddc3060b15b2e5fdb7a068cb6b16b7e3a054573fc04f41722505af3438002",
}
META = "META-INF/neoforge.mods.toml"
CONFIG = "atmxkineticplague.mixins.json"
GUIDE = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/plague_spear_jab.json"
PKG = "dev/atmx/kineticplague/"
SPEAR_PKG = "com.notunanancyowen.spears."
BASE = SOURCE.parent / "plague-kinetic-provider-native-v012"
NATIVE = run_path(str(BASE / "build.py"))
REQUIRE, JAVAP, BODY = NATIVE["require"], NATIVE["REFERENCE"]["javap"], NATIVE["REFERENCE"]["body"]


def ordered(body, *tokens):
    cursor = 0
    for token in tokens:
        position = body.find(token, cursor)
        REQUIRE(position >= 0, f"Missing or out-of-order native operation: {token}")
        cursor = position + len(token)


def digest(payload):
    return sha256(payload).hexdigest()


def file_hash(path):
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def exact_inputs(work):
    sys.path.insert(0, str(ROOT / "development/experiments/provider-reference-remaining"))
    from record_candidate import payload
    from build_release import locked_jars

    profiles = {}
    selected = {}
    for mode in ("", "-stellar-1", "-mobility-1", "-skyfall-1"):
        receipt = ROOT / f"reference/audits/integrated-development-candidate-197{mode}.json"
        pin = json.loads(receipt.read_bytes())
        path = ROOT / pin["archive_directory"]
        client, server = (path / f"ATM10-Expanded-{side}.zip" for side in ("Client", "Server"))
        REQUIRE(all(file_hash(file) == pin["archive_sha256"][file.name] for file in (client, server)),
                "The selected candidate archive bytes changed")
        with ZipFile(client) as front, ZipFile(server) as back:
            raw = back.read("release-lock.json")
            REQUIRE(raw == front.read("overrides/atm10-expanded/release-lock.json")
                    and digest(raw) == pin["shared_lock_sha256"], "The selected pair lock changed")
            lock = json.loads(raw)
            providers = locked_jars(lock)
            REQUIRE(all(providers.get(name) == sha for name, sha in PINNED.items()), "Selected spear providers changed")
            tombstone = NATIVE["TOMBSTONE"]
            REQUIRE(providers.get(tombstone) == NATIVE["TOMB_SHA"], "Selected Tombstone changed")
            rows = {entry["filename"]: entry for entry in lock["additions"] if entry.get("server")}
            REQUIRE(not rows[PARENT]["client"] and rows[ELIGIBILITY]["client"] and rows[SPEARS]["client"],
                    "Unexpected spear delivery deployment sides")
            for name in PINNED:
                if name not in selected:
                    content = payload(rows[name], front, back)[0]
                    REQUIRE(digest(content) == PINNED[name], f"Selected native bytes changed: {name}")
                    selected[name] = work / name
                    selected[name].write_bytes(content)
            profiles[pin["version"]] = {"shared_lock_sha256": pin["shared_lock_sha256"],
                                         "archive_sha256": pin["archive_sha256"]}
    return selected, profiles


def java_tool(javac, tool, *args, cwd):
    return subprocess.check_output([str(javac.with_name(tool + ".exe")), *map(str, args)],
                                   encoding="utf-8", errors="replace", stderr=subprocess.STDOUT,
                                   cwd=cwd, timeout=45)


def compile_sources(driver, work, output, classpath, sources):
    output.mkdir()
    opts = work / (output.name + ".args")
    args = ("--release", "21", "-proc:none", "-encoding", "UTF-8", "-classpath", f'"{classpath}"',
            "-d", f'"{output.as_posix()}"', *(f'"{path.as_posix()}"' for path in sources))
    opts.write_text("\n".join(args) + "\n", encoding="utf-8")
    java_tool(driver["JAVAC"], "javac", f"@{opts}", cwd=work)
    return {path.relative_to(output).as_posix(): path.read_bytes() for path in output.rglob("*.class")}


def verify_native(cp):
    owner = JAVAP(cp, SPEAR_PKG + "neoforge.SpearsNeoForge", flags=("-p", "-c", "-l"))
    handler = BODY(owner, "void lambda$registerPayloads$14(")
    ordered(handler, "IPayloadContext.player:", "PlayerStabC2SPacket.getEntity:", "ServerPlayer.getMainHandItem:",
            "PiercingWeapon.stab:", "ServerPlayer.resetAttackStrengthTicker:")
    REQUIRE(handler.count("PlayerStabC2SPacket.getEntity:") == handler.count("PiercingWeapon.stab:") == 1,
            "The two original native jab seams changed")
    REQUIRE("1 context" in " ".join(handler.split()) and "IPayloadContext;" in handler,
            "Unexpected native context argument layout")
    direct = BODY(JAVAP(cp, SPEAR_PKG + "components.PiercingWeapon"), "boolean stab(")
    ordered(direct, "LivingEntity.getItemBySlot:", "collectPiercingCollisions:", "SpearUser.pierce:")
    emitter = BODY(JAVAP(cp, SPEAR_PKG + "mixin.LivingEntityMixin"), "boolean pierce(")
    ordered(emitter, "DamageSources.playerAttack:", "Entity.hurt:", "doPostAttackEffectsWithItemSource:")
    REQUIRE(emitter.count("doPostAttackEffectsWithItemSource:") == 1, "Unexpected native effect dispatch")


def fixture_source(work):
    fixture = (BASE / "KineticPlagueFixture.java").read_text(encoding="utf-8")
    at = '        System.out.println("PASS " + checks + " detached charge identity, consumption and Plague scope checks");'
    REQUIRE(fixture.count(at) == 1, "Unexpected retained spear policy fixture")
    checks = """
        check(!KineticPlague.fullyChargedJab(0.9F), "stock partial jab cannot authorize Plague");
        check(!KineticPlague.fullyChargedJab(Math.nextDown(1.0F)), "one step under full charge is ineligible");
        check(!KineticPlague.fullyChargedJab(Float.POSITIVE_INFINITY), "nonfinite positive charge is ineligible");
        check(!KineticPlague.fullyChargedJab(Float.NaN), "unknown charge is ineligible");
        check(KineticPlague.fullyChargedJab(1.0F), "the native full-charge boundary qualifies");
"""
    file = work / "KineticPlagueFixture.java"
    file.write_text(fixture.replace(at, checks + at, 1), encoding="utf-8", newline="\n")
    return file


def verify_compiled(archive):
    hook = JAVAP(str(archive), "dev.atmx.kineticplague.mixin.SpearJabAuthorityMixin", flags=("-v", "-p", "-c"))
    ingress = BODY(hook, "net.minecraft.world.entity.Entity atmx$bindActionToSender(")
    ordered(ingress, "Operation.call:", "IPayloadContext.player:", "instanceof", "if_acmp", "aconst_null")
    action = BODY(hook, "boolean atmx$observeChargedJab(")
    ordered(action, "IPayloadContext.player:", "KineticPlague.duringJab:")
    REQUIRE("SpearJabAuthorityMixin" in hook and "allow=1" in hook and "require=1" in hook,
            "The exact jab hooks must both be present")
    code = JAVAP(str(archive), "dev.atmx.kineticplague.KineticPlague")
    jab = BODY(code, "boolean duringJab(")
    ordered(jab, "getMainHandItem:", "getAttackStrengthScale:", "fullyChargedJab:", "ChargeOpportunity.", "Operation.call:")
    REQUIRE(jab.count("Operation.call:") == 1 and "Exception table:" in jab, "Jab custody must bracket one call")
    hit = BODY(code, "boolean observeHit(")
    ordered(hit, "getHealth:", "getAbsorptionAmount:", "Operation.call:", "getHealth:", "getAbsorptionAmount:", "KineticPlague$Contact.accepted:")
    post = BODY(code, "void postAttack(")
    ordered(post, "ThreadLocal.get:", "ChargeOpportunity.deliver:", "PlagueHitEligibility.duringAttack:")


def write_once(path, contents):
    if path.exists():
        REQUIRE(not path.is_symlink() and path.read_bytes() == contents, f"Existing immutable artifact differs: {path}")
    else:
        with path.open("xb") as output:
            output.write(contents)


def main():
    REQUIRE(BUILD.resolve() == BUILD, "Expected project-owned build directory")
    BUILD.mkdir(exist_ok=True)
    driver = run_path(str(ROOT / "development/experiments/paid-water-separator/build.py"))
    with TemporaryDirectory(prefix="jab-", dir=BUILD) as folder:
        work = Path(folder)
        inputs, profiles = exact_inputs(work)
        with ZipFile(inputs[PARENT]) as jar:
            old = {name: jar.read(name) for name in jar.namelist() if not name.endswith("/")}
        cp = os.pathsep.join((driver["classpath"](work), *(path.as_posix() for path in inputs.values())))
        verify_native(cp)
        inherited_source = BASE / "KineticPlague.java"
        originals = {name: raw for name, raw in old.items()
                     if name == PKG + "KineticPlague.class" or name.startswith(PKG + "KineticPlague$")}
        compiled = compile_sources(driver, work, work / "unchanged", cp, [inherited_source])
        REQUIRE(originals == compiled, "The exact original spear bridge did not reproduce byte for byte")

        derived = work / "KineticPlague.java"
        derived.write_text(revise(inherited_source), encoding="utf-8", newline="\n")
        classes = work / "candidate"
        updated = compile_sources(driver, work, classes, cp,
                                  [derived, SOURCE / "SpearJabAuthorityMixin.java", fixture_source(work)])
        fixture_args = work / "java.args"
        fixture_args.write_text(
            f'-Xmx256m\n-classpath "{classes.as_posix()}{os.pathsep}{cp}"\n'
            "dev.atmx.kineticplague.KineticPlagueFixture\n", encoding="utf-8")
        output = java_tool(driver["JAVAC"], "java", f"@{fixture_args}", cwd=work)
        result, = [line for line in output.splitlines() if line.startswith("PASS ")]
        REQUIRE(result.startswith("PASS 18 "), output)

        members = old | {name: raw for name, raw in updated.items() if not name.endswith("KineticPlagueFixture.class")}
        config = json.loads(old[CONFIG])
        REQUIRE("SpearJabAuthorityMixin" not in config["server"], "Existing spear jab hook would be replaced")
        config["server"].append("SpearJabAuthorityMixin")
        members[CONFIG] = (json.dumps(config, indent=2) + "\n").encode("utf-8")
        REQUIRE(old[META].count(b'version="0.1.3"') == 1, "Unexpected original spear delivery version")
        members[META] = old[META].replace(b'version="0.1.3"', b'version="0.1.4"')
        archive = work / OUTPUT
        NATIVE["BASE"]["OLD"]["write_zip"](archive, members)
        verify_compiled(archive)
        with ZipFile(archive) as jar:
            REQUIRE(jar.testzip() is None and {name: jar.read(name) for name in jar.namelist()} == members,
                    "The final archive does not match the inspected compiled classes")
        record = {
            "requirements": ["COMBAT-02", "COMBAT-05", "MP-02"],
            "artifact": OUTPUT,
            "artifact_sha256": file_hash(archive),
            "provider_sha256": PINNED | {NATIVE["TOMBSTONE"]: NATIVE["TOMB_SHA"]},
            "profiles": profiles,
            "source_sha256": {name: file_hash(SOURCE / name)
                              for name in ("build.py", "source_edits.py", "SpearJabAuthorityMixin.java", "README.md", GUIDE)},
            "shared_guide_sha256": {GUIDE: file_hash(SOURCE / GUIDE)},
            "detached_fixture": result,
            "selected_native_hooks": "PASS exact sender binding, one native jab, full charge and accepted effect",
            "changed_jar_members": sorted(name for name, raw in members.items() if old.get(name) != raw),
            "minecraft_launched": False,
            "side": "server",
        }
        write_once(BUILD / OUTPUT, archive.read_bytes())
        write_once(BUILD / "verification.json", (json.dumps(record, indent=2) + "\n").encode("utf-8"))
    print(result)
    print(f"{BUILD / OUTPUT} {record['artifact_sha256']}")


if __name__ == "__main__":
    main()
