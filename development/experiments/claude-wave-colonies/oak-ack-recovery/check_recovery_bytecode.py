"""Static bytecode proof that Oak acknowledgment recovery moves no stock and only retries the native acknowledgment.

    py -3.13 -B development/experiments/claude-wave-colonies/oak-ack-recovery/check_recovery_bytecode.py

Reads testing/claude-wave-colonies/atmx-colony-paid-delivery-0.1.16.jar and the pinned draft 0.1.15 JAR. Checks:
1. The recovery method and every lambda it creates make no stock, receipt, journal or reservation writes.
2. The only native writes in recovery are one updateRequestState(RESOLVED) and one recordCompletion, both inside
   the server-thread confirmation lambda, after the live request, witness and stock rechecks.
3. Across the whole ColonyPaidDelivery class, the call-site counts of every sensitive method equal the draft's,
   except for exactly that one added RESOLVED, that one added recordCompletion and one live Postbox chunk snapshot.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[4]
JAVAP = Path("C:/Program Files/Eclipse Adoptium/jdk-21.0.13.10002-hotspot/bin/javap.exe")
OUT = ROOT / "testing/claude-wave-colonies"
SUCCESSOR = OUT / "atmx-colony-paid-delivery-0.1.16.jar"
DRAFT = ROOT / "testing/colony-oak-native-ack-build/atmx-colony-paid-delivery-0.1.15.jar"
DRAFT_SHA = json.loads((ROOT / "reference/audits/colony-oak-native-ack-draft-0.1.15.json").read_text(encoding="utf-8")) \
    ["artifact_sha256"]["atmx-colony-paid-delivery-0.1.15.jar"]
CLASS = "dev/atmx/colonyrequest/settlement/ColonyPaidDelivery.class"
RESOLVE = "updateRequestState"
RECORD = "OakNativeAck.recordCompletion"
# Calls that would move stock, change custody or append to a receipt, journal or reservation, by method name on any
# owner (item handlers, containers, stacks, receipts, chest debits), plus any call into the claim journal or the
# authority's claim and retirement commands.
FORBIDDEN = re.compile(r"\.(insertItem|insertItemStacked|extractItem|setStackInSlot|removeItem|removeItemNoUpdate|"
                       r"setItem|shrink|grow|setCount|split|advance|begin|debit)$|^ClaimJournal\.|"
                       r"^ColonyRequests\.(claim|retire|append)")
SENSITIVE = re.compile(FORBIDDEN.pattern + r"|\.(updateRequestState|recordCompletion)$|^ChunkSerializer\.write$")


def methods(jar):
    with TemporaryDirectory(dir=OUT, prefix="javap-") as tmp:
        target = Path(tmp) / "ColonyPaidDelivery.class"
        with ZipFile(jar) as archive:
            target.write_bytes(archive.read(CLASS))
        text = subprocess.check_output([str(JAVAP), "-p", "-c", str(target)], encoding="utf-8", timeout=60)
    # Keyed by the full declaration so overloads (observe, stage, ...) stay separate.
    bodies, key = {}, None
    for line in text.splitlines():
        if re.match(r"^  \S.*?[\w$]+\(.*\)( throws .*)?;$", line):
            key = line.strip()
            bodies[key] = []
        elif key and re.match(r"^\s+\d+: ", line):
            bodies[key].append(line)
    return bodies


def named(bodies, name):
    return [key for key in bodies if re.search(r"[ .]" + re.escape(name) + r"\(", " " + key)]


def calls(lines):
    found = []
    for line in lines:
        # javap omits the owner for members of the class being printed.
        match = re.search(r"// (?:Interface)?Method (?:([\w/$]+)\.)?([\w$<>]+):", line)
        if match:
            owner = (match.group(1) or "ColonyPaidDelivery").rsplit("/", 1)[-1]
            found.append(f"{owner}.{match.group(2)}")
        elif "invokedynamic" in line:
            found.append("invokedynamic")
    return found


def sensitive_counts(bodies):
    return Counter(call for lines in bodies.values() for call in calls(lines) if SENSITIVE.search(call))


def main():
    if sha256(DRAFT.read_bytes()).hexdigest() != DRAFT_SHA:
        raise ValueError("The draft 0.1.15 JAR differs from its audit")
    successor, draft = methods(SUCCESSOR), methods(DRAFT)
    # javac names every lambda, nested ones included, after its enclosing source method.
    outer_keys, stock_keys = named(successor, "recoverOakAcknowledgment"), named(successor, "holdsPaidStock")
    lambda_keys = [key for key in successor if re.search(r"lambda\$recoverOakAcknowledgment\$\d+\(", key)]
    if len(outer_keys) != 1 or len(stock_keys) != 1 or len(lambda_keys) < 2:
        raise ValueError("Recovery bytecode not found")
    closure = [*outer_keys, *stock_keys, *lambda_keys]

    outer = calls(successor[outer_keys[0]])
    for required in ("ColonyPaidDelivery.currentPublication", "OakNativeAck.awaitingRetry",
                     "ColonyPaidDelivery.holdsPaidStock", "ColonyPaidDelivery.startCheckpoint",
                     "OakNativeAck.checkSavedOpen", "ColonyPaidDelivery.readSaved", "ColonyPaidDelivery.observe"):
        if required not in outer:
            raise ValueError(f"Recovery is missing its gate: {required}")
    if any(call.endswith("." + RESOLVE) or call == RECORD for call in outer):
        raise ValueError("Recovery acknowledges before its saved evidence")
    report = {}
    resolves = records = 0
    for name in sorted(closure):
        body = calls(successor[name])
        bad = [call for call in body if FORBIDDEN.search(call)]
        if bad:
            raise ValueError(f"{name} makes a forbidden write: {bad}")
        resolve_at = [index for index, call in enumerate(body) if call.endswith("." + RESOLVE)]
        record_at = [index for index, call in enumerate(body) if call == RECORD]
        resolves += len(resolve_at)
        records += len(record_at)
        if resolve_at:
            gates = [index for index, call in enumerate(body) if call in (
                "ColonyPaidDelivery.currentPublication", "OakNativeAck.awaitingRetry",
                "ColonyPaidDelivery.holdsPaidStock", "ColonyPaidDelivery.publicationCount")]
            if len({body[index] for index in gates}) != 4 or max(gates) > min(resolve_at) \
                    or not record_at or min(record_at) < max(resolve_at):
                raise ValueError(f"{name}: RESOLVED is not behind the live rechecks, or the witness precedes it")
        report[name] = body
    if resolves != 1 or records != 1:
        raise ValueError(f"Recovery must retry exactly one acknowledgment, found {resolves} RESOLVED, {records} records")

    before, after = sensitive_counts(draft), sensitive_counts(successor)
    delta = {call: after[call] - before[call] for call in before.keys() | after.keys() if after[call] != before[call]}
    # Recovery adds one RESOLVED retry, one witness record, and one serialization of the live Postbox chunk for the
    # fresh saved-stock proof (the same native snapshot the paid release already writes). Nothing else changes.
    if delta != {"IRequestManager." + RESOLVE: 1, RECORD: 1, "ChunkSerializer.write": 1}:
        raise ValueError(f"Class-wide sensitive call sites changed beyond the retry: {delta}")
    result = {
        "successor_sha256": sha256(SUCCESSOR.read_bytes()).hexdigest(),
        "draft_sha256": DRAFT_SHA,
        "recovery_calls": report,
        "class_sensitive_call_sites_draft": dict(sorted(before.items())),
        "class_sensitive_call_sites_successor": dict(sorted(after.items())),
        "result": "PASS",
    }
    (OUT / "recovery-bytecode.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("PASS recovery moves no stock, appends nothing, and adds exactly one gated RESOLVED and witness record")


if __name__ == "__main__":
    main()
