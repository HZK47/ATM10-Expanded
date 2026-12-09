# Lead 216 quest continuations (`lead216-quest01-continuations`)

QUEST-01 ("link prior milestones across host quest chapters"). Same mechanism as `quest-continuity` (`development/experiments/claude-wave-quests`, which added 8 chapters and 74 links): link-only chapters at the end of each original host group. Anchors are original quests (`rsquare` links) and continuations are optional guide quests (`diamond` links). The component adds no quests, tasks, rewards or dependencies and edits no existing file.

Eight chapters `atmx_continuity_216_<host>` (title "Expanded Continuations II", order_index 101, above the existing 100 in every host group) with 61 links over 8 host groups (Main, Tech, Power, Resources, Exploration, Magic, Modern Industrialization, Tools and Gear), plus one lang file (9 files). Storage has no new rows. Guide chapters covered: Integrated.213 (`lead211-feature-quests`: chunk loaders, Goety brews, plague bows), 214, 215, 216 and 216b. 39 of 142 guide quests are linked; the rest stay in `ATM10 Expanded Guides`. Rows are in `build.py` `HOSTS`.

Reproduce: `py -3.13 -B development/experiments/claude-lead216-quest01/build.py --check` (add `--parser` for the locked FTB Library check; delete `testing/claude-lead216-quest01/parser/` first).

The build pins the Integrated.214 server ZIP (`a6d52cff...fcfd`), installs the 215, 216 and 216b guide components on top, and checks: anchors are original quests with one in the host group, continuations are optional with no rewards, IDs unique, order_index last in each group, quest count and every dependency list unchanged, no original quest depends on a guide quest, no dependency cycle, every link target exists. Locked parser: 11 groups, 136 chapters, 5,035 quests, 365 links (214 package 5,012 quests / 294 links; the previous guide components added the rest).

`depends_on`: `quest-continuity` and the five guide components. Unverified: GUI layout and link click-through in game; the existing Field Manual entry *Find Expanded Quests* still describes only the first continuation chapter and is not edited. Rollback: remove the component; no save data, completion is unaffected.
