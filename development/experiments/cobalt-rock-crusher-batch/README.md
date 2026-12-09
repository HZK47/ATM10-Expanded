# Cobalt Rock Crusher Batches 0.1.0

RES-01 and RES-02. An established Cobalt farm can feed an existing advanced NuclearCraft Rock Crusher with 12 Raw Cobalt per batch. It produces 20 Cobalt Dust, enough for five native Cobalt Heat Sinks when the workcell also supplies five Empty Heat Sinks. The original seed needs four nine-ingot Cobalt Blocks, four Imperium Essence and a Prosperity Seed Base. The existing recipe converts eight crop essence to one Raw Cobalt.

| One unupgraded machine | Raw input | Dust output | Nominal game ticks | Nominal FE | FE per dust |
| --- | ---: | ---: | ---: | ---: | ---: |
| Manufactory, twelve original runs | 12 | 24 | 2,400 | 120,000 | 5,000 |
| Rock Crusher, one new run | 12 | 20 | 1,200 | 126,000 | 6,300 |

The Crusher favors throughput after the farm can sustain its input. It sacrifices four dust and adds 6,000 FE per equal raw lot. Base times are per-machine recipe figures. Loaded throughput, catalysts, parallelism, wiring and competing machines require an in-game check.

The exact recipe `atm10expanded:cobalt_raw_rock_crusher_batch` accepts only `nuclearcraft:raw_cobalt` and returns only `nuclearcraft:cobalt_dust`. It adds no item, tag, upgrade, machine or currency. The original four-ore Crusher recipe also returns Osmium and accepts the native ore tag. The Cobalt-60 isotope recipes provide a separate grade. Immersive Engineering's two raw-block Cobalt recipes require a populated `c:storage_blocks/raw_cobalt` tag, which the selected packs do not supply. Tungsten already has a native raw block to feed comparable bulk equipment.

## Build and use

From the workspace root, run `python development/experiments/cobalt-rock-crusher-batch/build.py`. It validates all four exact Integrated.192 archive pairs, exact NuclearCraft 1.3.14 and nearby production resources. It runs the installed native sized ingredient, recipe codecs and item handler against a detached registry. The verification receipt distinguishes that run from static processor-owner evidence. It records all source, artifact and overlay hashes.

Apply the two shared KubeJS resources through the normal candidate overlay, with NuclearCraft and the existing Field Manual on both sides. The source layout is already relative to the instance root. The JARs and configurations are untouched. To roll back, let any active Crusher batch finish and remove the two additive resources at a stopped-profile checkpoint. A removed native recipe may prevent an unfinished processor order from resuming. Previously produced dust, stock machines and crop setups use original identities.

Minecraft has stayed closed. A later normal-game acceptance should inspect JEI, reject the 11-item lot, run the paid 12-item lot through native input and output automation, and verify the original Manufactory and ore routes in the same profile.
