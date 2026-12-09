"""Build and detach-check the exact Oak acknowledgment recovery proof for settlement 0.1.17."""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from source_edits import delivery, fixture, native_ack, saved_ack

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LANE = ROOT / "development/experiments/claude-wave-colonies/oak-ack-recovery"
LANE_OUT = ROOT / "testing/claude-wave-colonies"
OUT = ROOT / "testing/colony-oak-ack-exact-saved-request-build"
PARENT_JAR = LANE_OUT / "atmx-colony-paid-delivery-0.1.16.jar"
AUTHORITY_JAR = LANE_OUT / "atmx-colony-request-authority-0.1.10.jar"
IDENTITY_JAR = ROOT / "testing/claude-colony-supply-native-build/atmx-colony-item-identity-0.1.1.jar"
PARENT_DIGEST = "fd7162dbe26cccc2af2a47103faa69c860e0b351b06200fd855b83843d09371f"
AUTHORITY_DIGEST = "5ced2c34f97a4dcee12f96223d480ae174bc604771c061b1c4fa19663b2a622c"
IDENTITY_DIGEST = "0a66fbab37e4211e604b8117dad03d9c3c614e3788228f0b587524af5b6db193"
NAME = "atmx-colony-paid-delivery-0.1.17.jar"
SETTLEMENT_PACKAGE = "dev.atmx.colonyrequest.settlement."
META = "META-INF/neoforge.mods.toml"
SOURCES = {
    "ColonyPaidDelivery": (LANE_OUT / "generated-sources/settlement-0.1.16/ColonyPaidDelivery.java",
                           "d719f4198b6c2bc270e1729b6025fa93db4354b71a64994c6f98653fcea54b00", delivery),
    "OakNativeAck": (LANE / "OakNativeAck.java",
                     "4712d94d2eee39791bd28f4d208042fe69d246210ad3b31e40ab28aa1ff0ddf5", native_ack),
    "OakNativeAckSaved": (LANE / "readback/OakNativeAckSaved.java",
                          "f3cb2a778b79095333c3475b373f4028365d2e20c1a2ebe5593f7cd0993b8f5f", saved_ack),
}
FIXTURE = LANE / "readback/OakNativeAckSavedFixture.java"
FIXTURE_DIGEST = "86976dfcf44b4f29d996a618d1f21e5a16d0d6af356323b21df73f372bd6f2be"
RUNNER = LANE / "readback/verify.py"
RUNNER_DIGEST = "bb3134c5e60841357913feda998e6a518c162648f68af521446e3567b5ecd4b4"
PARENT = runpy.run_path(str(ROOT / "development/experiments/claude-colony-supply-native/build.py"))


