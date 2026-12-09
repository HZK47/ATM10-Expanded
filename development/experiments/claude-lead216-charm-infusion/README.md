# Potion Charm permanence bound

MAGIC-01 and ALCH-01. Apotheosis 8.9.0 `apotheosis:infusion/potion_charm` installs Unbreakable on any charm, so the charm refreshes its effect forever. `finite-combat-buff-sources` covers Regeneration, Resistance and Absorption (native pulses pay durability, infusion declined) and `finite-fire-resistance-charms` covers Fire Resistance. Their design leaves utility charms on the provider's infusion rules. This component closes the remaining non-utility effects with the provider's own data hook: the `apotheosis:potion_charm_blacklist` potion tag (native value list is empty), merged with `replace:false` from an OpenLoader pack.

## What is blocked

Strength (3 potions) and Turtle Master (3, Resistance III or IV) from vanilla; Apothic Attributes Flying (3, creative flight), Vitality (3, healing received) and Knowledge (3, experience gain). Each is a permanent combat, flight or XP bonus the finite components never touched. The first effect check in the finite mixins misses Turtle Master (Slowness is first).

## Why it is not free

It only removes eligibility. No item, recipe or effect is added. Because `PotionCharmItem.isValidPotion` (read from bytecode) consults the tag and both `PotionCharmRecipe` (crafting) and `CharmInfusionRecipe` (infusion) call `isValidPotion`, those potions can neither be crafted into a charm nor infused. They get no finite route either, which is stricter than paid; a later paid finite component can lift an entry.

## Classification (checked by verify.py)

Every potion in the vanilla list plus every Apothic Attributes potion named in its brewing mixes is in exactly one class: FINITE (existing components), BLOCKED (this tag, exactly equal to the tag file), UTILITY (night vision, invisibility, leaping, swiftness, water breathing, luck, slow falling, Haste; permanence stays allowed by the design), INERT (harmful, instant or effect-less). The only potions that can still be permanent are the UTILITY set, listed in `testing/claude-lead216-charm-infusion/verification.json`. Verify fails on any unclassified Apothic potion.

## Verification

    py -3.13 -B development/experiments/claude-lead216-charm-infusion/verify.py

Static: pins the four Integrated.215 receipts and ZIPs, checks the native blacklist is empty and wiring in the Apotheosis classes, no existing infusion-recipe or tag override in any variant, and identical composed overlay bytes on both sides. No file of the two finite components needs replacing.

Unverified (no launch): that infusion actually refuses a blacklisted charm in the enchanting table (bytecode shows `isValidPotion` referenced from `CharmInfusionRecipe`, not its exact branch); that the tick path does not honor the tag, so already existing Strength and similar charms (loot, quest items, earlier infusions) keep working; the vanilla potion list is hard-coded from 1.21.1, and potions added by other mods outside Apothic Attributes (for example Iron's Spells or Ars Nouveau registered potions) were not enumerated and stay at provider rules.

Selection: component `claude-lead216-charm-infusion`, requires openloader only, both sides. Rollback: drop the component.

## Resistance and Absorption (resolved by blocking)

`finite-combat-buff-sources/resistance-and-absorption` (Resistance, Absorption charms) is not a component of Integrated.215 (only `finite-regeneration-charms` and `finite-fire-resistance-charms` are selected; the Resistance and Absorption build last appears in plan 123). The lead decided not to select it, so the six `apothic_attributes` resistance and absorption potion IDs are in the tag and classed BLOCKED: no new Resistance or Absorption charms, finite or permanent. Selecting that component later would need these six IDs removed.
