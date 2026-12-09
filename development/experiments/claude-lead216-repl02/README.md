# REPL-02 Prismarine-fed Quartz and Lapis branch

Component `claude-lead216-repl02`. Basis: Integrated.216 server archive (sha256 `95918769...29b31a`). Parent preview.20. Requires kubejs 2101.7.2-build.381, create 6.0.10, create_aquatic_ambitions 2.0.4. One server-side KubeJS script, `atmx_repl02_prismarine_branch.js`, replaces three recipes. Generators, the MI mixer, Clay, the Malum Clay-to-Prismarine rite and every Prismarine source are unchanged.

## Finding
Running the conservation audit on the 216 package with the Iron Furnaces prismarine fuel hold applied (that script removal is not modeled by the audit; `run216.py` pops the exact id) leaves two items whose expected recovery is at or above the cheapest paid cost: Sand (144,000 vs 112,000 FE) and Mud (144,000 vs 136,000). Both use the same generator-fed chain: Sand (or Mud) becomes Clay by native MI mixer or Mekanism, the Malum rite turns Clay into Prismarine with no item cost, IE crusher gives 4 Shards, Oritech grinder gives 2 Crystals per Shard, and `create:crushing/prismarine_crystals` gives 1 + 0.5 x 2 = 2.0 Quartz expected. The audit only counted Quartz burned as fuel (9,000 FE). At the Replicator floor (Quartz 400,000 FE, Lapis 784,000 FE), the same chain is worth far more: `priced_value.py` computes, over at most four single-input conversions, the priced FE floor recoverable from one Prismarine as 6,400,000 FE (8 Crystals x 2 Quartz x 400,000) against a 112,000 FE Sand floor. Prismarine Bricks reach 14,400,000. Prismarine also crushes to 0.5 Lapis (392,000 FE) and Bricks to 0.9 Lapis.

## Changes (three recipes)
- `create:crushing/prismarine_crystals`: drop the two Quartz results; Glowstone Dust 10% kept.
- `create_aquatic_ambitions:crushing/prismarine_to_lapis`: Lapis chance 0.5 -> 0.05 (39,200 FE per Prismarine).
- `create_aquatic_ambitions:crushing/prismarine_bricks_to_lapis_and_copper`: Lapis chance 0.9 -> 0.1 (4/9 brick per Prismarine x 0.1 x 784,000 = 34,844 FE).

Result from `verify.py` (component `claude-lead216-repl03` also applied, because it removes the Quartz laser): recoverable priced FE from one Prismarine 6,400,000 -> 280,400, Shard 1,968,000 -> 70,100, Crystal 984,000 -> 0, Bricks 14,400,000 -> 78,400. The quartz and lapis legs are now under the 112,000 FE Sand floor.

## Open
The 280,400 FE left on Prismarine runs through Malum `ice_from_prismarine`, Railcraft ice crushing and `calcite_from_snow_block`. It ends in Calcite, which is already a native renewable multiplier (MI mixer, x2), so it was not closed. A single alternative that would also close everything above is removing `malum:spirit_transmutation/prismarine_from_clay`; the existing hold README keeps that rite, so it is left to the lead. Other generators scanned (MI mixer cobblestone, andesite, calcite; Create crushing of cobblestone and gravel; Oritech cooler ice) show no further priced Quartz, Lapis or similar leg above the Sand floor in the 4-conversion search other than Gravel/Sand dissolution cycles already classed as native multipliers in the REPL-03 audit. The `free_closure.py` item-only reachability pass is not a rate measure (it reaches 55 priced items from Oritech cooler ice once energy is ignored) and was not used to select changes.

Unverified: runtime load of the script and that Create accepts the replaced recipes; the audit does not model script edits other than the one hold; no game launched. Rollback: delete the script.

## Decision recorded (Integrated.217)
The lead keeps `malum:spirit_transmutation/prismarine_from_clay` in place, as the Iron Furnaces prismarine fuel hold README says. Astra decides on it. Residual left open: 280,400 FE of priced value per Prismarine through Malum `ice_from_prismarine`, Railcraft ice crushing and `calcite_from_snow_block` (Calcite, a native renewable multiplier). Removing the rite would close it together with the branch above.
