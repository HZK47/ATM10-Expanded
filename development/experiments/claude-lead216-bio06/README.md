# Paid HNN aquatic routes

Component key: `hnn-aquatic-routes` (proposed). Requirement: BIO-06 (themed challenges). Depends on `hnn-wildlife`; requires `hostilenetworks` 6.6.0, `biomeswevegone` 2.6.3, `sushigocrafting` 0.6.7, `kubejs`.

## Finding that shaped the route
The Mimic catalog needs no further aquatic index. Every aquatic stock reward is already covered (Snorkel, Flippers, Charm of Sinking, Aqua Dashers, Helium Flamingo, Angler's Hat) and the 0.1.6 tail holds the Jellyfish Necklace. `claude-wave-hnn/mimic_closure.py` shows the only roll item outside the 47 + 20 indices is Eternal Steak, which Artifacts cooks natively. The original 47 indices and the 20 Relics are **untouched**: no Mimic JAR, tag or model is changed. Deep Aether, Aquaculture and Ad Astra were screened and rejected (Aquaculture fish have no data-declared natural spawn, Deep Aether has no aquatic creature, Ad Astra creatures have no loot tables).

## What it adds
Five ordinary HNN 6.6.0 models in the same native data style as `hnn-starlight-hunters` (Prediction Matrix input, Overworld Prediction base drop, count-1 Fabricator outputs, `atm10expanded:hnn_wildlife` natural-attunement tag):

| Creature | Output (count 1) | Sim FE/t |
| --- | --- | ---: |
| Dolphin | Raw Cod | 64 |
| Sea Turtle | Seagrass | 64 |
| Man O' War (Biomes You'll Go) | String or Phantom Membrane | 128 |
| Shrimp (Sushi Go Crafting) | Shrimp | 64 |
| Tuna (Sushi Go Crafting) | Raw Tuna | 64 |

First attunement stays natural: the packaged `atm10-hnn-wildlife-0.1.1.jar` guard only lets a real player blank-attune a living NATURAL or CHUNK_GENERATION specimen. Only unconditional single-roll native drops are modeled (turtle Bowl needs lightning, tuna Bone Meal is chance, dolphin cod has only conditional count functions on the same unconditional entry). Nothing is free: each simulation costs a Prediction Matrix plus FE, each Fabricator cycle a prediction plus FE. The Phantom Membrane output matches what stock HNN already offers for Phantoms, so it opens no new resource class.

## Inputs
Integrated.215 server `0b5a7dc9...` and client `a62504cb...` (receipt `reference/audits/integrated-development-candidate-215.json`). HNN 6.6.0 `e001ae03...`, BWG 2.6.3 `3195f394...`, Sushi Go Crafting 0.6.7 `0a40528d...`, guard `26453098...`. Upstream closure indexed by `claude-wave-hnn/coverage_audit.py` (Integrated.205 base) plus a scan of every data model in the 215 server archive for later collisions.

## Verify
`py -3.13 -B development/experiments/claude-lead216-bio06/build.py` (static; rerun reproduces identical bytes). It checks provider hashes, HNN codec fields and fee calls via `javap`, the guard bytecode, a positive natural spawn source per entity, one unconditional single-roll loot branch per output, and no existing model for these entities or model IDs. Output: `testing/claude-lead216-bio06/` (overlay ZIP `0703bb9b...`, audit JSON).

## Unverified (Minecraft not launched)
KubeJS tag load, HNN registry decode and client sync, natural blank-model attunement of each creature in a real world (Man O' War, Shrimp and Tuna spawn from a single source each, so habitat rarity is untested), Simulation Chamber and Loot Fabricator production, and a Field Manual entry (needs a category and sortnum from the Field Manual owner).

## Rollback
Remove the component from the plan. Models are data only; no save schema or item exists. A player's saved attunement to a removed model is ignored by HNN.