def checked(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Exact saved-request input changed: {path.relative_to(ROOT)}")
    return raw


def publish(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"Frozen successor output changed: {path.name}")
        return
    with path.open("xb") as target:
        target.write(raw)


def compile_successor(work):
    for path, digest in ((PARENT_JAR, PARENT_DIGEST), (AUTHORITY_JAR, AUTHORITY_DIGEST),
                         (IDENTITY_JAR, IDENTITY_DIGEST)):
        checked(path, digest)
    _, entries = PARENT["parent_entries"](PARENT_JAR.relative_to(ROOT).as_posix(), PARENT_DIGEST)

    before = {name: checked(path, digest).decode("utf-8") for name, (path, digest, _) in SOURCES.items()}
    after = {name: SOURCES[name][2](text) for name, text in before.items()}
    libraries = PARENT["settlement_chain"].original.libraries()[1:]
    dependencies = [PARENT_JAR, AUTHORITY_JAR, IDENTITY_JAR, *(
        path for path in libraries if path.name != "atmx-colony-request-authority-0.1.8.jar"
    )]
    roots = tuple("dev/atmx/colonyrequest/" + name for name in (
        "settlement/ColonyPaidDelivery", "settlement/OakNativeAck", "OakNativeAckSaved"
    ))
    revised = PARENT["compile_pair"](work, "exact-request", (dependencies, dependencies),
                                    before, after, PARENT_JAR, entries, roots)
    with ZipFile(PARENT_JAR) as parent:
        changed = {name for name, data in revised.items() if parent.read(name) != data}
    expected = {name + ".class" for name in roots}
    if changed != expected:
        raise ValueError(f"Unexpected changed class files: {sorted(changed)}")
    entries.update(revised)
    PARENT["metadata"](entries, [(b'version="0.1.16"', b'version="0.1.17"')])
    staged = work / NAME
    PARENT["ancestor"].write_archive(staged, entries)
    return staged, after, sorted(changed | {META})


def disassemble(run, jar, owner, work):
    return run("javap", "-p", "-c", "-classpath", jar, owner, work=work)


def method(text, name):
    return next(section for section in text.split("\n\n") if f" {name}(" in section.splitlines()[0])


def verify_flow(run, staged, work):
    previous = disassemble(run, PARENT_JAR, SETTLEMENT_PACKAGE + "ColonyPaidDelivery", work)
    revised = disassemble(run, staged, SETTLEMENT_PACKAGE + "ColonyPaidDelivery", work)
    recovery = method(revised, "recoverOakAcknowledgment")
    instructions = re.findall(r"(?m)^\s*\d+:\s+([^\n]+)", recovery)
    read = next(i for i, line in enumerate(instructions) if "Method readSaved:" in line)
    if instructions[read - 2].strip() != "aconst_null" or "ChunkSerializer.write:" in recovery:
        raise ValueError("The retry must verify the existing region record without writing a chunk snapshot")
    if not any("OakNativeAck.checkSavedOpen:" in line and "IRequest;" in line for line in instructions):
        raise ValueError("The retry must supply the validated live request to the saved proof")
    for call in ("insertItemStacked:", "NativeChestStock.debit:", "IRequestManager.updateRequestState:",
                 "OakNativeAck.recordCompletion:", "DeliveryReceipt.advance:"):
        if previous.count(call) != revised.count(call):
            raise ValueError(f"Unexpected change in settlement custody call count: {call}")
    ack = method(disassemble(run, staged, SETTLEMENT_PACKAGE + "OakNativeAck", work), "checkSavedOpen")
    if not ("MinecraftServer.isSameThread:" in ack
            and ack.index("StandardFactoryController.serializeTag:") < ack.index("Method readColonyFile:")):
        raise ValueError("The native envelope must be captured on the server thread before the file read")
    return "PASS same-thread native envelope capture, existing region readback and unchanged custody call counts"


def verify(staged, work):
    checked(RUNNER, RUNNER_DIGEST)
    readback = runpy.run_path(str(RUNNER))
    run = readback["DRAFT"]["run"]
    cp = readback["native_classpath"]()
    shape = disassemble(run, readback["DRAFT"]["MC"],
        "com.minecolonies.core.colony.requestsystem.requests.StandardRequestFactories", work)
    if not all(key in shape for key in ("String Requester", "String Requested")):
        raise ValueError("Native serialized leaf field layout changed")

    java = work / "OakNativeAckSavedFixture.java"
    java.write_text(fixture(checked(FIXTURE, FIXTURE_DIGEST).decode("utf-8")), encoding="utf-8", newline="\n")
    compile_args = work / "compile.args"
    classpath = f"{staged.as_posix()}{os.pathsep}{cp}"
    compile_args.write_text("\n".join(("--release", "21", "-proc:none", "-encoding", "UTF-8",
        f'-cp "{classpath}"', f'-d "{work.as_posix()}"', f'"{java.as_posix()}"')) + "\n", encoding="utf-8")
    run("javac", "@" + str(compile_args), work=work)
    fixture_args = work / "fixture.args"
    fixture_args.write_text(f'-Xmx192m\n-cp "{work.as_posix()}{os.pathsep}{classpath}"\n'
                            f'{readback["DRAFT"]["FIXTURE"]}\n', encoding="utf-8")
    output = run("java", "@" + str(fixture_args), work=work).strip()
    if "PASS exact saved request envelope" not in output or "PASS compressed native-shaped" not in output:
        raise ValueError(f"Missing detached fixture evidence: {output}")
    return [line for line in output.splitlines() if line.startswith("PASS ")] + [verify_flow(run, staged, work)]


def main():
    OUT.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUT, prefix="exact-saved-request-") as directory:
        work = Path(directory)
        staged, sources, changed = compile_successor(work)
        checks = verify(staged, work)
        result = staged.read_bytes()
        digest = sha256(result).hexdigest()
        publish(OUT / NAME, result)
        for name, text in sources.items():
            publish(OUT / "generated-sources" / (name + ".java"), text.encode("utf-8"))

    receipt = {
        "status": "UNSELECTED",
        "requirement": "CITY-01",
        "artifact": NAME,
        "artifact_sha256": digest,
        "prior_settlement": {"artifact": PARENT_JAR.name, "sha256": PARENT_DIGEST},
        "unchanged_peers": {AUTHORITY_JAR.name: AUTHORITY_DIGEST, IDENTITY_JAR.name: IDENTITY_DIGEST},
        "native_minecolonies_sha256": "93e7b6e9e89d279131bd046a0ef86763a35449639695df12752778358eba7bc1",
        "changed_members": changed,
        "source_sha256": {name: sha256((HERE / name).read_bytes()).hexdigest()
                          for name in ("build.py", "source_edits.py", "README.md")},
        "detached_verification": checks,
        "minecraft_launched": False,
        "consumer_retargets": "NOT APPLIED",
    }
    publish(OUT / "build-result.json", (json.dumps(receipt, indent=2) + "\n").encode("utf-8"))
    print(*checks, sep="\n", flush=True)
    print(f"{digest}  {NAME}", flush=True)


if __name__ == "__main__":
    main()
