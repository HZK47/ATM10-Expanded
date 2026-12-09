# Durable Abyssal Trial mastery 0.1.3

BOSS-01 and T-SAVE-01. This dedicated-server companion replaces the selected Integrated.207 trial 0.1.1. It carries the optional Claude 0.1.2 teamwork, mastery and Deep Trial design with a durable encounter hold, stricter contribution, and a narrower bonus. The regular Cataclysm fight, sacrifice recipe, base loot, and original Sunken City victory remain native.

## Playing

After earning your own paid Sunken City Leviathan victory and after the world's first paid ATM Star, offer the native Abyssal Sacrifice beside a loaded Altar of Abyss in your team's claimed Sunken City. Before the Leviathan is damaged, run `/atmxleviathanchallenge arm <altar x y z>`. The standard trial starts the native enhanced phase at 60% instead of the usual 50%. Push it into the earlier window before going below 50%.

The payer can deliver a direct final blow. A teammate can finish after a prior positive nonlethal melee, arrow or trident hit during the enhanced phase, with the same authentic loaded claim at the time of the hit and at the finish. The payer must still be present there. A connected Survival teammate with their own original Sunken City victory earns one ladder step with qualifying phase damage of at least 5% of maximum health or as the accepted finisher.

Three paid trial victories advance your personal record to Abyssal Mastery. Arm an eligible new fight using `/atmxleviathanchallenge deep <altar x y z>` to start the native enhanced phase at 75%. A successful trial can return one Heart of the Sea. Deep adds one roll of the raw Cataclysm Leviathan loot table limited to one Tidal Claws, one Abyssal Egg and one Leviathan disc when each occurs in that roll. The extra roll skips NeoForge global loot modifiers. A player who already holds Mastery when the final award is calculated can earn Deep Victory. Completing Mastery on that same death earns the Mastery step alone. Use `/atmxleviathanchallenge status` to check personal records and restore advancement display from saved provenance.

## Recovery and rollback

The normal native death path checks the actual authenticated Survival players, paid summon provenance, boss UUID, loaded native altar, and current team claim and anchor generation. Before adding the Heart or Deep loot and marking entity state SPENT, the first eligible death creates `<world>/data/atmx-abyssal-trial-<boss UUID>.journal` with exclusive creation. The witness also includes payer, current team, altar, city, claim generation, finisher and variant. It forces the file and reads its exact bytes back. The later native death callback grants a ladder step only after observing the PHASE_STARTED-to-SPENT transition and native DYING pose. Existing files, including incomplete or foreign markers, always hold that UUID.

| Interruption | Result after restart |
| --- | --- |
| Before creation and before any project payout | An older still-live entity can qualify on a new real death. |
| During writing or readback | A surviving marker holds the UUID. Any project reward from this attempt may be lost. |
| After the forced hold and before SPENT, loot or a personal record | The encounter cannot retry project payout. This includes split saves with an older still-live entity and already-saved personal records. |
| While native drops or a subset of participant records are saved | Durable results remain. Held or lost results receive no automatic make-up at this boundary. |

The journal is an at-most-once hold under a normal server process crash or split save on the local filesystem. Vanilla entity and player saves commit separately. Native drops follow the ordinary death path on recovery. These checks cover a normal process crash with durable world data, while coordinated backups are required for filesystem rollback or power loss. Keep the small journal records with all world backups, never use deletion to settle an uncertain payout, and restore coordinated world snapshots. No new world scans or tickets are used.

An original 0.1.1 armed encounter can continue as Standard. Only the repaired claim-scoped nonlethal party damage counts; old experimental 0.1.2 party state keeps its variant and starts contribution again. Malformed party records hold project payout and continue the native fight. The old trial state key and first-victory IDs remain usable. Finish active trials before switching versions. Reinstalling 0.1.1 disables the new journal gate and Deep mode, so keep the data and use a coordinated backup if rolling back a world that has already used 0.1.3.

## Reproduce

```powershell
python -B development/experiments/leviathan-trial-durable-mastery/build.py
```

Uses the four exact Integrated.207 archive and lock pairs, the frozen Claude 0.1.2 JAR and verification, Minecraft 1.21.1, NeoForge 21.1.266, Cataclysm 3.33, lionfishapi 3.1, FTB Chunks 2101.1.24, FTB Teams 2101.1.12, FTB Library 2101.1.39, Architectury 13.0.12, and exact existing native mastery, First Star and Progression Provenance companions. It preserves the previous metadata dependencies, advancements, state codec, death wrapper and phase mixin.

The detached fixtures cover separate-JVM replay with an older encounter snapshot, an incomplete hold, a changed finisher and variant, an independent boss, malformed party and legacy contribution, and the bounded drop predicate. Exact native bytecode verifies post-damage and death callback order and the raw loot entry point. Live fights, claim permissions, phase balance, drop visibility, client UI and full crash recovery remain unplayed.
