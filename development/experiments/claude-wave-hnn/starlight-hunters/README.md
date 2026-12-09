# Paid Starlight hunters HNN models

This covers BIO-01 and BIO-02. It adds seven ordinary virtual models to Hostile Neural Networks 6.6.0 for natural Eternal Starlight 0.9.1 creatures and one Otherside creature from Deeper and Darker 1.4.1. These creatures had no model in Integrated.205. The overlay is additive KubeJS data: seven data models, English trivia, and one entity-tag script.

| Natural creature | Native habitat (biome JSON) | Fabricator output per successful prediction | Model FE/t |
| --- | --- | --- | ---: |
| Lonestar Skeleton (`eternal_starlight:lonestar_skeleton`) | 20 Starlight biomes, `monster` | 1 Bone or 1 Deepsilver Nugget | 128 |
| Nightfall Spider (`eternal_starlight:nightfall_spider`) | 20 Starlight biomes, `monster` | 1 String | 128 |
| Crystallized Moth (`eternal_starlight:crystallized_moth`) | Crystallized Desert, `creature` | 1 Red or 1 Blue Starlight Crystal Shard | 128 |
| Twilight Gaze (`eternal_starlight:twilight_gaze`) | The Abyss, `water_creature` | 1 Seeking Eye | 128 |
| Zombified Ratlin (`eternal_starlight:zombified_ratlin`) | Dark Swamp, `creature` | 1 Leather or 1 Rotten Flesh | 64 |
| Starlight Yeti (`eternal_starlight:yeti`) | Permafrost Peaks and Starlight Permafrost Forest, `creature` | 1 String | 64 |
| Sculk Centipede (`deeperdarker:sculk_centipede`) | Otherside Deeplands, `monster` | 1 String | 128 |

## Rules this keeps

- **First discovery stays natural.** The script adds all seven entity IDs to `atm10expanded:hnn_wildlife`. The packaged `atm10-hnn-wildlife-0.1.1.jar` guard (`WildlifeAttunement`) then allows blank-model attunement only for a real player and a living specimen that spawned `NATURAL` or `CHUNK_GENERATION`. Spawner, command, conversion and fake-player specimens are refused. The build checks this from the guard's bytecode.
- **Output is finite and paid.** Native HNN tiers and training are unchanged. Each simulation consumes one Prediction Matrix plus the listed FE/t. Each Loot Fabricator operation consumes one prediction and native Fabricator power, and gives one selected item at count 1. The optional bounded Data Center fleet (`atmx-hnn-bounded-fleet`) still limits throughput.
- **Only direct native drops.** Every output is an item entry in a single-roll pool of the creature's own loot table, with no pool or entry condition. The native drop can reach at least 1. Player-kill drops (the Nightfall Spider's eye), entity-state drops (White Yeti Fur) and chance-only drops (the Thirst Walker's tooth) are left out. The build rejects them; the negative checks are recorded in the lane notebook. This follows the convention of the earlier Undergarden and Aether cohorts.
- **No physical reproduction is added.** No first-victory or unique-reward permission is added, and no save schema changes. Boss and encounter entities such as the Starlight Golem, Lunar Monstrosity and The Gatekeeper stay outside this cohort.

The base drop is the general Overworld Prediction, as in the earlier Aether, Otherside and Undergarden cohorts. HNN 6.6.0 has no Starlight or Otherside prediction item.

## Build and verify

```
py -3.13 -B development/experiments/claude-wave-hnn/starlight-hunters/build.py
```

The build checks:
- the Integrated.205 archive hashes and its lock (HNN 6.6.0 replacement, unchanged baseline Eternal Starlight and Deeper and Darker JARs)
- the provider and guard JAR hashes
- the HNN `EntityDataModel` codec fields and the Simulation Chamber and Loot Fabricator fee and output calls, with `javap`
- that no existing model claims these entity IDs or model IDs, using `../coverage_audit.py` over the full server closure
- registry names, positive biome spawns and the exact loot branch for every output

It then writes the committed `kubejs/` files once and only re-checks them on later runs, so a rebuild must reproduce identical bytes. Its outputs go to `testing/claude-wave-hnn/starlight-hunters-build/`: the overlay ZIP and the audit JSON. The overlay hash is `2862469ba17823311d8b28081369481c9e7daedb5b9863fad6a93a89cb44e2c9`.

`plan-proposal.json` holds the proposed candidate component `hnn-starlight-hunters`. It depends on `hnn-wildlife` and goes on both sides with no `side` key, like `hnn-ordinary-coverage-next`. The lead owns composing it.

## Unverified

No Minecraft instance was launched. Still to verify at runtime:
- KubeJS tag loading
- HNN registry decoding and client sync of the seven models
- Survival attunement against natural and synthetic specimens
- Simulation Chamber, Data Center and Loot Fabricator output
- JEI display

## Rollback

Before a world creates these model items, drop the component from the plan. After that, stop the server and keep a matching stopped-world backup before removing it. Existing model and prediction items reference these data definitions and become inert without them. No saved data, Java module or recipe is added.
