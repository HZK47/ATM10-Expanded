# Abyssal Trial group play and mastery (trial 0.1.2)

BOSS-01. Successor to `atmx-leviathan-abyssal-trial-0.1.1`, which Integrated.205 ships through the `leviathan-abyssal-trial` component. It is the same dedicated-server mod (`atmxleviathantrial`). It adds team play, a personal mastery ladder and one harder optional variant to the post-Star Leviathan trial. The Leviathan's health, damage, attacks, AI, the altar cost and Cataclysm's own loot table stay unchanged.

## The gap

In 0.1.1 the payout and the personal record went only to the payer, and only if the payer landed the final hit. Teammates could fight but earned nothing, and the payer's team had to hold back so the payer could finish. Every rematch was also identical, and nothing marked or rewarded mastery. BOSS-01 asks for optional multiplayer coordination, rewards verified for several players, a real challenge in the first rematches, mastery that matters, and optional advanced versions where the native mod supports them.

## Behavior

**Arming (unchanged for the standard trial).** `/atmxleviathanchallenge arm <altar x y z>` arms the standard trial. The native phase starts at 60% instead of 50%. The admission rules are unchanged: the payer's own Sunken City victory, the world's first paid Star, the payer's own full-health Leviathan from the original altar, and the team's claimed and loaded Sunken City.

**Team contribution (new).** After the earlier phase has actually started, the mod records the direct damage that each real Survival member of the trial's FTB team deals to the boss with melee, an arrow or a thrown trident. Players from other teams can still fight under native rules, but they earn no credit. Fake players, minions and indirect damage are not counted. The record holds up to 16 contributors.

**Final hit and payout.** The final hit may come from the payer or from a teammate who has already dealt phase damage and stands in the same claimed city. The payer must still be online in that city, as in 0.1.1. Each fight still pays out once: one Heart of the Sea, alongside Cataclysm's native drops.

**Personal ladder (new).** When a trial fight is committed (the native death runs and the payout is spent), each credited player advances one step. A player is credited by dealing at least 5% of the boss's maximum health during the phase, or by landing the accepted final hit. They must also be on the same team, alive in Survival in the claimed city, and hold their own Sunken City victory. The steps are:

| Step | Milestone / advancement | Unlocks |
| --- | --- | --- |
| 1 | `atmxleviathantrial:abyssal_victory` (existing 0.1.1 ID, so old records count) | — |
| 2 | `atmxleviathantrial:abyssal_return` | — |
| 3 | `atmxleviathantrial:abyssal_mastery` | Deep Trial for this player as payer |
| Deep | `atmxleviathantrial:deep_victory` | — |

The ladder is stored as `DiscoveryRecords` `PERSONAL_VICTORY` with witness `atmxleviathantrial:committed_native_trial`, the same store and witness that 0.1.1 uses. Each step's advancement is granted through its only criterion, `witnessed`. `/atmxleviathanchallenge status` shows the step count and Deep Trial state, and restores missing advancements.

**Deep Trial (new, optional).** `/atmxleviathanchallenge deep <altar x y z>` requires the payer's own Abyssal Mastery. The native phase starts at **75%**, which lengthens Cataclysm's enhanced phase without changing health, damage or attacks. The payout is the Heart of the Sea plus **one more roll of the Leviathan's own native loot table** (Tidal Claws, Abyssal Egg and a 10% disc roll), using the same death context. Deep Victory is recorded only for players who already held Abyssal Mastery before that fight.

**Why this shape.** The standard trial is unchanged, so the first rematches stay exactly as hard. Mastery takes three committed paid fights. A Sacrifice costs a Heart of the Sea and eight other inputs, and only the Heart comes back. The harder variant changes only the timing of the native phase, not health, so the challenge is the boss's own enhanced attack set for longer. Each reward depends on a committed native death after a native phase transition. No command, checkbox, machine or traded item can produce one.

## Saved data

- **Boss NBT.** The existing key `atmxleviathan_abyssal_trial_v1` keeps its seven fields unchanged. A new key, `atmxleviathan_abyssal_trial_party_v1`, holds `boss`, `variant` and `damage[{player, dealt}]`. Both keys are cleared on a fresh spawn, as before.
- **World provenance.** Three new milestone IDs (listed above) in the existing `DiscoveryRecords` SavedData.

