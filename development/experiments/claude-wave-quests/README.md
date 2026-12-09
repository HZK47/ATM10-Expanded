# Quest continuations (`quest-continuity`)

Requirements: QUEST-01 (navigation, linked nodes, optional versus compulsory, consistent positions), QUEST-04 (in-game guide), and the structural checks of T-QUEST-01. Lane notebook: `reference/coordination/claude-wave-205/quests.md`.

## What it does

Expanded quest chapters used to sit only in the separate `ATM10 Expanded Guides` group, so a player reading an original chapter never saw the workshop that continues it. This component adds one link-only chapter, **Expanded Continuations**, at the end of each original group that Expanded extends:

| Group | Rows | Links |
| --- | ---: | ---: |
| Main Questline | 3 | 10 |
| Tech | 14 | 39 |
| Power | 1 | 3 |
| Storage | 2 | 6 |
| Resources | 2 | 4 |
| Exploration | 2 | 6 |
| Magic | 1 | 3 |
| Modern Industrialization | 1 | 3 |

Each row starts with one or two original anchor quests (`rsquare` links) and continues into the Expanded chapter's entry quests (`diamond` links). Links open the real quest and share its progress. The component adds **no quests, tasks, rewards or dependencies**. It edits no original file and no file owned by another component. A Field Manual entry, *Find Expanded Quests* (Operations, sortnum 1), explains the rows, the shapes, Expanded-only paths and how checkmark tasks work.

Ten Expanded chapters have no original counterpart: MineColonies construction, paid replication, Ad Astra, Malum and the mace. They stay in `ATM10 Expanded Guides`. `continuity_map.json` records why for each one.

## Files

- `continuity_map.json` is the only authored source. It lists host groups, rows with anchor quest IDs, Expanded-only chapters, and pending peer integrations. Pending entries are validated but never rendered.
- `build_continuity.py` renders `component/` and validates it.
- `quest_tree.py` loads the exact effective quest tree of a packaged candidate through `development/tools/audit_candidate_quests.installed_quest_resources`, which checks the archive and lock hashes. `snbt.py` is a small analysis-only SNBT reader.
- `test_continuity.py` holds 11 negative cases that the validator must reject.
- `component/` holds the generated files (8 chapters, 1 lang file) and the authored manual entry.
- `proposed/quest-continuity.json` is a proposed candidate plan. The lead owns package plans.

## Reproduce

```
py -3.13 -B development/experiments/claude-wave-quests/build_continuity.py reference/audits/integrated-development-candidate-205.json --check --parser
py -3.13 -B development/experiments/claude-wave-quests/test_continuity.py reference/audits/integrated-development-candidate-205.json
```

Run without `--check` to regenerate `component/` after a map change. `--parser` writes a disposable run under `testing/claude-wave-quests/parser/<version>`. Delete that directory before running it again.

## Checks performed by the build

- Every Expanded chapter with quests is either hosted exactly once or listed as Expanded-only with a reason.
- Each anchor is an original quest, and at least one anchor in each row belongs to the host group.
- Continuations are the chapter's entry quests (1–3). Each is `optional: true`, and every quest in a hosted chapter has no rewards, which the manual states.
- No original quest depends on an Expanded quest. The whole-tree dependency graph has no cycle. Quest count and every dependency list are unchanged. Every link target exists.
- New IDs are deterministic (`sha256("atm10-expanded/continuity/…")`, 63-bit) and collide with no existing chapter, quest, link, task, reward or group ID.
- Each chapter's `order_index` (100) is higher than every chapter already in its group.
- Manual entry: its name is new, its category exists in the package, its `$(l:…)` targets exist, page 1 names every host group, and each page is 400 characters or less.
- With `--parser`, the composed tree is parsed by the locked FTB Library fixture (`ftb-library-neoforge-2101.1.39`, SHA-256 `ca64bd1b…9a95`).

## Verified (static and detached, 2026-12-09, against Integrated.205)

- The build passes, and `--check` reproduces `component/` byte for byte.
- Locked parser: 11 groups, 121 chapters, 4,984 quests and 283 links. 205 has 113 chapters and 209 links, so this adds 8 chapters and 74 links with no quest change.
- The Python reader matches the locked parser on the 205 tree (113 chapters, 4,984 quests, 209 links) across 1,049 SNBT files.
- No link target is hidden, invisible or repeatable.
- `QuestLink` in `ftb-quests-neoforge-2101.1.38.jar` (SHA-256 `3752657a…834b`) serializes `shape` and `size`, as `javap` and its constant pool show.
- The negative test rejects all 11 cases.

## Not verified (runtime, paused)

- That the FTB Quests GUI draws link `shape` as written, lists each chapter last in its group, and opens the target when a link is clicked.
- Patchouli rendering and page fit of the manual entry.
- Loading of the shared lang file `atmx_continuity.snbt` by the lang splitter. The earlier `atmx_navigation.snbt` used the same multi-chapter pattern and passed two native boots (`benchmarks/expanded-quest-navigation-3`).

## Save data and rollback

The component stores no save data. Links have no progress of their own, and chapter IDs are new. To roll back, remove `quest-continuity` from the integrated plan and rebuild. Quest completion is unaffected, because no quest ID, task or dependency changes.

## Dependencies

Requires FTB Quests `2101.1.38`. It depends on `field-manual` and on the 26 components that own the linked Expanded chapters, listed in `proposed/quest-continuity.json`. When a hosted chapter changes its entry quests, rerun the build. `--check` fails until `component/` is regenerated.
