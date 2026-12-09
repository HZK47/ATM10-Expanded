"""Print the proposed component_replacements entry that swaps the trial JAR 0.1.1 for 0.1.2.

Read-only: loads the named plan with build_candidate.load_plan and pins previous_sha256 to the component it finds.
The lead pastes the result into a new candidate plan. Run after build.py:
    py -3.13 -B development/experiments/claude-wave-bosses/abyssal-trial-mastery/make_plan_fragment.py [--plan NAME]
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

SOURCE = Path(__file__).resolve().parent
ROOT = SOURCE.parents[3]
sys.path.insert(0, str(ROOT / "development/tools"))
from build_candidate import encode_json, load_plan  # noqa: E402

COMPONENT = "leviathan-abyssal-trial"
ARTIFACT = ROOT / "testing/claude-wave-bosses/abyssal-trial-mastery/atmx-leviathan-abyssal-trial-0.1.2.jar"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", default="integrated-development-candidate-205")
    args = parser.parse_args()
    previous = load_plan(args.plan)["components"][COMPONENT]
    compiled = previous["compiled"]
    if [row["version"] for row in compiled] != ["0.1.1"]:
        raise SystemExit(f"{args.plan} does not ship trial 0.1.1; re-check before replacing")
    definition = json.loads(json.dumps(previous))
    definition["compiled"] = [compiled[0] | {
        "version": "0.1.2",
        "path": ARTIFACT.relative_to(ROOT).as_posix(),
        "sha256": hashlib.sha256(ARTIFACT.read_bytes()).hexdigest(),
        "source": SOURCE.relative_to(ROOT).as_posix(),
    }]
    fragment = {COMPONENT: {"definition": definition,
                            "previous_sha256": hashlib.sha256(encode_json(previous)).hexdigest()}}
    print(json.dumps({"component_replacements": fragment}, indent=2))


if __name__ == "__main__":
    main()
