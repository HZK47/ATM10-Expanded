# Lead 211 Integrated.214 quests (`lead211-quests-214`)

QUEST-02 coverage for the Integrated.214 additions. This is a separate component because `lead211-feature-quests` (`claude-lead211-quests`) is packaged in Integrated.213 and stays frozen.

One optional chapter, `atmx_lead211_integrated_214_guides` (group `7151F58F79E0DD2D`, order_index 203), with 8 quests, 14 tasks and 5 links. Tasks are possession or checkmark only. No rewards, and every quest is optional.

| Topic | Quests | Original quest linked |
| --- | --- | --- |
| Knightmetal Axe refit (`claude-lead211-weapons-knightmetal-axe-refit`) | refit, hold the axe | Knightmetal Tools `607D592CE102C82E` |
| Shock Ward (`claude-lead211-enchanting-shock-ward`) | craft the book, ward Netherite Leggings | Netherite Armor `074EC1E636CD6605` |
| CraftOS Create stress monitor (`computercraft-create-stress-monitor`) | attach a Stressometer, run the monitor | Create Stress `48BE7DAC5082044D` |
| Boss Masher guards (`boss-masher-spawn-guard`, `if-boss-guard`) | Mob Grinding Utils guard, Industrial Foregoing duplicator guard | Entity Spawner `39E822440E7D2E04`, Mob Duplicator `15551AC6C68E12E0` |

Player text comes from each component's README. The first quest of each topic depends on its original anchor. No original quest depends on a new one.

## Reproduce

```
py -3.13 -B development/experiments/claude-lead211-quests-214/build.py --check
py -3.13 -B development/experiments/claude-lead211-quests-214/verify.py --parser
```

`verify.py` loads the 211 package plus the first component's six files as installed content and proves: SNBT parses, the new IDs are unique against every installed object ID (211 plus first component) and the 4,893 original quests, links and dependencies resolve, no file or lang key collides, order_index is above every existing group chapter, and the locked FTB Library parser accepts the composed tree. `--parser` writes `testing/claude-lead211-quests/parser-214/`; delete it before repeating.

Unverified: FTB GUI layout, lang loading and click-through in game.
Rollback: remove the component and rebuild. No save data.
