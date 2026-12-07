"""Create traceability records directly from the owner-approved source documents."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REF = ROOT / "reference"
REQ = ROOT / "requirements" / "ATM10_EXPANDED_REQUIREMENTS.md"
GOAL = ROOT / "requirements" / "ATM10_EXPANDED_GOAL.md"

EXPECTED = {
    REQ: "3a5906a5b81a6a5923dd1b1888bbb221da6e642506dc38e8e37f5d2282c05871",
    GOAL: "c6756b97e25ace3c8f367b55b670d620022037de3791e9f5b237795970779a7d",
}


def digest(path):
    raw = path.read_bytes()
    checksum = hashlib.sha256(raw).hexdigest()
    if checksum != EXPECTED[path]:
        raise ValueError(f"Unexpected authoritative revision: {path.name}")
    return raw, checksum


def write_once(path, data):
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(data.rstrip() + "\n")


def write_json(path, value):
    write_once(path, json.dumps(value, indent=2, ensure_ascii=False))


def source_record(path, raw, checksum, text):
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "bytes": len(raw),
        "lines": len(text.splitlines()),
        "sha256": checksum,
        "read_completely": True,
    }


def main():
    requirement_bytes, requirement_hash = digest(REQ)
    goal_bytes, goal_hash = digest(GOAL)
    requirements = requirement_bytes.decode("utf-8-sig")
    goal = goal_bytes.decode("utf-8-sig")
    if not requirements.rstrip().endswith("**End of ATMX-REQ-001.**"):
        raise ValueError("Missing ATMX-REQ-001 end marker")
    if not goal.startswith("/goal ") or "# 8. Completion policy" not in goal:
        raise ValueError("Missing execution goal or completion policy")

    headings = re.compile(r"^#{2,3} (.+?) \(([A-Z]+-\d{2})(?: — [^)]+)?\)\s*$")
    invariant = re.compile(r"^- \*\*(PHIL-\d{2}):\*\* (.+)$")
    numbered_tests = re.compile(r"^\| (T-[A-Z]+-\d{2}) \| (.+) \|$")
    candidate_pattern = re.compile(r"^\| (\d+) \| ([^|]+?) \| ([^|]+?) \|$")
    records = {}
    tests = []
    candidates = []
    candidate_section = False

    for line_no, line in enumerate(requirements.splitlines(), 1):
        if line.startswith("# 3. "):
            candidate_section = True
        elif line.startswith("## 3.1 "):
            candidate_section = False

        entry = headings.match(line)
        if entry:
            records[entry[2]] = (entry[1], line_no)
        entry = invariant.match(line)
        if entry:
            records[entry[1]] = (entry[2], line_no)
        if line.startswith("**MOD-01"):
            records["MOD-01"] = ("Approved mod acquisition inventory", line_no)

        test = numbered_tests.match(line)
        if test:
            tests.append({
                "id": test[1],
                "criterion": test[2],
                "source_line": line_no,
                "status": "NOT TESTED",
            })

        candidate = candidate_pattern.match(line)
        if candidate_section and candidate:
            candidates.append({
                "number": int(candidate[1]), "name": candidate[2], "scope": candidate[3],
                "source_line": line_no, "status": "PENDING", "evidence": [], "tests": [],
            })

    if [entry["number"] for entry in candidates] != list(range(1, 58)):
        raise ValueError("Expected the complete ordered inventory of 57 approved candidates")
    if len(tests) != 59 or len({test["id"] for test in tests}) != len(tests):
        raise ValueError(f"Unexpected or duplicate tests: {len(tests)}")
    if len(records) < 80 or any(f"PHIL-{number:02}" not in records for number in range(1, 13)):
        raise ValueError("Expected stable IDs for the full requirements document")

    test_groups = {
        "ENV": ["ENV", "OPS", "AUD", "DEL", "FILES", "MP"],
        "MOD": ["MOD", "AUD", "ARCH", "DEL", "FILES"],
        "RELEASE": ["ENV", "OPS", "MOD", "AUD", "DEL", "FILES", "MP", "PHIL"],
        "SAVE": ["PROG", "CHUNK", "ENERGY", "GRID", "REPL", "BIO", "XP", "ENCH",
                 "GEAR", "VEH", "CITY", "MP", "PERF", "OPS", "PHIL"],
        "PERF": ["ENV", "PERF", "CHUNK", "REVIEW", "DEL", "PHIL"],
    }
    invariant_groups = {
        "PHIL-01": ["PROG", "REPL", "BIO", "ENCH"],
        "PHIL-02": ["RES", "BIO", "XP", "REPL"],
        "PHIL-03": ["ENERGY", "GRID", "REPL", "COMBAT", "GEAR"],
        "PHIL-04": ["BOSS"],
        "PHIL-05": ["COMBAT"],
        "PHIL-06": ["ENCH", "COMBAT"],
        "PHIL-07": ["VEH"],
        "PHIL-08": ["PROG", "MP", "QUEST"],
        "PHIL-09": ["RES", "REPL", "PERF"],
        "PHIL-10": ["MOD", "RELEASE"],
        "PHIL-11": ["MP", "PERF", "SAVE", "RELEASE"],
        "PHIL-12": ["RELEASE", "PERF"],
    }
    coverage = []
    for requirement, (title, source_line) in records.items():
        group = requirement.split("-")[0]
        test_ids = []
        for test in tests:
            test_group = test["id"].split("-")[1]
            if (
                test_group == group
                or group in test_groups.get(test_group, [])
                or test_group in invariant_groups.get(requirement, [])
                or group in ("IND", "MAGIC") and test_group in ("PROG", "PERF", "QUEST")
                or group == "BOSS" and test_group in ("COMBAT", "BIO")
            ):
                test_ids.append(test["id"])
        coverage.append({
            "id": requirement, "title": title, "source_line": source_line,
            "status": "NOT STARTED", "implementation": [], "evidence": [],
            "related_acceptance_tests": test_ids, "additional_evidence_required": True,
        })

    acceptance = [
        "# Release verification plan",
        "",
        "Use the actual procedure and criteria in section 23 of ATMX-REQ-001. Test evidence "
        "belongs in the run record with the exact build, commands, world, logs and outcome.",
        "",
        "| Test | Authoritative criterion | Initial status |",
        "| --- | --- | --- |",
        *[f"| {test['id']} | {test['criterion']} | NOT TESTED |" for test in tests],
    ]
    write_once(REF / "TEST_PLAN.md", "\n".join(acceptance))
    write_json(REF / "IMPLEMENTATION_STATUS.json", {"requirements": coverage})
    write_json(REF / "audits" / "acceptance.json", {"tests": tests})
    write_json(REF / "MOD_STATUS.json", {
        "candidates": candidates,
        "additional_approved_resource": {"name": "Extra Data Models", "status": "PENDING"},
    })
    write_json(REF / "PROJECT_STATE.json", {
        "stage": "P0 baseline",
        "specification": source_record(REQ, requirement_bytes, requirement_hash, requirements),
        "execution_goal": source_record(GOAL, goal_bytes, goal_hash, goal),
        "completed": [
            "Local terminal preflight passed; workspace write and public network used application approval.",
            "Read the complete owner specification and Goal; preserved both original files.",
            "Matched local ATM10 version, archive integrity, and official CurseForge file identities.",
            "Verified the bundled NeoForge installer SHA-1 against official Maven.",
        ],
        "artifacts": {
            "input_client": "downloads/All-the-Mods-10-8.6.zip",
            "input_server": "downloads/ServerFiles-8.6.zip",
            "baseline_instance": "testing/baseline-8.6",
        },
        "known_good_build": None,
        "active_build": None,
        "latest_successful_tests": ["Preflight", "Archive CRC and SHA-256 verification"],
        "latest_failed_tests": [],
        "blocked": [],
        "decisions": "reference/DECISIONS.md",
        "remaining": [
            "Validate the unmodified baseline lifecycle and record the result.",
            "Inventory exact client references, server JARs and mod IDs.",
            "Resolve all approved candidates and dependencies.",
            "Implement and verify all tracked requirements and test the release artifacts.",
        ],
        "next": "Inspect installer outputs, then run the isolated ready/save/stop/restart smoke test.",
    })
    print(f"Loaded {len(coverage)} requirement IDs, {len(tests)} acceptance tests, {len(candidates)} approved candidates")


if __name__ == "__main__":
    main()
