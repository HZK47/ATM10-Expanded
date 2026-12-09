# Dis-Enchanting rank guard

ENCH-01, ENCH-02 and ENCH-04. This companion applies the extraction rule from the packaged Industrial Foregoing Extractor guard (ENCH-304, `atmxexceptional` 0.2.1) to the Dis-Enchanting Table. Under that rule, an item keeps any enchantment above its original maximum and any allowlisted Transcendent pair, such as multiple Protections or Density with Breach.

## Gap

Dis-Enchanting Table 5.0.2 (`disenchanting_table-merged-1.21.1-5.0.2.jar`, SHA-256 `bdb4f294…77dc9c`) ships in the ATM10 8.6 base and is in every Integrated profile. ATM10 Expanded had no record of it before this lane. Its manual menu takes one plain book and 25 XP points from the pinned default config, then moves every enchantment on the item, at its existing rank, onto one enchanted book. For a book with two or more enchantments, it splits the first one off instead. It never raises a rank, but it bypassed the rule that the project already enforces at the Industrial Foregoing Extractor:

- A Transcendent God Piece could be stripped into one book that carries the normally incompatible combination.
- Ranks with no book source could become books. Examples are the above-original ranks on Apotheosis invader gear, which go up to Sharpness XV and Thorns XV, and those on rare Wandering Trader gear. A book can then teach a native Library of Alexandria. Apothic's library tile caps learning at 16 or 31, not at the expanded maximum, and reproduces the rank indefinitely.

## Change

The table and both of its menus check one static method, `DisenchantmentHelper.canDisenchant(ItemStack)`, before producing anything. The calls come from manual `DisenchantingMenu.createResult` (which resets the result slot when it gets false), both input-slot `mayPlace` checks, `DisenchantingTableMenu.canMoveIntoInputSlots` and the hopper-only `DisenchantingTableBlockEntity.tickServer`. A single HEAD injection returns false when `ExceptionalEnchantments.restrictsExtraction(donor)` holds. The refused item stays in place or cannot be inserted. No book, XP or repair-cost change happens. Items whose enchantments are all at or below their original maximum keep the table's native behavior.

The JAR is a Forgix merged artifact. At runtime its NeoForge classes live under the relocated `neoforge.com.cursee.disenchanting_table` package. The Mixin names its target as a string, so the companion does not compile against the table.

Effect on legitimate play: an above-original enchantment that is already on an item stays on that item. To move such a rank, use the routes the project already supports: the Apothic table for books, the library for already learned ranks, and the progressive anvil tiers for application. The extraction rule is identical to the IF Extractor's, so any later allowlist change applies to both.

## Dependencies and build

- Minecraft 1.21.1, NeoForge 21.1.266, `disenchanting_table` 5.0.2, `atmxexceptional` 0.2.1 and `atm10anvils` 0.1.0. Install on both sides; both 205 packages already carry the two project providers.
- Build: `py -3.13 -B development/experiments/claude-wave-enchanting/disenchanting-rank-guard/build.py`. The build extracts the two project providers from the Integrated.205 server archive (SHA-256 `ba953289…dd4f4`) and checks their hashes: exceptional 0.2.1 `a5b37880…a63f3` and anvils 0.1.0 `bad4dd87…018a1`. Minecraft and NeoForge come from `testing/release-server-0.1.0-dev.integrated.21`.
- Output: `testing/claude-wave-enchanting/disenchanting-rank-guard-build/atmx-disenchanting-rank-guard-0.1.0.jar`, SHA-256 `46f4224e3c7a0a0a384dea4306dbb8b25201624210bd348abb57cc8ea0e5ed0b`. Two consecutive builds produced identical bytes.
- Detached check: `py -3.13 -B development/experiments/claude-wave-enchanting/disenchanting-rank-guard/verify_static.py`. It passed all 11 checks (evidence in `../evidence/disenchanting-rank-guard-static.json`). It confirms the static target and descriptor at the relocated name, that the check precedes both book writers and the private `disenchant`, that these are the only enchanted-book writers in the JAR, and the companion's exact target string and version pin.

## Save data and rollback

The companion adds no saved state, items or blocks. To roll back, remove the JAR from a stopped profile. Items and books that already exist are unchanged either way.

## Unverified

Not verified: live Mixin application to the relocated Forgix class, client slot prediction with the guard installed on both sides, and gameplay. Launches remain paused.
