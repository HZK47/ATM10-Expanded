# Advanced Ignis Crucible 0.1.0.1 (paid advanced rematch)

BOSS-01, BOSS-02 and PHIL-04. Acceptance test T-BOSS-01 stays open. This optional server-only companion (`atmxignisadvanced`) adds one advanced variant to the existing paid Ignis rematch (`paid-ignis-rematch`, `atmxignisrematch` 0.1.3.2, the Integrated.217 Spider chain metadata successor of 0.1.3.1). An armed rematch keeps Cataclysm's own Ignis. The native enhanced third phase (`Ignis_Entity.PHASE_3`, which ends in boss phase 2) starts at **one half** of maximum health instead of the native **one third**, so the enhanced phase covers 50% of the boss's health instead of 33% (1.5 times as long). Health, damage, attacks, attributes, shield, loot, the paid summon and its journal are unchanged. Ordinary Ignis encounters, the first paid victory and the standard paid rematch are untouched.

## Playing

1. Earn your own **Burning Arena Mastery**: the first paid Ignis victory recorded by `creature-mastery-records` (`atmxmastery:ignis`, `PERSONAL_VICTORY`).
2. The world must have fabricated its **first paid ATM Star** (`star-fabrication`, `FirstStarFabrication.hasFabricated`).
3. Pay for a normal Ignis rematch the usual way (`/atmxignisrematch enroll`, then Burning Ashes at your enrolled Altar of Fire). That payment is the price of the Crucible, and there is no second charge.
4. Before the new Ignis takes any damage (full health, boss phase 0), stand within 32 blocks of it as a Survival player and run `/atmxignisadvanced arm`. Only the payer recorded on that boss can arm it.
5. Fight as normal. When the armed Ignis is in its second phase, is idle (no running animation), has no pending native shield break and is at or below half health, it plays its own native `PHASE_3` transition. Cataclysm then commits boss phase 2 at animation tick 58, as it does in an ordinary fight.

`/atmxignisadvanced status` reports your mastery, the world Star gate, and whether your nearest paid rematch Ignis is standard or armed.

## How it works (exact inputs)

- **Paid boss identity.** `atmxignisrematch` 0.1.3.2 (class files identical to 0.1.3.1) calls `setUUID(attempt)` on the published Ignis and writes `atmx_paid_ignis_rematch_origin_v1` (version 1, owner, team, position, arena, `minecraft:the_nether`, attempt) to its persistent data. This component only reads that tag. It accepts it only when `attempt` equals the boss UUID and the boss is in the Nether. It never changes the tag and never touches spawn authority (`atmxspawnadmission`).
- **Arming.** This writes our own key, `atmx_ignis_advanced_rematch_v1` (version, attempt, owner, `third_phase` 0.5, armed game time), to the boss's persistent data. The key is saved with the entity, so the advanced mode survives unload and restart. If the key no longer matches the origin tag, it is ignored.
- **Phase start.** A NeoForge `EntityTickEvent.Pre` listener returns at once for anything that is not an armed server-side `Ignis_Entity`. For an armed boss it mirrors the native `tick()` start condition: `!isNoAi`, `getAnimation() == NO_ANIMATION`, no pending shield break (`getShieldDurability() > 2 && !getIsShieldBreak()`), `getBossPhase() == 1`, and health at or below `0.5 * maxHealth`. When all hold, it calls `setAnimation(PHASE_3)`. The phase uses no mixin and no new damage, health or attribute calls.
- **Native seams checked by `build.py`.** These are checked against the exact Cataclysm 3.33 bytecode:
  - The order in `tick()` is shield break, then `PHASE_2` at 2/3 (phase < 1), then `PHASE_3` at 1/3 (phase < 2).
  - `PHASE_3` has exactly one native start site.
  - `aiStep()` commits `setBossPhase(2)` at animation tick 58 of `PHASE_3`.
  - `hurt()` keeps its phase damage gate.
  - The pinned rematch JAR writes the origin tag right after `setUUID`.
  - The mastery and First Star APIs keep their exact signatures.

The native `hurt()` gate still holds Ignis at one third in phase 1 if the earlier start has not fired yet, for example while an attack animation is running. The advanced start always comes first or at the same time, so the enhanced phase is never shorter than the native one.

## Pins

