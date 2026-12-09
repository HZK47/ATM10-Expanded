"""Write plan-fragment.json: the component_replacements a lead can paste into a new candidate plan.

Run from the repository root:
    py -3.13 -B development/experiments/claude-player-systems/post-star-boss-route/make_plan_fragment.py

It resolves the Integrated.200 plan with build_candidate.load_plan (read-only),
pins each replaced component's current definition hash exactly as
build_candidate checks it, and lists every file explicitly so unchanged files
keep their original source. It never writes under development/packaging.
"""

import json
import sys
from pathlib import Path

COMPONENT_DIR = Path(__file__).resolve().parent
REPO_ROOT = COMPONENT_DIR.parents[3]
sys.path.insert(0, str(REPO_ROOT / "development" / "tools"))

from build_candidate import load_plan, hash_bytes  # noqa: E402  (project tools import by module name)
from build_release import encode_json  # noqa: E402

PARENT_PLAN = "integrated-development-candidate-200"
SELF = COMPONENT_DIR.relative_to(REPO_ROOT).as_posix()
QUESTS = "config/ftbquests/quests"
MANUAL = "kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us"


def file_overlay(source_dir, relative):
    return {"source": f"{source_dir}/{relative}", "destination": relative}


def main():
    plan = load_plan(PARENT_PLAN)
    components = plan["components"]

    # Unchanged files keep their original owner directory as the source.
    endgame_source = "development/experiments/quest-navigation/endgame-route"
    boss_source = "development/experiments/boss-tier-routing"
    trial_source = "development/experiments/leviathan-abyssal-victory"

    replacements = {
        "abyssal-trial-quests": [
            file_overlay(SELF, f"{QUESTS}/chapters/atmx_leviathan_abyssal_trial.snbt"),
            file_overlay(SELF, f"{QUESTS}/lang/en_us/chapters/atmx_leviathan_abyssal_trial.snbt"),
        ],
        "endgame-route": [
            file_overlay(SELF, f"{QUESTS}/chapters/atmx_after_atm_star.snbt"),
            file_overlay(SELF, f"{QUESTS}/lang/en_us/chapters/atmx_after_atm_star.snbt"),
            file_overlay(endgame_source, f"{QUESTS}/chapters/atmx_first_atm_star.snbt"),
            file_overlay(endgame_source, f"{QUESTS}/lang/en_us/chapters/atmx_first_atm_star.snbt"),
        ],
        "field-manual-boss-routes": [
            file_overlay(SELF, f"{MANUAL}/categories/boss_routes.json"),
            file_overlay(SELF, f"{MANUAL}/entries/boss_route_overview.json"),
            file_overlay(SELF, f"{MANUAL}/entries/boss_route_post_star.json"),
            *(file_overlay(boss_source, f"{MANUAL}/entries/boss_route_{name}.json")
              for name in ("end", "ignis", "twilight", "wither")),
        ],
    }

    # Each overlay source must exist; the old whole-directory overlay must cover the same unchanged files.
    old_sources = {"abyssal-trial-quests": trial_source, "endgame-route": endgame_source, "field-manual-boss-routes": boss_source}
    fragment = {"parent_plan": PARENT_PLAN, "component_replacements": {}}
    for name, overlays in replacements.items():
        previous = components[name]
        for overlay in overlays:
            if not (REPO_ROOT / overlay["source"]).is_file():
                raise SystemExit(f"Missing overlay source: {overlay['source']}")
        old_files = {p.relative_to(REPO_ROOT / old_sources[name]).as_posix()
                     for p in (REPO_ROOT / old_sources[name]).rglob("*") if p.is_file()
                     and p.suffix in (".json", ".snbt") and p.relative_to(REPO_ROOT / old_sources[name]).parts[0] in ("config", "kubejs")}
        new_files = {o["destination"] for o in overlays}
        if not old_files <= new_files:
            raise SystemExit(f"{name} would drop files: {sorted(old_files - new_files)}")
        definition = dict(previous)
        definition["overlays"] = overlays
        fragment["component_replacements"][name] = {
            "previous_sha256": hash_bytes(encode_json(previous)),
            "definition": definition,
        }

    out = COMPONENT_DIR / "plan-fragment.json"
    out.write_text(json.dumps(fragment, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
