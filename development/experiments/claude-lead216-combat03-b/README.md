# Antidote Vessel and Steadfast Spikes residual

Requirements: COMBAT-03, GEAR-02 and PHIL-03. Lane `lead216-combat03-b`. Status: built and verified offline. Minecraft was not launched.

## Gap

Reliquified Artifacts 1.0.9 has two passive reductions. Each can reduce a whole hit from any source to zero, and neither was floored by an earlier component.

| Relic and rank | Native write in `onLivingIncomingDamage` | Max-level result |
| --- | --- | --- |
| Antidote Vessel `antidote/resilience` (`AntidoteVesselItem$CommonEvents`) | `amount × (1 − clamp(resistance_per_effect × harmful effects, 0, 1))`, with no source filter | `resistance_per_effect` rises from 0.025–0.05 to **0.10005**. With 10 harmful effects active, every hit becomes 0. |
| Steadfast Spikes `wall_slide/damage_resistance` (`SteadfastSpikesItem$SteadfastSpikesEvent`) | While wall-sliding, with the mode `enabled`: `amount × (1 − clamp(damage_resistance, 0, 1))`, with no source filter | `damage_resistance` rises from 0.15–0.35 to **1.00048**, so every hit becomes 0 while wall-sliding. |

## Change

One Mixin `@WrapOperation` covers the single `LivingIncomingDamageEvent.setAmount(F)V` call in each pinned handler (`require=1, allow=1`). This is the same hook shape as `reliquified-attributed-residual`. On an attributed hit, the value written becomes

    max(native proposal, min(amount exposed to the handler, ceil_float(0.10 × original hit)))

- This is the D-276 floor. It keeps one tenth of the original positive hit, rounded up to a representable float, which is the same rule as Charm of Sinking 0.1.1 and `roller-skate-residual`. An earlier lower amount stays in force. Native proposals at or above the bound are written unchanged. In practice, Antidote Vessel changes only at 9 or more harmful effects, and Steadfast Spikes only at resistance of 0.9 or more.
- An attributed hit uses the `RelicResidualHook` rule: the causing entity is not the wearer, or, when there is no causing entity, the direct entity is a projectile and the damage type is in `#minecraft:is_projectile`. Falling, Wither ticks, fire, lava, hot floor and campfire keep the native reduction.
- Server safety: the hook returns the native value for client-side levels and for already cancelled events. The native handlers already return early on the client.
- Effect-duration reduction, immunity windows, knockback anchoring, experience, statistics, ranks and saved item data are unchanged. Nothing new is saved and no configuration is added.
- Tooltips are unchanged. The English text for both rank modifiers lives in `assets/reliquified_artifacts/lang/en_us.json`. The Charm of Sinking successor already ships an override at that path, and its build audits other JARs for it, so this component ships no language file. For the lead: add "Attacks from another creature still deal at least one tenth of their damage." to `relics.description.antidote_vessel.ability.antidote.rank_modifier.resilience` and `relics.description.steadfast_spikes.ability.wall_slide.rank_modifier.damage_resistance` in that component's language file.

## Inputs and pins

- Providers: `relics-1.21.1-0.12.11.jar` `74cd000a5f3c9a97ad3a1a02820ec1813fed0b2b75aedf770e1b11dd909f5c0a` and `reliquified_artifacts-1.21.1-1.0.9.jar` `b074e7bbb010b1030f4def909548ccca1b43bec82584e2cc03e29e6baa6040d6`.
- Profiles: Integrated.216 server ZIPs (receipt `archive_sha256`): base `95918769…`, mobility.1 `e90a02f9…`, skyfall.1 `be0add2a…`, stellar.1 `ba621914…`.
- Platform: NeoForge 21.1.266 universal and server, Minecraft 1.21.1 srg and extra, bus 8.0.5, sponge-mixin 0.16.4 and MixinExtras 0.5.5. All are pinned in `build.py`.
- Build: `py -3.13 -B development/experiments/claude-lead216-combat03-b/build.py`
- Output: `testing/claude-lead216-combat03/antidote-spikes/atmx-antidote-spikes-residual-0.1.0.jar`, sha256 `a726944206f2039ab099ac86152655965cd31bf2702eb86c4919e2eb09998ef0`, with receipt `antidote-spikes-residual-0.1.0.json`. A second build produced identical bytes.
- Plan: `proposed-plan.json`, component `antidote-spikes-residual`, side `both`, requires `relics 0.12.11` and `reliquified_artifacts 1.0.9`. It has no `depends_on`. A static `load_plans` merge with every Integrated.216 and .217 plan gives no duplicate mod IDs.

## Verified (implementation evidence, static)

- The four 216 server ZIPs match their receipts and lock both providers. `atmxrelicfloorb` is not yet packaged.
- No other JAR among 468 upstream and 1,229 packaged JARs, including jar-in-jar, names either handler class. The existing Reliquified residual targets other classes.
- Native seams:
  - Each handler class has exactly one `setAmount`, and no `setCanceled` in the handler.
  - Neither handler reads the source or the original amount.
  - `getAmount` comes before the write.
  - Antidote Vessel uses `countNegativeEffects` and `resistance_per_effect`, clamped. Steadfast Spikes uses `isWallSliding` and `damage_resistance`, clamped.
  - The stat templates are 0.025–0.05 → 0.10005 and 0.15–0.35 → 1.00048.
- Compiled scope: the Mixin has exactly these two targets, `remap=false`, and one wrapped call. There are no world, entity, effect, item-data or experience writes.
- Plain-JVM fixture: `PASS 20018 relic floor cases`. It covers the Antidote Vessel at 10, 9 and 3 effects, the Steadfast Spikes at full and half resistance, an earlier reduction, rounding, invalid inputs, and 20,000 random monotonicity cases.

## Unverified (runtime, needs the live-game hold lifted)

- Mixin application on a dedicated server and in single player.
- Real health deltas with 10 or more harmful effects, and while wall-sliding, against mob melee, arrows and player melee.
- That environmental hits keep the native reduction.
- Stacking with other Reliquified floors, MekaSuit, Draconic shield and Kinetic Dampener in the same hit.
- That `damage_reduced` statistics now use the smaller real reduction. Antidote Vessel computes its statistic after the write from its local values, so it may still report the native term. This only affects display.

## Open decision for Astra: Roller Skate low-charge armor undo (native bug)

Relics 0.12.11 `RollerSkateItem$Events.onLivingDamage` writes `setNewDamage(max(0, original − original × resistance × charge))`. Its base is `getOriginalDamage()`, not the current `getNewDamage()`. Every reduction already applied at `LivingDamageEvent.Pre` is discarded, including armor, Protection, absorption-stage handlers and earlier residual floors. At low charge or low resistance, a skate wearer can therefore take **more** damage than without skates. For example, armor reduces a 20-damage hit to 8, and a skate at resistance × charge 0.3 rewrites it to 14. `roller-skate-residual` (Integrated.217) deliberately leaves this unchanged and only enforces the 10% floor.

Options:
1. Keep it native, as it is today.
2. Base the skate on the exposed amount, using `min(native, current × (1 − resistance × charge))`. This is one more wrap in the same Mixin, but it changes the native balance.
3. Take the lesser of native and current, which makes the skate never raise damage. This is the smallest fix.

Needs an owner choice. No change has been made.

## Rollback

Stop the instance and remove `atmx-antidote-spikes-residual-0.1.0.jar` from both sides. Nothing is saved.
