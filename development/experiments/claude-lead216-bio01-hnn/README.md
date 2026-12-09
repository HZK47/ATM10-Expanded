# Paid dimension-cohort HNN models

BIO-01 and BIO-02. Four ordinary virtual models extend Hostile Neural Networks 6.6.0 to three more dimensions. The format, entity-tag admission and per-entity checks are those of `claude-wave-hnn/starlight-hunters`.

| Natural creature | Dimension and habitat (biome JSON) | Fabricator output per prediction | Model FE/t |
| --- | --- | --- | ---: |
| Tiny Bird (`twilightforest:tiny_bird`) | Twilight Forest, 11 biomes, `creature` | 1 Feather | 64 |
| Stoneborn (`undergarden:stoneborn`) | Undergarden, 5 forest and field biomes, `monster` | 1 Depthrock Pebble | 64 |
| Beehemoth (`the_bumblezone:beehemoth`) | Bumblezone, 9 biomes, `creature` | 1 Bee Stinger | 128 |
| Honey Slime (`the_bumblezone:honey_slime`) | Bumblezone, 8 biomes, `creature` | 1 Sugar | 64 |

## Rules this keeps
- First discovery stays natural. The script adds the four IDs to `atm10expanded:hnn_wildlife`, so the packaged `atm10-hnn-wildlife-0.1.1.jar` guard accepts blank-model attunement only for a real player and a living `NATURAL` or `CHUNK_GENERATION` specimen.
- Output is finite and paid: one Prediction Matrix and the listed FE per simulation, one prediction per Fabricator operation, count 1, base drop the general Overworld Prediction. Native tiers and training are unchanged.
- Only unconditional single-roll native loot branches are used. The Honey Slime's Slimeball (chance-gated pool) is left out.
- No boss, encounter or boss-tagged entity. No spawn authority, spawner, recipe, quest, Java or save-schema change.
- Left out on purpose: Bumblezone Rootmin (passes the loot check but its only drop is a Grass Block, a free resource), Undergarden rot family and Denizen (conditional Utheric Shard and mask), Aether, Twilight Forest and Ad Astra creatures with no loot table or no data-declared natural spawn (see the Integrated.205 coverage report). Ad Astra has no entity loot table at all, so there is nothing to mirror.

## Build and verify
`py -3.13 -B development/experiments/claude-lead216-bio01-hnn/build.py`

It re-runs the lane coverage closure (`claude-wave-hnn/coverage_audit.py` logic) over the server archive of every Integrated.215 profile (base, stellar.1, mobility.1, skyfall.1), each pinned to its receipt hash. In each profile it requires that no model already covers any of the four entities or model IDs, that none is boss-tagged, and that each is still classified as a natural-spawn direct-loot candidate. It also checks that HNN 6.6.0 is the selected replacement, the three providers are unchanged baseline JARs with matching bytes, the wildlife guard bytes, the HNN codec and fee calls with `javap`, registry names, positive biome spawns and the exact loot branch of every output. It writes the `kubejs/` files once and byte-checks them on rebuild. Outputs go to `testing/claude-lead216-bio01-hnn/` (overlay ZIP, audit JSON).

`proposed-plan.json` holds component `hnn-dimension-cohort` (both sides, `depends_on` `hnn-wildlife`). The lead composes it.

## Unverified
KubeJS tag load, HNN registry decode and client sync, Survival attunement, Simulation Chamber and Fabricator output, JEI display. Minecraft was not launched. The historical registry witness (`benchmarks/expanded-hnn-fish-2`) predates later mods; live inventory is open.

## Rollback
Remove the component with a matching stopped-world backup. Existing model and prediction items become inert without their data definitions.