## Exact inputs

All inputs are pinned by `build.py` against the Integrated.205 archives (client `e4a7e19b…e2cce5`, server `ba953289…dd4f4`) and its `release-lock.json`:

- Parent: `atmx-leviathan-abyssal-trial-0.1.1.jar` `0117883c2ecf0e844ff623cd716a7e7bd4d3a3fd471726d1512b18c55d04af43`
- Cataclysm `1.21.1-3.33` `371956d0…9ef79875` and lionfishapi `3.1` `aeebf069…cf6`
- `atmx-leviathan-sunken-city-mastery-0.1.0` `794e055d…e8d`, `atmx-star-fabrication-0.1.0` `f837f658…939` and `atmx-progression-provenance-0.1.0` `2b210fcc…e0`
- FTB Chunks `2101.1.24`, FTB Teams `2101.1.12`, FTB Library `2101.1.39` and Architectury `13.0.12`
- Minecraft 1.21.1 and NeoForge 21.1.266, through the shared build classpath

The metadata, dependencies and mixin config are inherited byte for byte, except that the version becomes `0.1.2`.

## Build

```
py -3.13 -B development/experiments/claude-wave-bosses/abyssal-trial-mastery/build.py
py -3.13 -B development/experiments/claude-wave-bosses/abyssal-trial-mastery/make_plan_fragment.py [--plan integrated-development-candidate-206]
```

The build writes `testing/claude-wave-bosses/abyssal-trial-mastery/atmx-leviathan-abyssal-trial-0.1.2.jar` (`b8f4b41073dcc49001f753093995531497e4b3bfa89924c664184e6ab2290818`, identical across two runs) and `verification.json`. `plan-fragment.json` contains the `component_replacements` entry for `leviathan-abyssal-trial`. Its `previous_sha256` is `6ce22bf2…0202b`, which is the same for Integrated.205 and 206.

## Rollback

On a stopped server, put the 0.1.1 JAR back. For a package, drop the replacement entry and rebuild. After a rollback:

- A boss armed as Deep becomes a standard 60% trial.
- The party key stays in that boss's NBT but is ignored.
- Ladder records stay in provenance. The three new advancements no longer exist, so their progress is ignored.
- `abyssal_victory` keeps working.

Nothing is deleted.

## Evidence

**Verified offline (`build.py`):**

- Every provider and archive hash matches Integrated.205. No other selected companion hooks the Leviathan phase.
- The 0.1.0 native contract checks pass again: phase constant, animation, altar, death and drop ordering.
- The native loot pools are exactly Tidal Claws, Abyssal Egg and the disc. In NeoForge, `LivingEntity.hurt` calls `actuallyHurt` before `die`, and `actuallyHurt` fires the Post damage event.
- Checked separately with `javap` (not in `build.py`): `The_Leviathan_Entity.hurt` calls `LLibrary_Boss_Monster.hurt`. That method applies Cataclysm's `DamageCap` and range limit, then calls `LLibrary_Monster.hurt` to reach vanilla damage handling, so the contribution record counts the boss's capped damage.
- The JAR compiles against the exact classpath. Exactly five classes change and three advancements are added.
- No unchanged parent class calls a changed method.
- Bytecode ordering checks pass for `reward`, `contribute`, `arm` and `aroundDeath`.
- The trial does not spawn entities, change health or attributes, or force-load chunks.
- The detached fixture (`TrialMasteryFixture`) passes. It covers the 60% and 75% boundaries, the party NBT round trip and malformed or oversized rejection, the member cap, the 5% credit rule, finisher credit, ladder order, the Deep Victory rule, committed-transition confirmation, and 0.1.1 `TrialState` compatibility.

**Not verified (needs an authorized launch):**

- Live fights: phase timing at 75%, the Post event on each real direct hit, and the extra loot roll.
- Credit for two or more real players on one team, with and without an outsider.
- Advancement display and toasts.
- Solo and group balance: clear time and how readable the attack warnings stay in the longer phase.

T-BOSS-01 remains open.
