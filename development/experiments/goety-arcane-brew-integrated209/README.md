# Goety Arcane Brews

MAGIC-01 and ALCH-01. Goety's Brewing Cauldron can use an Ars Nouveau Sourceberry Bush for Mana Regeneration or Magebloom for Spell Damage. The exact recipe IDs, base duration, ingredients, soul costs, and capacity costs match the reviewed draft. The Ars Brewing Stand recipes and mods keep their native behavior.

The two effects stay inside the exact Ars potion limits when bottled by Goety. Level I can last up to 9,600 ticks. Level II can last up to 3,600 ticks. Goety's existing strength and duration augments still work below these limits, and their capacity and costs retain their usual rules. A mixed bottle can still apply a stronger unrelated effect. Including one of these recipes cannot make a higher-potency Ars effect available for a Pylons card. Pylons settings and cards keep their existing behavior.

Goety 3.2.3 supplies no native per-effect amplifier field for its brewing recipe. The narrow adapter runs once in BrewCauldronBlockEntity.getBrew after the native augments, just before the native effect component is written. It changes only the two Ars registry keys. The native bottle type, duration within the ceiling, ambient and visibility flags, custom color calculation, other effects, and all block effects keep the same producer path. No recipe, config, or language asset from the author lane was edited.

## Rebuild and selection

Run from the workspace root.

    python -B development/experiments/goety-arcane-brew-integrated209/build.py

The builder verifies all four exact Integrated.209 archive pairs, both packages' resource ownership, native Goety, Ars, Pylons and OpenLoader pins, the one native Mixin site and the two exact recipes. It exercises Goety's real codec and native item effect roundtrip using detached client and dedicated distribution selections. It checks absent fields, invalid registry IDs, unamplified and strong effects, native duration edges, infinite source values, hidden display flags, unrelated utility effects, content order and native color. The normal base composer verifies shared artifact installation and compares unchanged assets to .209.

Select the complete goety-arcane-brews component from the isolated proposal. No save fields are added. To roll back, stop both sides and restore the matching preceding package. Already-produced bottles use the native Goety effect component and remain readable. The Mixin, cauldron payments, playback on an actual server, JEI display and Pylons charging require live acceptance.

## Integrated.210 retarget and evidence (verify-goety-rail-211)

build.py now pins the four Integrated.210 receipts (base, mobility-1, skyfall-1, stellar-1) in reference/audits, composes against integrated-development-candidate-210 and writes to testing/verify-goety-rail-211/goety-arcane-brew-build. The directory name still says 209 for history. The Java, recipes and guide are unchanged.

Implementation evidence (static and detached only): build passed on all four variants. Jar atmx-goety-arcane-brew-limits-0.1.0.jar sha256 df08a3d275d7bbd41d8bd22019bffdc88010f5a5d18eec8d8ed00ceb629413e5. Native Goety allows enhancement levels 0 to 3, while the Ars effects stop at amplifier 1 (3,600 ticks strong, 9,600 ticks long). The hook clamps the two Ars effects to amplifier 1 and those durations, and 67 detached controls pass on both dedicated and client sides. proposed-plan-integrated210.json (sha256 57287a72f8d5298965567cec7ea33cda255cd980fb14671fe92c1dc1d2d03177) is the proposed additive plan. Its jar path is under testing/verify-goety-rail-211 and must be relocated if the lead freezes the jar elsewhere. Composition succeeded on the base 210 plan only.

Runtime evidence: none. No Minecraft launch, no live cauldron, Mixin application, JEI or Pylons check.