| Input | SHA-256 |
| --- | --- |
| Integrated.215 server ZIP | `0b5a7dc9c2511228ec6ab3785c649ed65828b59c70047864db54f5d0c04ccbc6` |
| Cataclysm 1.21.1-3.33 | `371956d0c2e3b56729ee93b955e936875d210e372fe734cdb74326d89ef79875` |
| lionfishapi 3.1 | `aeebf0692650afbbc78259c0d4e3d5b7edf037707e8ae5d56045066d83a19cf6` |
| atmx-paid-ignis-rematch-0.1.3.2 (`testing/claude-lead216-spider-chain/consumers/`) | `02b5289267f674a46ff250fe123ebb9590a773fa75fc8d649dc0c795dd777d7b` |
| atmx-paid-ignis-rematch-0.1.3.1 (215, class-identity check only) | `4e754a3515810dab2a53c73909f65597ef5cb894bc2d28a394398fdb0d625696` |
| atmx-creature-mastery-0.1.0 | `e9f9c0196034e67ce3295288e77b4d64724cafc6071cbf07c0e800cc8724f450` |
| atmx-star-fabrication-0.1.0 | `f837f65872b55d7d5dfc36b7eae9118a14c9f00f680a79de100cf1484d5a0939` |
| atmx-progression-provenance-0.1.0 (classpath only) | `2b210fcc05bae4a8e92f1931bc691198efbafbe90cbe750bedd3dcfb5e2732e0` |

NeoForge 21.1.266 and the Minecraft 1.21.1 platform libraries are pinned in `build.py`.

**Output:** `testing/claude-lead216-boss-rematch/atmx-ignis-advanced-crucible-0.1.0.1.jar`, SHA-256 `d1e969c1ec9ae79ffd72d748d92ac2dfbf785f5fe98e34e2ef3784dd6abcf367`, with the receipt `ignis-advanced-crucible-0.1.0.1.json`. Version 0.1.0.1 differs from the superseded, never-packaged 0.1.0 (`4aeba5b9…08d6`) only in metadata: it requires `atmxignisrematch [0.1.3.2]` instead of `[0.1.3.1]`. The class files are the same.

## Reproduce

```powershell
py -3.13 -B development/experiments/claude-lead216-boss-rematch/build.py
```

The build is offline `javac --release 21`. It compiles twice in clean directories and requires byte-identical JARs. A later rebuild must also match the stored JAR.

## Verified (static, implementation evidence)

- Every pin in the table above.
- The native Ignis phase order, thresholds, single `PHASE_3` start, and the tick-58 phase commit.
- The paid rematch origin stamping and the mastery and First Star API signatures.
- The compiled scope: one `setAnimation(PHASE_3)` call, no `PHASE_2` call, and no mixin, spawn, damage, health, attribute, loot, block or chunk calls.
- The plain-JVM fixture passes 16 `CrucibleRule` cases: thresholds, the untouched-boss arming rule, and every start-condition branch.
- The build is byte-reproducible.

## Unverified (runtime evidence, not collected because of the live-game hold)

- Mod loading and command registration on a dedicated server, and the order of dependency loading.
- That `setAnimation(PHASE_3)` from `EntityTickEvent.Pre` plays and syncs to clients the same way the native call does, including the phase music and the visual transition.
- That an armed boss reloaded from disk keeps its advanced mode.
- That the shield-break precedence works in a live fight.
- Real fight length, solo and group difficulty, and balance. Broader balance acceptance stays open.
- Interaction with `ignis-repeat-control` (Slowness cap) and `boss-effect-resistance`. These touch effects, not phases, and were not tested together.

## Deliberately not included

- **No extra loot or record.** The Crucible pays the native Ignis loot of the paid rematch only. A personal "Crucible victory" record would need a committed-death credit path, and that is left for a follow-up. It would use the `creature-mastery-records` and `progression-provenance` APIs and would need its own witness.
- No change to ordinary encounters, the standard paid rematch, spawn admission or arena claims.
- No quest or Field Manual text. Proposed text is in the lane notebook for the chapter and Field Manual owners.

## Rollback

Remove the `ignis-advanced-crucible` component from the plan and rebuild, or remove the JAR from a stopped server. Armed bosses then fight as the standard paid rematch. The leftover `atmx_ignis_advanced_rematch_v1` tag is ignored and harmless. Nothing else is written, so nothing needs deleting.
