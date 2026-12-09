# Post-Star boss route

BOSS-01, QUEST-01, QUEST-03 and QUEST-04. Also covers ticket S14-07 (fixed-tier boss route guide). This change touches only data and guide files. It adds no JAR, recipe, loot, config or save data.

## The gap

BOSS-01's `remaining` field in `reference/IMPLEMENTATION_STATUS.json` says: *"Make the shipped optional post-Star boss route discoverable from native progression and worked quest guidance."* Integrated.200 ships the post-Star route as the Leviathan Abyssal Trial (`leviathan-abyssal-trial`, `leviathan-abyssal-victory` and `leviathan-sunken-city-mastery`). Players had no way to find it:

1. **Quest book.** No other chapter links to the "Leviathan Abyssal Trial" chapter. The ATM Star follow-up chapter, "Optional Projects After the ATM Star" (`atmx_after_atm_star`), covers Patrick Bee, Starry Bee, Star Shards and AE2 but never mentions the trial. The trial's first two quests were bare checkmarks that anyone could tick.
2. **Field Manual.** The Boss Routes category covers Twilight, the Wither, Ignis and the End. The overview says "The ATM Star is never a prerequisite for the routes in this guide." No page covers the Leviathan, the trial commands (`/atmxleviathan`, `/atmxleviathanchallenge`) or the paid Ignis rematch commands (`/atmxignisrematch`).

## What this component changes

