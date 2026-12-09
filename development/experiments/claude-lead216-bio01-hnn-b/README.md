# Paid HNN cohort B

BIO-01 and BIO-02. Three more ordinary virtual models for Hostile Neural Networks 6.6.0, same format, `atm10expanded:hnn_wildlife` natural-attunement admission and checks as `claude-lead216-bio01-hnn` (key `hnn-dimension-cohort`). Files and IDs are disjoint from it: model IDs `atm10expanded:ordinary/cohortb_*`, lang namespace `atm10expanded_cohort_b`, script `atmx_hnn_cohort_b.js`.

| Natural creature | Natural spawn (add_spawns modifier) | Output per prediction | Model FE/t |
| --- | --- | --- | ---: |
| Birch Creeper (`creeperoverhaul:birch_creeper`) | birch biomes | 1 Gunpowder | 128 |
| Lost Soul (`forbidden_arcanus:lost_soul`) | Overworld | 1 Soul | 128 |
| Necromancer (`irons_spellbooks:necromancer`) | Overworld | 1 Arcane Essence | 128 |

Rules: natural specimens only (packaged guard), one Prediction Matrix plus FE per simulation, count 1, unconditional single-roll native loot only, no boss, no spawn authority, no free-resource outputs. Taken by `hnn-aquatic-routes` (claude-lead216-bio06): Dolphin, Turtle, Man o' War, Shrimp, Tuna; the build rejects any entity or overlay path used by it or by `hnn-dimension-cohort`. Left out: Birch Creeper's Birch Log (free; the loot check would accept it, excluded by policy), Necromancer Scroll (conditional), Evilcraft Poisonous Libelle (non-standard loot table type), Bumblezone Rootmin (Grass Block), Ravager Saddle, Turtle and Panda (free Seagrass, Bamboo), leather and feather animals, vanilla creatures.

## Build and verify
`py -3.13 -B development/experiments/build.py`

Same closure (plus the sibling check) over all four Integrated.215 profile archives (no existing model covers these entities or IDs, none boss-tagged, each still a natural-spawn direct-loot candidate, HNN 6.6.0 selected, providers unchanged baseline JARs, guard bytes, HNN codec via `javap`). Natural habitat comes from the provider's biome file or, for these mods, a positive `neoforge:add_spawns` biome modifier naming the entity. Outputs: `testing/`.

## Unverified
KubeJS tag load, HNN registry decode, attunement of modifier-spawned specimens, Chamber and Fabricator output, JEI display. Minecraft not launched. `requires` version strings in `proposed-plan.json` come from each JAR's mods.toml; the lead should confirm they match the lock's convention (Iron's Spells uses `1.21.1-3.16.3`).

## Rollback
Remove the component with a matching stopped-world backup; existing model items become inert.
