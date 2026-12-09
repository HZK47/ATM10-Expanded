# Native Magic Workshop: Atomic Alloy at the Enchanting Apparatus

MAGIC-01 and COMP-01. An optional Ars Nouveau route for the late Mekanism Atomic Alloy stage. The original Metallurgic Infuser recipe is untouched, and no pack script removes or replaces it.

## The job

Atomic Alloy turns one Reinforced Alloy into the input for Ultimate Control Circuits and several late machines. Its only route is the Metallurgic Infuser fed 40 refined obsidian infusion. That needs the Infuser, power and a refined obsidian supply at the last step of the chain.

## The route

Recipe `atmx_magic_workshop:atomic_alloy_apparatus`, type `ars_nouveau:enchanting_apparatus`.

| Part | Value |
|---|---|
| Reagent on the Apparatus | one item of tag `mekanism:alloys/reinforced`, the same earned input the industrial recipe consumes |
| Four pedestals | Manipulation Essence, Earth Essence, Abjuration Essence, Source Gem, all consumed |
| Source | 3,000 per craft |
| Result | one `mekanism:alloy_atomic` |
| Conditions | `ars_nouveau` and `mekanism` loaded |

Repeat costs stay real. The reagent is not carried through, the pedestals are spent each time, and 3,000 Source is three times the costliest stock Apparatus recipe (1,000). Source is finite and paid for in this pack. The earned Reinforced Alloy is still required, so the route replaces only the final infusion.

## What makes it distinct from the Malum Magical Eye route

| | This route | Existing Malum route |
|---|---|---|
| Codec | `ars_nouveau:enchanting_apparatus`: `reagent`, `pedestalItems`, `result`, `sourceCost`, `keepNbtOfReagent` | `malum:spirit_infusion`: `input`, `extraInputs`, `spirits`, `result` |
| Station | Enchanting Apparatus with pedestals | Spirit Altar |
| Cost | Source plus Ars essences | Eldritch and Wicked spirits plus Hex Ash |
| Output | `mekanism:alloy_atomic`, a repeatable industrial intermediate | `endrem:magical_eye`, a one-off End progression item |
| Industrial option | exists and is preserved; this is a second way to make the same item | none exists; the eye route is the paid one |

The Apparatus codec rejects the Malum route's JSON, and the fixture asserts it.

## Verification

`python -B development/experiments/claude-native-magic-workshop/build.py` (workspace Java 21).

Static: provider jar hashes; recipe equals the reviewed bill; the industrial recipe's input tag, 40 refined obsidian and output are unchanged; both routes share the input tag and the output; each pedestal item has an Ars item model; no `kubejs` script mentions the industrial recipe; the stock Source maximum is 1,000.

Native: `AtomicAlloyApparatusFixture.java` bootstraps Minecraft, then parses the recipe with Ars Nouveau 5.13.5's own `EnchantingApparatusRecipe.Serializer.CODEC`. It checks every field, a decode, encode and decode round trip, rejection when each of the five required fields is removed, rejection of an unknown item, acceptance of the stock `warp_scroll_copy` recipe, and rejection of the Malum route. A broken recipe was also fed to the fixture by hand and it failed, so the harness can reject.

Result in `evidence.json`.

## Not verified

Minecraft was not launched. Untested: in-world Apparatus matching of the alloy tag and pedestals, Source debit from a real jar or relay, client sync of the recipe (the stream codec), JEI and EMI display, and multiplayer. Items are stubs in the fixture, so it checks the codec contract, not the item behavior. The recipe is not in any packaged candidate, quest, Field Manual page or `reference/` record.

## Balance note

Magic is not cheaper than the industrial route. Its value is an off-grid finish: no infuser, power or refined obsidian line at the end of the chain. Playtest the 3,000 Source figure before promotion.

## Rollback

Delete `config/openloader/packs/atmx_claude_native_magic_workshop` from a profile. The industrial recipe, the alloy item and all saves are unaffected because the recipe adds no item or block.
