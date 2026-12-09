# Nuclear Radiation reach hold

MP-03 (waste-item radiation, effects that cross claims) and MP-02. Nuclear Radiation 1.0.24 (`0781dc70…2400`) is packaged as a Modrinth addition of `native-fusion`, both sides, together with NuclearCraft. It is not part of ATM10 8.6.

## Gap (bytecode defaults of `igentuman.nr.config.RadiationConfig`, COMMON file `nuclear_radiation-radiation.toml`)

- `[features] itementity_radiation = true`: radioactive item entities on the ground are world sources (`RadSourceEvents`). Waste can be thrown, dropped or carried by water into another team's claim. FTB Chunks does not stop item entities.
- `[features] chunk_contamination = true`: sources contaminate nearby chunks over time, and contaminated chunks dose the entities in them (`RadSourceEvents`, `EntityDoseProcessor`, fallout zones). This spreads into neighboring claims.
- `[radiation] max_source_radius_m = 64` (range 1..1024): the hard cutoff for a source's contribution (`RadiationSimulator`, `EntityDoseProcessor`).
- `[block_irradiation] enabled = true`: rays from strong sources rewrite grass and leaves across claim borders. This was analyzed earlier by `claude-wave-permissions/nuclear-irradiation-hold`.

## Change

A new pinned file `config/nuclear_radiation-radiation.toml`, side both, SHA-256 `67137870bc8be38557102043246181dc11dac78477ac330978934f39e50a10ae`. It sets only these four keys:
- `itementity_radiation = false`
- `chunk_contamination = false`
- `max_source_radius_m = 16`
- `block_irradiation.enabled = false`

NeoForge fills every other key with the publisher default when it corrects the COMMON file.

This stays on: inventory, container, block and fluid sources, entity dose, corium, shielding and the project dampener. The reach of these sources is cut to one chunk, matching the Mekanism reach hold. Dropped waste no longer radiates. Waste still doses its holder, and doses anyone within 16 m when it is stored, placed or held as a fluid.

### Why this is not a full-file upstream replacement

No upstream file exists. ATM10 8.6 (ServerFiles and the client pack) does not ship `config/nuclear_radiation-radiation.toml`, because the mod is a project addition and NeoForge generates the file on first start. So there is no `upstream_sha256` to record. This follows the partial COMMON file precedent of `nuclear-irradiation-hold`.

### Ownership

No Integrated.214 or .215 package, lock or plan ships this destination. That includes the `native-fusion` `config` directory overlay, which holds only `nuclearcraft/multiblocks.toml`. No other `proposed-plan*.json` proposes it. This component includes `block_irradiation.enabled = false`, so it supersedes the unpackaged `claude-wave-permissions/nuclear-irradiation-hold`, which never had a plan. Retire that one rather than package both.

## Files

- `verify.py`: run `py -3.13 -B development/experiments/claude-lead216-mp03-claims/nuclear-radiation/verify.py`. It:
  - generates the frozen overlay under `testing/claude-lead216-mp03-claims/nuclear-radiation/config/`;
  - pins the JAR and asserts the file name and COMMON type, the top-level sections, the four keys with their defaults and the `max_source_radius_m` range, and the consumer classes;
  - checks the upstream absence;
  - pins all four Integrated.215 receipts, ZIPs and locks, including the Nuclear Radiation addition row;
  - checks that the destination is free in every lock, archive and plan, and in config directory overlays;
  - composes 215 plus this component in memory;
  - writes `verification.json`.
- `proposed-plan.json`: component `nuclear-radiation-reach-hold`, `depends_on: ["native-fusion"]`, no `requires` (the mod is published by `native-fusion`), and one overlay with `sha256` only.

## Verified and unverified

Static verification passed. Unverified at runtime:
- that NeoForge keeps these values and fills the rest without resetting the file;
- that dropped waste no longer doses anyone;
- that no chunk contamination or fallout occurs;
- the 16 m cutoff;
- that no gameplay or recipe depends on fallout dust or contaminated chunks. Fallout deposition needs airborne chunk activity and is expected to stop. This was not checked against recipes.

## Rollback

Drop the component and delete the generated `config/nuclear_radiation-radiation.toml` from stopped profiles. It is a COMMON file that NeoForge regenerates with the defaults. Terrain that was already transformed is not restored.
