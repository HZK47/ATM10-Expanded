# Lead 211 Integrated.215 quests (`lead211-quests-215`)

QUEST-02 coverage for the Integrated.214 and .215 additions. A new component, so `lead211-feature-quests` (213) and `lead211-quests-214` stay frozen.

One optional chapter, `atmx_lead211_integrated_215_guides` (group `7151F58F79E0DD2D`, order_index 204), with 13 quests, 26 tasks and 6 links. Tasks are possession or checkmark only. No rewards, every quest is optional.

| Topic (source) | Component key in `depends_on` | Quests | Original quest linked |
| --- | --- | --- | --- |
| Diamond Spear refit (`claude-lead211-weapons-diamond-spear-refit`) | `claude-lead211-weapons-diamond-spear-refit` | 2 | none exists |
| Titanium Arc Furnace route (`claude-lead211-progression-titanium-arc`) | `titanium-arc-route` | 2 | Titanium Ingot `22B8D57337944D9C` |
| Moon village Black Eye (`claude-lead211-exploration-moon-village`) | `end-progression` (replacement) | 2 | none exists |
| Fission meltdown hold (`claude-lead211-nuclear-fission-meltdown-hold`) | `fission-meltdown-hold` | 1 | Fission Reactor `7E3C84D7FCEC9D52` |
| Amethyst fuel hold (`claude-lead211-resources-amethyst-fuel-hold`) | `iron-furnaces-amethyst-fuel-hold` | 1 | Iron Furnace `2748ACEAB96A5F60` |
| Mace socket tiers (`claude-lead211-defense-mace-sockets`) | `atm-mace-socket-tiers` | 3 | Allthemodium, Vibranium, Unobtainium Mace `44D5EDB8711EC7A0`, `68E6AE1B9EBCEFFF`, `0A9D5C5D2F4CDCC3` |
| Corrosion Ward (`claude-lead211-enchanting-corrosion-ward`) | `claude-lead211-enchanting-corrosion-ward` | 2 | none exists |

Player text comes from each source's README. No original quest depends on a new one.

## Reproduce

```
py -3.13 -B development/experiments/claude-lead211-quests-215/build.py --check
py -3.13 -B development/experiments/claude-lead211-quests-215/verify.py --parser
```

`verify.py` treats the 211 package, the first component and the 214 component as installed content and proves: SNBT parses, new IDs are unique against every installed object ID, the 4,893 original quests, links and dependencies resolve, no file or lang key collides, order_index is above every existing group chapter, and the locked FTB Library parser accepts the composed tree. `--parser` writes `testing/claude-lead211-quests-215/parser-215/`; delete it before repeating.

Unverified: FTB GUI layout, lang loading and click-through in game; item IDs for the two spears come from the source README. Rollback: remove the component and rebuild. No save data.
