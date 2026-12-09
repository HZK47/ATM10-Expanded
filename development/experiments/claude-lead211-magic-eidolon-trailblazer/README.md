# Eidolon Trailblazer Draught

MAGIC-01 (section 15.3, alchemy and rituals). Eidolon: Repraised has one project production role, the Cave Descent Draught. This adds a second paid, bounded utility to the native Crucible without a new item, effect, saved field or Java.

## Recipe

Native Crucible over a lit Campfire with one bucket of water. Step 1: one ordinary Potion of Swiftness. Step 2: one Enchanted Ash and two stirs. Step 3: one ordinary Potion of Leaping. Result: one standard potion item named Trailblazer Draught with Speed I for 1,100 ticks and Jump Boost I for 900 ticks. Both are below the 1,200-tick Pylons threshold used by the Cave Descent Draught. Inputs use strict potion-component matching, so extended, enhanced, splash or lingering potions do not qualify. Recipe ID: `atmx_eidolon_trailblazer:trailblazer_draught`. Enchanted Ash comes from Eidolon's own Bone route. Field Manual entry: `eidolon_trailblazer_draught` in the operations category.

## Dependencies and selection

The component `eidolon-trailblazer-draught` depends on `eidolon-ritual-utility` (it owns the Eidolon 0.5.0.9 provider, Curios and OpenLoader) and `field-manual`. Select the three files in `proposed-plan.json` on both sides. The parent pins are preview.20. Rollback: drop the component. Nothing is saved to the world.

## Verification

    py -3.13 -B development/experiments/claude-lead211-magic-eidolon-trailblazer/verify.py

Static evidence only: it pins the four Integrated.211 receipts, client and server ZIPs and shared locks by SHA-256, and the Eidolon JAR. It confirms the provider is selected on both sides in each variant. It checks that no overlay path, pack or recipe ID matches anything in the packages. It checks that no publisher or packaged Crucible recipe has the same steps. It confirms the effects are two level-I effects under the Pylons threshold, and that an in-memory composition on each variant carries identical overlay bytes on both sides. Output: `testing/claude-lead211-magic/verification.json`.

Runtime evidence: none. The Crucible phase timing, the live recipe load, the resulting potion and its effects, and Pylons behavior are unverified because no Minecraft launch was made. The recipe uses Eidolon's native Crucible schema as read from the publisher JAR, not a live game load.
