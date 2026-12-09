# Lead 211 feature quests (`lead211-feature-quests`)

Requirements: QUEST-02 (coverage of features that shipped with no quest) and QUEST-01 (optional versus compulsory, links to original quests). Lane notebook: `reference/coordination/claude-wave-205/lead211-quests.md`.

## What it adds

Three optional FTB Quests chapters in the `ATM10 Expanded Guides` group (`7151F58F79E0DD2D`), at `order_index` 200, 201 and 202. The 211 package has no quest for any of these features. Every quest is `optional`, has no rewards, and is a possession or checkmark task (items are never consumed).

| Chapter | Documents (component) | Original quests linked |
| --- | --- | --- |
| Plague Bringer Weapon Routes | `plague-seeker-bow-delivery`, `plague-wyvern-bow-delivery`, `cataclysm-laser-plague-delivery` | Seeker Bow `7509E4093010EA4C`, Wyvern Bow `0AE930BA037DC565`, Laser Gatling `5EDB5A2D744CE415` |
| Goety Arcane Brews | `goety-arcane-brews` | Ars Nouveau Spell Books `64D0E66CB4FBEC82`, Pylons Potion Filter `09D18512037386C1` |
| Free Chunk Loaders Are Closed (6 checkmark quests plus a Stabilizer pointer) | the six Integrated.212 chunk-provider holds (AE2 Spatial Anchor, Compact Machines, Steve's Carts, Ars Additions, Goety blocks, PneumaticCraft drones) | Project quest `4A361B5203F6604C` One Stabilizer, One Furnace, linked by exact ID |

Each chapter holds `quest_links` to those original quests, and the first Expanded quest of each path depends on the original anchor. No original quest depends on a new one. The plan depends on `quest-continuity` only to keep the 211 quest set a prerequisite; it does not edit its files.

Player text is taken from the component READMEs and the shipped Field Manual entry for Arcane Brews. It states only behaviour those documents claim. Runtime acceptance of the underlying mechanics is unchanged and still open.

## Files

- `build.py` is the only authored source (content tables) and renders `component/` (2 chapters, 2 English lang files). Run `build.py --check` to confirm the files match.
- `verify.py` loads the exact effective 211 tree through `claude-wave-quests/quest_tree.py` (read-only, output redirected to `testing/claude-lead211-quests`). It proves SNBT parses, every new ID is unique against all 19,022 installed object IDs and the 4,893 original quests, links and dependencies resolve, no installed file or lang key collides, and positions do not overlap. `--parser` also parses the composed tree with the locked FTB Library fixture.
- `proposed-plan.json` is a proposed additive plan. The lead owns package plans and ledgers.

## Reproduce

```
py -3.13 -B development/experiments/claude-lead211-quests/build.py --check
py -3.13 -B development/experiments/claude-lead211-quests/verify.py --parser
```

`--parser` writes `testing/claude-lead211-quests/parser/<version>`. Delete that directory before repeating it.

## Rollback

Remove `lead211-feature-quests` from the plan and rebuild. No save data is added. Quest completion of the new quests is lost; original progress is unaffected.

## Unverified

FTB GUI layout and click-through, lang loading in game, and the runtime behaviour of the documented mechanics. No Minecraft launch was made.

## Cauldron item

`goety:witch_cauldron` was confirmed from the pinned Goety 3.2.3 JAR: it is the only cauldron name in `ModBlocks` besides Void and End cauldrons, its lang name is Witch's Cauldron, and it is registered for `BrewCauldronBlockEntity`, the class the `BrewCauldronOutputMixin` targets. There is no `brew_cauldron` or `brewing_cauldron` item.
