# Wither Ward (wither damage family)

Requirements: GEAR-03 ("further provider and effect coverage"), ENCH-04 (specialized protection) and COMBAT-03 (positive residual). Related tests: T-ENCH-01, T-ENCH-02, T-ENCH-04, T-SAVE-01. Status: built and statically verified against Integrated.214. Unselected and not run.

Component key: **`claude-lead216-gear03-wither-ward`**.

Wither Ward I is a paid, data-only enchantment for native Netherite Chestplates. It is the seventh specialized ward and follows the same design as Shock Ward and Corrosion Ward: one OpenLoader pack, no code, no Mixin and no new saved-data schema.

## Candidate review: why Wither

| Candidate | Native damage tags (vanilla data JAR `24a5d2d1…30fd`) | Existing coverage | Verdict |
| --- | --- | --- | --- |
| `minecraft:wither` (Wither effect ticks from wither skeletons, Wither Roses, the Wither boss and modded Wither appliers) and `minecraft:wither_skull` (the Wither boss's attributed skull hit) | `wither`: `bypasses_armor` only. `wither_skull`: `is_projectile`. Neither bypasses enchantments. | No enchantment ward. Reliquified Withered Bracelet (relic family, attributed floor). The Selective Effect Neutralizer may stop the effect being applied when Wither is selected (not rechecked here), but not the skull hit. | **Implemented.** The enchantment stage applies natively. This is the most common uncovered hostile damage (every Nether fortress, plus a boss). |
| `minecraft:sonic_boom` (Warden) | `bypasses_armor` **and `bypasses_enchantments`** | The existing powered Sonic Dampener (`sonic-dampener-clone-cooldown`) | **Infeasible as a ward.** `LivingEntity.getDamageAfterMagicAbsorb` returns before `EnchantmentHelper.getDamageProtection` for this tag, so a data ward never applies. A reducer would need Java before the native mitigation, and a powered reducer already exists. |
| `minecraft:dragon_breath` (Ender Dragon) | `bypasses_armor` | None | Feasible, but it comes from one end-game boss only. Left for a later ward. The fixture proves this ward does not cover it. |
| `rootsclassic:wither` | Roots Classic spell damage | None | Excluded. It is player spell damage, the same policy Shock Ward applies to Iron's Spellbooks lightning. |
| `minecraft:magic` / `indirect_magic` | `bypasses_armor` | Arcane Ward | Already covered. The fixture proves the two chestplate wards are disjoint. |

## Acquire and apply

1. Craft one Wither Ward I book. Shape: Bone Block above and below the Book, a Wither Skeleton Skull on the left, Netherite Scrap on the right.
   - All five items are consumed.
   - Wither Skeleton Skulls drop from Nether fortress wither skeletons (vanilla loot table, checked). The Wither boss is not required, so there is no circular dependency.
   - The build proves no other selected recipe uses both a Wither Skeleton Skull and a Bone Block.
   - Picking up a Wither Skeleton Skull unlocks the recipe.
   - The skull is also a Wither-summon input, so this is a real opportunity cost.
2. Apply the book to a Netherite Chestplate in an Iron Anvil or any higher tier, and pay the native XP quote. Rank I is the original maximum, and rank II is refused.
3. The ward has no exclusive set. Protection, Blast Protection, Projectile Protection, Thorns, Mending and Unbreaking stay compatible, and so does Arcane Ward on the same chestplate. Progressive Anvils needs no exceptional pair, and no Transcendent allowlist entry is used.

The enchantment is in no table, treasure, trade, loot, mob-equipment or Blaze Enchanter tag on any 214 variant. The CEI rank-I print costs 37 XP.

## What it protects

From the equipped chest slot, the ward adds 6 EPF when the damage type is in `atmxwitherward:warded_wither`. That tag resolves to exactly `minecraft:wither` and `minecraft:wither_skull` on all four Integrated.214 variants, with no bypass overlap.

Under the selected Apothic Attributes default (`1 - min(0.025 * protPoints, 0.85)`), the ward is worth up to 15 percentage points within the shared 85% cap:
- An 8 HP skull drops to 6.8 HP.
- A 1 HP Wither tick drops to 0.85 HP.
- A saturated loadout stays at the cap and still takes positive damage.

Arcane Ward (magic, 4 EPF) and Wither Ward protect disjoint damage types, so no single hit receives both. Elytra wearers cannot use either, because both are chestplate wards.

## Build and verify

    py -3.13 -B development/experiments/claude-lead216-gear03/build.py
    py -3.13 -B development/experiments/claude-lead216-gear03/compose_check.py

The build takes about 55 seconds and the compose check about 65 seconds.

`build.py` is the Corrosion Ward builder repointed to Integrated.214. It reuses the same pinned helpers: the original 8.6 archives, vanilla data, the seven native providers and the detached classpath. It checks:
- The four 214 lock and ZIP triples:
  - base: lock `10d7b315…6d37`, server `a6d52cff…fcfd`, client `e40f594b…469b`
  - mobility: `4a1dd099…5dfb` / `6a0e7fa3…8d29` / `cb815c7b…ad17`
  - skyfall: `5bd2f5b3…5002` / `6838960e…1963` / `8a6e569e…04ee`
  - stellar: `635a767f…337a` / `2c41b294…dbdc` / `df4bd8de…ba41`
- The packaged Arcane Ward enchantment `942bb017…a893` and its tag `0c7b9313…84ad`.
- That the namespace and pack folder are unused everywhere, including jar-in-jar.
- That no server script touches the ward and no enchantment tag reaches it.
- That no CEI or Apothic config override applies.
- The resolved warded set, its registered types and the bypass overlap.
- With `javap`: `WitherMobEffect.applyEffectTick` uses `DamageSources.wither`, `WitherSkull.onHitEntity` uses `DamageSources.witherSkull`, the enchantment-stage order is unchanged, and the Apothic formula, anvil authority and data loader are present.
- From the vanilla data: the bone-block recipe, the wither-skeleton skull loot entry, the two damage-type JSONs and the Netherite Scrap recipe.

`NativeWitherReadback.java` makes 35 assertions with the real 1.21.1 codecs:
- The item and slot scope, one rank and a cost of 15.
- Both wither types admitted. Dragon breath and both magic types refused. Unrelated, bypass and widened-tag cases refused.
- The Arcane and Wither predicates are disjoint.
- The 6 EPF value and the Apothic arithmetic.
- The CEI quote of 37 XP.
- Compatibility with six vanilla enchantments and with Arcane Ward, and the Iron-tier admission.
- The exact recipe, including refusal of a plain Skeleton Skull, Bone Meal or a missing ingredient, and full consumption.
- The recipe-only advancement.

`compose_check.py` composes each 214 plan in memory with this component. Every packaged overlay stays byte-identical, the only additions are the five pack files on both sides, and no JAR changes. The armor-ward Field Manual entry (`240fb816…f31f3`) is not in 214 yet. The script pins it if present, and this component adds no guide file, so there is no collision with that entry.

Outputs (`freeze` refuses to overwrite different bytes; two runs gave identical bytes):
- `testing/claude-lead216-gear03/wither-ward-build/atmx-wither-ward-0.1.0.zip`: `03587c7c163a7b5952ec141bfc8664922e197882c0608c9a2be6d96ac74b1d79`
- `testing/claude-lead216-gear03/wither-ward-build/verification.json`: `338b91986e44aee9ba532230bf1a90c3b8f61038c101051c7fb64c53e0a85b71`
- `testing/claude-lead216-gear03/compose-check.json`: `4ca66502b33ee5eb3b2e4665579ab15f39f7d078be8843cd37b2c4f91f699936`

## Select

Use `proposed-plan.json` (parent Preview.20). It depends on `enchantment-source-progression` and `arcane-ward-commission`, and requires `openloader` 21.1.5 and `apothic_enchanting` 1.6.4. It copies `pack/` to `config/openloader/packs/atmx_wither_ward/` on both sides.

## Unverified

- No Minecraft launch. OpenLoader load order and client registry sync are untested.
- In-game anvil UX, XP payment and the recipe-book unlock.
- No real Wither tick or skull hit has been applied to a player.
- Stacking with the Withered Bracelet relic, MekaSuit or Draconic shields, and the Selective Effect Neutralizer. This ward only adds enchantment points, within the existing 85% cap.
- Wither boss balance (COMBAT-04): with full Protection the cap is reached anyway, so the gain is mainly for players without full Protection.
- The armor-ward Field Manual entry lists six wards. Adding a Wither Ward line to it, or a separate entry, is left to the lead.

## Rollback

Stop the server and remove `config/openloader/packs/atmx_wither_ward/` on both sides. The pack adds the saved enchantment ID `atmxwitherward:wither_ward` to books and chestplates. Keep a stopped pre-install world and profile snapshot, and restore it for a clean removal after use.
