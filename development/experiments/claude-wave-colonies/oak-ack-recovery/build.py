"""Build settlement 0.1.16: the Oak Planks native acknowledgment draft plus interrupted-acknowledgment recovery.

    py -3.13 -B development/experiments/claude-colony-supply-native/build.py   (once, pinned predecessors)
    py -3.13 -B development/experiments/claude-wave-colonies/oak-ack-recovery/build.py

Outputs in testing/claude-wave-colonies/ (unselected):
  atmx-colony-request-authority-0.1.10.jar  must reproduce the draft's bytes exactly
  atmx-colony-paid-delivery-0.1.16.jar      settlement 0.1.14 + draft edits + recovery, requires authority [0.1.10]
  build-result.json

Inputs are only read: the pinned identity 0.1.1, authority 0.1.9 and settlement 0.1.14, their generated sources,
and every draft source in development/experiments/colony-oak-native-ack at the hashes its audit recorded.
"""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
DRAFT_DIR = ROOT / "development/experiments/colony-oak-native-ack"
DRAFT_AUDIT = ROOT / "reference/audits/colony-oak-native-ack-draft-0.1.15.json"
OUT = ROOT / "testing/claude-wave-colonies"

sys.dont_write_bytecode = True
_audit = json.loads(DRAFT_AUDIT.read_text(encoding="utf-8"))
for _name, _digest in _audit["source_sha256"].items():
    if sha256((DRAFT_DIR / _name).read_bytes()).hexdigest() != _digest:
        raise ValueError(f"The pinned draft source changed: {_name}")
sys.path.insert(0, str(DRAFT_DIR))
from source_edits import authority, settlement  # noqa: E402  draft edits, unchanged
from verify_receipt import AUTHORITY, IDENTITY, PARENT, SETTLEMENT, build_receipt, pinned  # noqa: E402
sys.path.remove(str(DRAFT_DIR))
RECOVERY = runpy.run_path(str(HERE / "recovery_edits.py"))["recovery"]

AUTH = PARENT["P_AUTH"]
SETTLE = PARENT["P_SETTLE"]
META = PARENT["META"]
GENERATED = PARENT["BUILD"] / "generated-sources"
AUTHORITY_SOURCE = "9cf19abadc34db1a12ca74c24a7e16311417224ca2cfb9e4027f6a5d209618f0"
SETTLEMENT_SOURCE = "42f3f11d95abdb3d3fd0ed5e14d50ffa36b2715c13a70286cfa658f7325afb2d"
DRAFT_AUTHORITY_JAR = _audit["artifact_sha256"]["atmx-colony-request-authority-0.1.10.jar"]
MIXINS = "atmxcolonyoakack.mixins.json"
AUTHORITY_NAME = "atmx-colony-request-authority-0.1.10.jar"
SETTLEMENT_NAME = "atmx-colony-paid-delivery-0.1.16.jar"

# Draft files carried unchanged; the two successor copies here replace the draft's versions.
DRAFT_CLASSES = ("OakPostBoxAckAccess.java", "OakPostBoxAckMixin.java")
LANE_CLASSES = ("OakNativeAck.java", "readback/OakNativeAckSaved.java")


def jar(work, kind, parent, pin, inherited, revised, dependencies, namespaces):
    _, files = PARENT["parent_entries"](parent.relative_to(ROOT).as_posix(), pin)
    files.update(PARENT["compile_pair"](work, kind, dependencies, inherited, revised, parent, files, namespaces))
    return files


def write(work, name, files):
    staged = work / name
    PARENT["ancestor"].write_archive(staged, files)
    return staged.read_bytes()


