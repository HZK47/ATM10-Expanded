# Rare Wandering Trader ranks at the configured loot ceiling

ENCH-01. This OpenLoader data pack overrides ten Apotheosis 8.9.0 tiered rare-gear Wandering Trader offers. Each enchantment rank on them is held to that enchantment's configured Apothic `Max Loot Level`.

## Gap

Apothic Enchanting 1.6.4's `ench_info_loot_redirector` coremod points `Enchantment#getMaxLevel()` at the configured loot maximum in `EnchantRandomlyFunction`, `VillagerTrades$EnchantBookForEmeralds`, `EnchantmentHelper` and `SingleEnchantment`. In the pinned ATM10 `config/apotheosis/enchantments.cfg`, every enchantment's loot maximum equals its original maximum. So villager book trades and random loot stay at the original ranks.

Apotheosis's `data/apotheosis/wanderer_trades/rare_gear/*.json` offers are `apotheosis:tiered_trade` entries with fixed `minecraft:enchantments` components, and the coremod never sees them. They unlock at the Summit world tier, which needs a Wither kill and Rare chest gear, and again at Pinnacle. Each sells a named item for 64 emeralds plus the matching plain gear piece. The fixed ranks include Sharpness X and Efficiency X (expanded maximum IX), Rebounding X (V), Life Mending V and Scavenger V (III), Bane of Arthropods X and Fire Aspect V (exactly at their expanded maximum), and Protection, Unbreaking, Looting, Fortune and other ranks above the original. A repeatable purchase therefore outranked what the Stellar Anvil may apply. ENCH-01 reserves the highest ranks for advanced bosses and meaningful exploration, and keeps ordinary trades on ordinary ranks.

## Change

`generate.py` reads the pinned Apotheosis JAR (`23a8b4a2…72872e`) and the pinned Apothic configuration. In each trade file that has an affected rank, it lowers only the ranks above the configured loot ceiling down to that ceiling. It changes 60 rank entries across 10 files, in both the Summit and Pinnacle variants. Item, custom name, price, tier, rarity, trade XP, `neoforge:conditions` and every rank already at or below the ceiling are unchanged. The trades remain valuable named gear that carries several maximum original-rank enchantments plus Mending.

- Regenerate: `py -3.13 -B development/experiments/claude-wave-enchanting/wanderer-trade-loot-ceiling/generate.py`
- Verify the committed pack: append `--check`. It passed. Per-file SHA-256 values and the full change list are in `../evidence/wanderer-trade-loot-ceiling-generate.json`.
- Package overlay: source `development/experiments/claude-wave-enchanting/wanderer-trade-loot-ceiling/config`, destination `config`. Requires Apotheosis 8.9.0, Apothic Enchanting 1.6.4 and OpenLoader 21.1.5.

## Scope

The Apotheosis invader gear sets (`data/apotheosis/gear_sets/**`) also carry fixed ranks of up to XV. An invader drops one affixed gear piece as a miniboss reward. That is an earned exploration and boss source, so this lane keeps those items as they are. The Dis-Enchanting rank guard and the existing IF Extractor guard keep those ranks from being copied into books. The lead or owner can still decide whether the above-expanded invader ranks should be capped (see the lane notebook).

## Save data and rollback

The pack only affects offers generated after it loads. Offers that a trader already holds, and items already bought, are unchanged. To roll back, remove the `atmx_wanderer_trade_loot_ceiling` folder from a stopped profile.

## Unverified

Not verified: OpenLoader precedence over the Apotheosis JAR data for the Placebo-backed `wanderer_trades` registry at runtime, actual offer generation, and gameplay.
