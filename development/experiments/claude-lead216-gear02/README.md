# Shock Pendant attributed residual 0.1.0

Requirements: GEAR-02 and COMBAT-03. Acceptance test: T-GEAR-02 stays open. Status: built and verified offline only, with no Minecraft launch.

This server-only companion (`atmxshockresidual`) extends the relic attributed-hit boundary, which previously covered four relics, to a fifth relic. The four existing relics are the Flame Pendant, Withered Bracelet and Strider Shoes (`reliquified-attributed-residual` 0.1.1) and the Charm of Sinking (`charm-of-sinking-residual` 0.1.1).

## Gap

Reliquified Artifacts 1.0.9 has a Shock Pendant `shock` / `resistance` rank. It sets every `minecraft:lightning_bolt` hit to 0 and cancels it in `ShockPendantItem$CommonEvents.onLivingIncomingDamage`, with no chance, cost or cooldown. The rank is permanent once earned.

Vanilla weather and Channeling bolts use the cached, unattributed `DamageSources.lightningBolt()` source through `Entity.thunderHit`, so they are natural hazards. Integrated.216 also ships player weapons that deal `minecraft:lightning_bolt` damage with the attacker attached: Oritech 1.2.13 `ElectricMaceItem` and `PortableLaserItem` use `new DamageSource(Holder<lightning_bolt>, attacker)`. A Shock Pendant wearer is therefore fully immune to those real attacks, which is the same class of gap the four other relics had.

A scan of every packaged upstream JAR for vanilla `DamageTypes.LIGHTNING_BOLT` finds these other users of the damage type:
- Ars Nouveau `EventHandler`
- Ice and Fire `ServerEvents`
- Mahou Tsukai `StaffEmrys`
- Oritech `LaserArmEntityBehavior`
- Twilight Forest `UrGhast`

Modded lightning damage types such as `cataclysm:lightning`, `irons_spellbooks:lightning_magic` and `iceandfire:dragon_lightning` are different keys. The pendant never blocks them.

## Change

One Mixin wraps the single `setAmount` and the single `setCanceled` call in the pinned Shock Pendant handler. It uses the same pattern and the same shared floor as `atmxrelicresidual`.

- **Attributed hit.** The source names a causing entity other than the wearer, or it has no cause but its direct entity is a `Projectile` and its type is in `#minecraft:is_projectile`. The relic now leaves `SinkingResistance.representable(0, amount, original)` instead of zero. That is at most the current amount and at least one tenth of the original hit, rounded up to a representable float. The event is not cancelled.
- **Unattributed lightning** keeps the native full immunity. This covers weather, Channeling and `thunderHit`.
- Unchanged:
  - the spark attack, statistics, leveling, rank data and saved fields;
  - the other relics;
  - client behavior.

## Pins

| Input | SHA-256 |
| --- | --- |
| Integrated.216 server ZIP | `95918769aba3dea84458a404c3c7cd24fbebafbbcd949f1732e9a3a83029b31a` |
| reliquified_artifacts-1.21.1-1.0.9 | `b074e7bbb010b1030f4def909548ccca1b43bec82584e2cc03e29e6baa6040d6` |
| relics-1.21.1-0.12.11 | `74cd000a5f3c9a97ad3a1a02820ec1813fed0b2b75aedf770e1b11dd909f5c0a` |
| artifacts-neoforge-13.2.5 (classpath) | `e36a929420a0a616abdb28f5bbbdb866a426aa3bb78d1b39bc1183927c101ce6` |
| oritech-neoforge-1.21.1-1.2.13 (gap evidence) | `32600bf5b08fcf6d4a49e557f90ee45b238098170777872c8919d9fdb0a1b828` |
| atmx-charm-of-sinking-residual-0.1.1 (shared floor) | `834337ed02efa87e89fc1fafa795bf4e0392ace987aee815526a8059a2cb1f5a` |
| atmx-reliquified-attributed-residual-0.1.1 (scope check) | `b278da33d8ea22f97ea7a515a178a6a1863668697f6110717ee050351af4f609` |

NeoForge 21.1.266, Minecraft 1.21.1, sponge-mixin 0.16.4 and the embedded MixinExtras 0.5.5 are pinned in `build.py`.

**Output:** `testing/claude-lead216-gear02/atmx-shock-pendant-attributed-residual-0.1.0.jar`, SHA-256 `6d88caf71173ed47e0a3f544b224cfead4bb805ac5c8acdc981dcd629c7a450e`. The receipt is `shock-pendant-attributed-residual-0.1.0.json`.

```powershell
py -3.13 -B development/experiments/claude-lead216-gear02/build.py
```

## Verified (static)

- **Pins.** Every pin in the table, against the Integrated.216 lock and overlay.
- **No other target.** No other upstream or overlay JAR names the Shock Pendant handler. The check covered 467 upstream and 303 overlay JARs, including nested JARs.
- **Native handler.** The handler has exactly one `setAmount` and one `setCanceled`. Both sit in the `lightning_bolt` plus `resistance` branch as `setAmount(0.0f)` followed by `setCanceled(true)`.
- **Vanilla lightning.** The vanilla lightning source is the cached single-argument `source(LIGHTNING_BOLT)`, and `thunderHit` uses it.
- **Gap evidence.** The Oritech Electric Mace and Portable Laser build attributed `lightning_bolt` sources.
- **Shared floor.** The shared floor API is present, and the existing relic residual still covers exactly its three relics.
- **Compiled mixin.** The class target, both `WrapOperation` injections (`require=1`, `allow=1`), `remap=false` and server-only config all check out, with no other world effects.
- **Fixture.** It passes 11 `ShockAttribution` cases.
- **Reproducibility.** Two clean builds are byte-identical.

## Unverified (runtime)

- Mixin application at load.
- Damage in game against the Oritech mace, laser and laser arm.
- Health actually lost after armor and enchantments.
- Weather and Channeling immunity in a live game.
- PvP builds that combine this with other relics.
- **Open: tooltip text.** The tooltip still says full immunity. The lang file `assets/reliquified_artifacts/lang/en_us.json` belongs to `charm-of-sinking-residual` 0.1.1, so the change has to go through the lead or Astra. This proposal is recorded in `reference/handoffs/ASTRA-HANDOFF.md`. Proposed text for the Shock Pendant `shock` / `resistance` rank: "Immune to natural lightning; attacks from players or mobs still deal at least one tenth."

## Rollback

Remove the component from the plan, or remove the JAR from a stopped server. The native full immunity returns. Nothing is saved.