def build(work):
    authority_parent = pinned(PARENT["AUTHORITY"], AUTHORITY)
    settlement_parent = pinned(PARENT["SETTLEMENT"], SETTLEMENT)
    identity = pinned(PARENT["IDENTITY"], IDENTITY)

    original_authority = pinned(GENERATED / "authority-0.1.9/ColonyRequests.java", AUTHORITY_SOURCE) \
        .read_text(encoding="utf-8")
    _, auth_libraries = PARENT["authority_classpath"]()
    auth_cp = [authority_parent, identity, *auth_libraries]
    authority_files = jar(work, "authority", authority_parent, AUTHORITY,
        {"ColonyRequests": original_authority}, {"ColonyRequests": authority(original_authority)},
        (auth_cp, auth_cp), (AUTH + "ColonyRequests",))
    PARENT["metadata"](authority_files, [(b'version="0.1.9"', b'version="0.1.10"')])
    authority_bytes = write(work, AUTHORITY_NAME, authority_files)
    if sha256(authority_bytes).hexdigest() != DRAFT_AUTHORITY_JAR:
        raise ValueError("Authority 0.1.10 does not reproduce the draft artifact")
    authority_jar = work / AUTHORITY_NAME

    _, new_receipt, settlement_cp = build_receipt(work)
    original_delivery = pinned(GENERATED / "settlement-0.1.14/ColonyPaidDelivery.java", SETTLEMENT_SOURCE) \
        .read_text(encoding="utf-8")
    original_receipt = (GENERATED / "settlement-0.1.14/DeliveryReceipt.java").read_text(encoding="utf-8")
    old = {"ColonyPaidDelivery": original_delivery, "DeliveryReceipt": original_receipt}
    new = {"ColonyPaidDelivery": RECOVERY(settlement(original_delivery)), "DeliveryReceipt": new_receipt}
    for name in DRAFT_CLASSES:
        new[Path(name).stem] = (DRAFT_DIR / name).read_text(encoding="utf-8")
    for name in LANE_CLASSES:
        new[Path(name).stem] = (HERE / name).read_text(encoding="utf-8")
    settlement_new_cp = [authority_jar, *[item for item in settlement_cp if item != authority_parent]]
    settlement_files = jar(work, "settlement", settlement_parent, SETTLEMENT, old, new,
        (settlement_cp, settlement_new_cp), (SETTLE, AUTH + "OakNativeAckSaved"))
    PARENT["metadata"](settlement_files, [
        (b'version="0.1.14"', b'version="0.1.16"'),
        (b'modId="atmxcolonyrequest"\r\ntype="required"\r\nversionRange="[0.1.9]"',
         b'modId="atmxcolonyrequest"\r\ntype="required"\r\nversionRange="[0.1.10]"'),
    ])
    if MIXINS in settlement_files:
        raise ValueError("Unexpected inherited Oak Mixin configuration")
    settlement_files[MIXINS] = (DRAFT_DIR / MIXINS).read_bytes()
    settlement_files[META] += f'\r\n[[mixins]]\r\nconfig="{MIXINS}"\r\n'.encode()
    settlement_bytes = write(work, SETTLEMENT_NAME, settlement_files)

    for path, files, allowed in (
            (authority_parent, authority_files, (AUTH + "ColonyRequests",)),
            (settlement_parent, settlement_files, (SETTLE + "ColonyPaidDelivery", SETTLE + "DeliveryReceipt"))):
        with ZipFile(path) as parent:
            changed = {name for name in parent.namelist() if parent.read(name) != files[name]}
        if not all(name == META or name.startswith(allowed) for name in changed):
            raise ValueError(f"Unrelated inherited changes in {path.name}: {sorted(changed)}")

    generated = OUT / "generated-sources/settlement-0.1.16"
    generated.mkdir(parents=True, exist_ok=True)
    (generated / "ColonyPaidDelivery.java").write_text(new["ColonyPaidDelivery"], encoding="utf-8", newline="\n")

    outputs = {AUTHORITY_NAME: authority_bytes, SETTLEMENT_NAME: settlement_bytes}
    for name, raw in outputs.items():
        target = OUT / name
        if target.exists() and target.read_bytes() != raw:
            raise ValueError(f"The existing versioned successor differs: {name}")
        target.write_bytes(raw)
    lane_sources = [*(HERE / name for name in LANE_CLASSES), HERE / "build.py", HERE / "recovery_edits.py",
                    HERE / "check_recovery_bytecode.py", HERE / "readback/OakNativeAckSavedFixture.java",
                    HERE / "readback/verify.py"]
    record = {
        "status": "UNSELECTED",
        "requirements": ["CITY-01", "S16-01", "S16-02"],
        "parent_sha256": {"identity": IDENTITY, "authority": AUTHORITY, "settlement": SETTLEMENT},
        "draft_source_sha256": _audit["source_sha256"],
        "artifact_sha256": {name: sha256(raw).hexdigest() for name, raw in outputs.items()},
        "authority_reproduces_draft": True,
        "lane_source_sha256": {path.relative_to(HERE).as_posix(): sha256(path.read_bytes()).hexdigest()
                               for path in lane_sources},
        "minecraft_launched": False,
        "runtime_status": "NOT RUN",
    }
    (OUT / "build-result.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(record["artifact_sha256"], indent=2), flush=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="build-", dir=OUT) as directory:
        build(Path(directory))
