# Roller Skate residual

Requirements: COMBAT-03, GEAR-02 and PHIL-03. Lane `lead216-combat03`. Status: built and verified offline. Minecraft was not launched.

## Gap

The Relics 0.12.11 Roller Skate (`relics:roller_skate`, Curios feet slot) has a `skating` ability whose rank-3 `resistance` modifier acts on every hit. `RollerSkateItem$Events.onLivingDamage(LivingDamageEvent.Pre)` writes

    setNewDamage(max(0, original - original × resistance × duration / 100))

The term is summed over every equipped skate. `resistance` is rolled between 0.10 and 0.25 and rises to **0.99988** at the maximum level. `duration` rises by one tick for each tick the wearer sprints on the ground, outside liquid and not gliding, up to 100 ticks. A fully trained skate on a player who has sprinted for five seconds therefore leaves about 0.012% of any hit. This applies to every source, including mob and player attacks and projectiles, and has no chance, cost or cooldown. A wearer who keeps sprinting has permanent passive near-invulnerability. Two skates in two feet slots can reach exactly zero.

Roller Skates are a low-tier item: they are craftable in ATM10, appear in the Relics quest chapter, are in the Reliquified Mimic pool and are already handled by `accessory-progression` recycling. No project component bounded them before this one. The Wave 205 defense scan (`reference/coordination/claude-wave-205/defense.md`) covered only `setCanceled` immunity paths, so it missed this `setNewDamage` reduction.

Native quirk, left unchanged: the skate computes its write from the **original** hit. When `resistance × duration` is low, the write can be above the amount armor and earlier handlers had already produced, which raises the damage. This companion does not alter that case.

## Change

One Mixin `@WrapOperation` covers the single `setNewDamage(F)V` call in the pinned handler (`require=1, allow=1`). On an attributed hit, the value written becomes

    max(native proposal, min(amount reaching the handler, ceil_float(0.10 × original hit)))

- This is the floor used by the shared Reliquified defense family (D-276): one tenth of the original positive hit, rounded up to the next representable float. An earlier defense that already left a lower amount stays in force. A native proposal at or above the bound is written unchanged.
- An attributed hit uses the `RelicResidualHook` rule: the causing entity is not the wearer, or, when there is no causing entity, the direct entity is a projectile and the damage type is in `#minecraft:is_projectile`. Falling, Wither ticks, fire, lava, hot floor and campfire keep the native reduction, as in the Reliquified family.
- Speed, step height, sparks, duration charge, relic experience, statistics, ranks and saved item data are unchanged. Nothing new is saved. No configuration is added.
- The English rank text for `relics.description.roller_skate.ability.skating.rank_modifier.resistance` adds: "Attacks from another creature still deal at least one tenth of their damage." The `%3$s%%` value placeholder stays.

This is a residual on the skate's own write, not a guarantee of overall health loss. Handlers that run later (absorption hearts, other `LivingDamageEvent.Pre` listeners) still apply.

## Inputs and pins

- Provider: `relics-1.21.1-0.12.11.jar` `74cd000a5f3c9a97ad3a1a02820ec1813fed0b2b75aedf770e1b11dd909f5c0a`. All four Integrated.215 server locks pin it.
- Profiles: Integrated.215 server ZIPs (receipt `archive_sha256`): base `0b5a7dc9…`, mobility.1 `3ffbb314…`, skyfall.1 `02524ef6…`, stellar.1 `28422626…`.
- Platform: NeoForge 21.1.266 universal and server, Minecraft 1.21.1 srg and extra, bus 8.0.5, sponge-mixin 0.16.4, MixinExtras 0.5.5 (jar-in-jar of NeoForge). All are pinned in `build.py`.
- Build: `py -3.13 -B development/experiments/claude-lead216-combat03/build.py`
- Output: `testing/claude-lead216-combat03/atmx-roller-skate-residual-0.1.0.jar`, sha256 `94e98333eb2f83a283b9a1713c370f62ee80948d87b0b7c4638143199a9b07e9`. Receipt: `roller-skate-residual-0.1.0.json`. A rebuild produced identical bytes.
- Plan: `proposed-plan.json`, component `roller-skate-residual`, side `both`, requires `relics 0.12.11`. It has no `depends_on`. A static `load_plans` merge with each of the four Integrated.215 plans gives no duplicate mod IDs.

## Verified (implementation evidence, static)

- The four 215 server ZIPs match their receipts and lock the pinned Relics JAR. `atmxskateresidual` is not yet packaged.
- None of the 468 upstream JARs or 1,225 packaged JARs (including jar-in-jar) outside Relics names `RollerSkateItem$Events`.
- Native seam: one `setNewDamage` in the class and in `onLivingDamage`. The value is derived from `getOriginalDamage`, then `getValue`, then `Math.max`, then the write. The handler has no source filter and does not read `getNewDamage`. The resistance template is (0.1, 0.25) → 0.99988, with rank unlock 3 and a 100-tick charge while sprinting on the ground.
- Compiled scope: the Mixin targets only that class with `remap=false` and one wrapped call. No world, entity, item-data or experience writes.
- Plain-JVM fixture: `PASS 20015 Roller Skate floor cases`. It covers the near-zero and zero native writes (both become 10%), partial resistance unchanged, the native raise above the incoming amount kept, earlier lower amounts kept, upward rounding, invalid inputs, and 20,000 random monotonicity cases.

## Unverified (runtime, needs the live-game hold lifted)

- Mixin application at load on a dedicated server and in single player, and its order beside other `LivingDamageEvent.Pre` listeners.
- Real health deltas while skating at full charge against mob melee, arrows, player melee and attributed fireballs, with one and with two equipped skates.
- Environmental hits (fall, lava, fire) keep the native reduction.
- Stacking with MekaSuit, Draconic shield, Kinetic Dampener and the Reliquified floors in the same hit.
- That the tooltip override wins over the native `relics` language entry in resource-pack order.
- Relic experience (`resisting_damage`) and the `damage_resisted` statistic are recorded before the write, using the native computed term. Expected: they still count that term and can overstate the real reduction after the floor. This is cosmetic and leveling-only, and has not been observed in game.

## Rollback

Stop the instance and remove `atmx-roller-skate-residual-0.1.0.jar` from both sides. Nothing is saved, so skates, levels and worlds load unchanged.
