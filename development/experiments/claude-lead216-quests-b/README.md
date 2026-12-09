# Lead 216 Integrated.216 quests II (`lead216-quests-216b`)

QUEST-02. New component, so `lead216-quests-216` stays frozen. One optional chapter `atmx_lead216_integrated_216_guides_b` (group `7151F58F79E0DD2D`, order_index 206): 4 quests, 6 tasks, 1 link. Checkmark or possession tasks, no rewards.

| Topic (source) | Component key in `depends_on` | Quests | Original linked |
| --- | --- | --- | --- |
| Gem fuel hold (`claude-lead216-resources-gem-fuel-hold`) | `iron-furnaces-gem-fuel-hold` | 1 | Iron Furnace `2748ACEAB96A5F60` |
| Simply Swords refits (`claude-lead216-weapons`) | `claude-lead216-weapons` | 2 | none exists |
| Render fast paths (`claude-lead216-perf`) | `client-render-fast-paths` | 1 (checkmark) | none exists |

Diamond Spear refit is not added: `lead211-quests-215` already has `spear_refit` and `spear_done`. `depends_on` also lists `lead211-quests-215` and `lead216-quests-216`, which the IDs were proven against.

```
py -3.13 -B development/experiments/claude-lead216-quests-b/build.py --check
py -3.13 -B development/experiments/claude-lead216-quests-b/verify.py --parser
```

Installed set: Integrated.214 server ZIP (`a6d52cff...fcfd`) plus the 215 and 216 components. Locked parser: 128 chapters, 5,035 quests, 304 links. `--parser` writes `testing/claude-lead216-quests-b/parser-216b/`; delete before repeating.

Unverified: FTB GUI and lang in game; item IDs checked against the Simply Swords jar and existing quests only; sources' runtime gaps. Rollback: remove the component.
