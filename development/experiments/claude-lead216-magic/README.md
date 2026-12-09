# Eternal Stella charm bound

MAGIC-01 and ALCH-01. Forbidden Arcanus has no project component. Its Eternal Stella (Hephaestus Forge tier 3 ritual, ATM10 variant: Allthemodium Ingot main item, three Xpetrified Orbs, one Stellarite Piece, 82 aureal, 1000 blood, 1 soul) is applied in a smithing table by the `forbidden_arcanus:eternal` item modifier. The modifier removes `minecraft:damage` and `minecraft:max_damage` from any item that has them, with only Elytra excluded. Applied to an Apotheosis Potion Charm, whose potion pulse is metered by that durability, it turns a finite charm into a permanent-potion charm. That route sits outside the finite charm components (`finite-combat-buff-sources`, `finite-fire-resistance-charms`), which pay durability per pulse and treat unbreakable charms as unable to pay.

## Change

One merging item tag, `data/forbidden_arcanus/tags/item/modifier/eternal_incompatible.json` (`replace: false`), adds `apotheosis:potion_charm` to the modifier's own `incompatible_items` list, which the modifier reads as `#forbidden_arcanus:modifier/eternal_incompatible`. Elytra stays excluded. No recipe is edited, so the Stella ritual and its cost are unchanged; the Stella still works on every other damageable item. The change removes a capability and creates no item, resource or energy, so it cannot be free or stack with anything.

## Not covered

Apotheosis's own charm infusion (`apotheosis:infusion/potion_charm`) also makes unbreakable charms natively. The Regeneration and defensive finite components decline it for their effects; other effects are out of scope here. Pylons caps still apply separately. Forbidden Arcanus items other than Potion Charms, and an Eternal Stella already applied to a saved charm, are unchanged.

## Verification

    py -3.13 -B development/experiments/claude-lead216-magic/verify.py

Static only. Pins the four Integrated.215 receipts, client and server ZIPs and locks by SHA-256; reads the Forbidden Arcanus 2.6.2 and Apotheosis 8.9.0 JARs (native tag is only Elytra, modifier reads the tag, charm item exists); confirms no overlay or kubejs file in any variant touches `forbidden_arcanus:eternal` or the tag path; composes the plan in memory and checks identical overlay bytes on both sides. Output: `testing/claude-lead216-magic/verification.json`.

Unverified (no Minecraft launch): that the smithing table refuses a Potion Charm plus Stella in game and how the tooltip reads; that OpenLoader merges the tag with the jar's tag (standard tag merge, `replace: false`); whether the Stella item also appears in any Field Manual page (no guide entry was added; a guide page needs a category and sortnum from the Field Manual owner).

Selection: component `claude-lead216-magic` in `proposed-plan.json`, `requires` openloader only, both sides. Rollback: drop the component; nothing is saved to the world.