| File (pack-relative) | Kind | Change |
| --- | --- | --- |
| `config/ftbquests/quests/chapters/atmx_leviathan_abyssal_trial.snbt` | successor of `abyssal-trial-quests` | Quest 1 now depends on the base ATM Star quest `05850541675B2493` and the base Leviathan quest `746DE905D45A396C`. Its checkmark is replaced by the native advancement task `cataclysm:kill_leviathan`, criterion `ignis` (that is Cataclysm's actual criterion name). Quest 2's checkmark is replaced by an item task that checks for one `cataclysm:abyssal_sacrifice` without consuming it. Quests 3 and 4 are unchanged. |
| `config/ftbquests/quests/lang/en_us/chapters/atmx_leviathan_abyssal_trial.snbt` | successor | New task titles. The quest descriptions state what each task observes and what the server command still decides. The subtitle names both entry points. |
| `config/ftbquests/quests/chapters/atmx_after_atm_star.snbt` | successor of `endgame-route` | Adds one quest link (`AD1EB884B976F47D`) at x 0, y 4 to trial quest `4BCA4711B55DADDB`. |
| `config/ftbquests/quests/lang/en_us/chapters/atmx_after_atm_star.snbt` | successor | The subtitle describes the new bottom row. The AE2 row is now called the middle row. |
| `kubejs/assets/atm10expanded/patchouli_books/field_manual/en_us/entries/boss_route_post_star.json` | **new** | "After the Star: Abyssal Trial" (sortnum 50, seven pages). It covers the first victory, both native Abyssal Sacrifice recipes, arming the trial, the 60% phase window and the payout. It links to Cataclysm Rematch Supplies, Dead King Rematches and Ignis, and explains the paid Ignis rematch commands. |
| `kubejs/.../entries/boss_route_overview.json` | successor of `field-manual-boss-routes` | Page 2 now says "not a prerequisite for any of these routes". A new page 4 links to the post-Star entry. |
| `kubejs/.../categories/boss_routes.json` | successor | Only the description changes: it now mentions the optional post-Star Leviathan. |

The quest and link IDs, chapter ID, group, order and positions stay the same. The only new IDs are `DF262C7D0E342DF9` (Leviathan advancement task), `32EB8239EEC52306` (Abyssal Sacrifice item task) and `AD1EB884B976F47D` (quest link). The retired checkmark task IDs are `1734492378D17CE0` and `6882B50D86B17818`.

### Why these task types

- `cataclysm:kill_leviathan` is the only native per-player signal for a Leviathan kill. It does **not** prove the *paid* personal record that the trial needs. The quest text says so and directs players to `/atmxleviathan status`. The trial command still makes the decision, so a team member's checkbox cannot unlock the trial.
- The item task only checks inventory (`consume_items: false`). The altar still takes the real offering.
- Quest 3 (the earlier phase) stays a checkmark because no game event marks that moment. Its description now says the player ticks it.
- The chapter uses `progression_mode: "flexible"`, so the new cross-chapter dependencies draw the route without blocking task progress.

## Exact dependencies

Integrated.200 (`0.1.0-dev.integrated.200`, parent `0.1.0-preview.20`). Server ZIP and client ZIP hashes are recorded in `evidence.json`.

- FTB Quests `2101.1.38` and FTB Quests Lang Splitter `1.0.7`, the same versions as the owning components.
- Patchouli `1.21.1-93-NEOFORGE`, KubeJS `2101.7.2-build.381`, and the existing `field-manual` component.
- L_Ender's Cataclysm `1.21.1-3.33`, SHA-256 `371956d0c2e3b56729ee93b955e936875d210e372fe734cdb74326d89ef79875`. Provides `data/cataclysm/advancement/kill_leviathan.json` and `recipe/abyssal_sacrifice{,2}.json`.
- Base ATM10 8.6 quest book: quests `05850541675B2493` (ATM Star) and `746DE905D45A396C` (The Leviathan) in `chapter_2_the_star.snbt` and `cataclysm.snbt`.
- Commands and the advancement named by the guide come from components already in Integrated.200: `atmx-leviathan-abyssal-trial-0.1.1`, `atmx-leviathan-sunken-city-mastery-0.1.0` and `atmx-paid-ignis-rematch-0.1.3.1`.
- Link targets owned by other components: `cataclysm_rematch_supplies` and `dead_king_rematch`. Both are in Integrated.200. If either is removed, its link renders as a dead link, but the rest of the guide is unaffected.

## Install

Because an overlay destination can only have one owner, `build_candidate.py` rejects a second owner. These files therefore ship as **replacements of the three owning components**, not as a new component. `plan-fragment.json` contains ready `component_replacements` entries for `abyssal-trial-quests`, `endgame-route` and `field-manual-boss-routes`. Each entry carries the `previous_sha256` that `load_plan` checks against Integrated.200, and every overlay is listed per file, so unchanged files keep their original source directory.

1. Regenerate the fragment if the parent plan moves: `py -3.13 -B development/experiments/claude-player-systems/post-star-boss-route/make_plan_fragment.py`. It only reads plans. It refuses to run if a replacement would drop a file the old directory overlay shipped.
2. The lead copies the three entries into a new candidate plan's `component_replacements` and builds as usual, for example `build_candidate.py 0.1.0-dev.integrated.201 --plan ... --verify-dependencies`.
3. Run `verify.py --packaged-dir` against the new candidate to check the exact client, server and lock bytes. Use `--candidate-dir` to check a baseline before applying this component.

Both client and server receive the files under `config/` and `kubejs/assets/`, as the owners already ship them.

## Rollback

Delete the three replacement entries from the plan and rebuild. The previous files return unchanged from their owner directories. No world data, SavedData or advancement is written by this component. FTB stores progress for the two new task IDs. After rollback, those entries are orphaned and FTB ignores them. Teams that had ticked the old checkmarks keep that historical progress, and it becomes visible again after a rollback. On a world that applies this successor, those teams must satisfy the new item and advancement tasks once. That should be immediate for anyone who already holds a Sacrifice or the Cataclysm advancement.

## Evidence

**Verified offline** (`verify.py`, 38/38 checks, written to `evidence.json`):

- The successor targets exist in both Integrated.200 archives, and the new entry overwrites nothing.
- The three new FTB IDs are unique against 20,619 IDs from the base 8.6 book and every packaged chapter. Every other ID already exists. Only the two checkmark task IDs are retired.
- All dependencies and quest links resolve. Every quest and task has English text.
- The Cataclysm JAR hash matches. `kill_leviathan` has criterion `ignis` on `cataclysm:the_leviathan`. The guide lists exactly the ingredients of the two native Sacrifice recipes.
- The trial companion ships `abyssal_victory` with criterion `witnessed`.
- The command words (`atmxleviathanchallenge`, `atmxleviathan`, `atmxignisrematch`, `arm`, `enroll`, `status`) appear in the shipped JARs. This is a weak string presence check, not a parse of the command tree. The syntax itself is taken from the owning components' READMEs.
- Every Patchouli link resolves to a packaged or new entry. Only macros the book already uses appear (`$(l:)`, `$(bold)`). No page is longer than the longest existing page (366 ≤ 476 characters). The category change touches only `description`.

A separate bracket-balance check passes on all four SNBT files. The trial chapter differs from its predecessor only on the two task lines and the added dependency line.

**Not verified (needs an authorized launch):**

- FTB Quests actually parses the successor files. Cross-chapter dependencies and links render as expected in the quest screen.
- The advancement task completes on a real Leviathan kill. The item task detects a carried Sacrifice.
- The Patchouli pages fit on screen at the default GUI scale (length is measured against existing pages only), and the links open.
- Live trial behavior itself, which is owned by `leviathan-abyssal-trial`.
- `build_candidate.py` accepting the fragment. It was not run, because it writes to `testing/packaged-candidates/`, which is shared packaging output.

T-BOSS-01 and the QUEST tests in `reference/TEST_PLAN.md` remain open for this component.
