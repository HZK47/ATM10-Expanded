# Mekanism radiation reach hold (MP-03 waste radiation)

MP-03 (section 17.3: "Preserve actual protected land, even if an effect originates outside a claim"), with MP-02 territory protection as context. This follows `claude-lead211-nuclear-fission-meltdown-hold`, which disabled fission meltdowns in Integrated.214 but left "waste-item radiation" open.

## How Mekanism waste radiation reaches other land (Mekanism 10.7.19.85, SHA-256 `004dbc9f...4f43`)

Mekanism has no item-entity radiation. Radioactive items only dose their holder. World radiation comes only from `RadiationManager.radiate(Level, BlockPos, double)`, which is gated by `[radiation] enabled`. Static `javap` of the pinned JAR shows these callers:

- `TileEntityMekanism.blockRemoved`: a broken Mekanism block that holds a radioactive chemical (a machine, chemical tank or Radioactive Waste Barrel) dumps the whole stack as a source at its position. When radiation is enabled, `collectChemicalTanks` drops radioactive contents from the item, so the chemical can't be carried away instead. A sneak wrench dismantle is refused (`WrenchResult.RADIOACTIVE`).
- `ChemicalNetwork.disperse`: a broken or split pressurized tube network releases its buffer.
- `PacketDropperUse.handleChemicalTank`: the Gauge Dropper dumps a tank.
- `FormationProtocol.doUpdate`: a broken multiblock releases its contents. The fission meltdown path is already off.
- Outside Mekanism: Applied Mekanistics 1.6.3 `MekanismKey.addDrops` (an ME store holding chemicals is broken) and `mekmm-1.21.1-1.4.2.jar` `com.jerry.mekaf...TileEntityPressurizedReactingFactory.dump`.

Source magnitude is `radioactivity × amount in mB`. The native data map gives nuclear waste and spent nuclear waste 0.01, plutonium 0.02 and polonium 0.05 per mB. A full Radioactive Waste Barrel (`wasteBarrelCapacity = 512000`) of nuclear waste is therefore a 5,120 Sv/h source. Exposure is `magnitude / max(1, distSqr)`. A source only counts at a position inside its tracked cuboid: ±`chunkCheckRadius × 16` blocks on every axis (`RadiationLevelData.MAX_BLOCK_RANGE`, `IndexedCuboidMap.track`). Sources decay by `sourceDecayRate = 0.9975` about once a second, so a large source persists for hours.

The upstream default `chunkCheckRadius = 5` means 80 blocks, which is five chunks into neighboring land. A player who breaks a full waste barrel on their own land or on shared unclaimed land, up to 80 blocks from another team's claim, gives that claim 0.8 Sv/h at 80 blocks, 3.2 Sv/h at 40 blocks and about 18 Sv/h at 17 blocks, for hours. FTB Chunks blocks breaking and interacting inside a claim. It does not stop radiation from a source outside the claim.

## Change

This is one full-file overlay of `config/Mekanism/general.toml`. Upstream is SHA-256 `4cb9d135...e062`, identical in ServerFiles-8.6 and the client pack, and the file is a SERVER config (`GeneralConfig.getConfigType`). The only difference is in `[radiation]`: `chunkCheckRadius = 5` becomes `1`, the native minimum (range 1..100). Every other byte, including CRLF endings, is unchanged. The overlay SHA-256 is `f6f3cc461afd1137c70973fd9d1eae06e4f498e82a3f39a9d7cff6ae5ef55bf0`.

Effect: each world source now counts only within ±16 blocks on every axis, so it can reach at most one chunk past the source's own chunk, instead of five. Radiation stays enabled, so these stay the same:
- spill dose near the spill
- personal dose from carried waste
- the ban on dumping radioactive contents into dropped items or through wrench dismantles
- Radioactive Waste Barrel decay
- hazmat and the project's Radiation Dampener and Radiation Attenuation companions, which depend on `mekanism:radiation` damage

The change creates no resource or energy. A spill still has to be avoided or waited out, but the hazard is now local.

The cost: a player 17 or more blocks from their own spill is no longer dosed by it, where before they received up to about 18 Sv/h from a full barrel. The meltdown radiation reach would shrink the same way, but meltdowns are already disabled.

## Not closed (blocker for full claim isolation)

Within 16 blocks, a source just outside a claim still doses entities inside that claim, for example a barrel broken in unclaimed land next to the border. No native Mekanism config, tag or data map can make exposure claim-aware. The only native knobs are global: `enabled`, `negativeEffectsMinSeverity`, decay rates and the radioactivity data map. Each of these would also remove the hazard on the dumper's own land, or let radioactive waste be voided or carried freely. Full isolation needs a server Java companion. The precise design: in `RadiationLevelData.getRadiationLevelAndMaxMagnitude(BlockPos)`, skip a source when the queried position's chunk is claimed by an FTB Chunks team other than the owner of the source's chunk. Do not delete the source. That is out of scope for a config deliverable. Until then, operators can clear a griefed area with Mekanism's own `/mek radiation removeAll` (or `reduce`), which are native admin commands.

Separate provider, also open: Nuclear Radiation 1.0.24 (`0781dc70...2400`, packaged with NuclearCraft by `native-fusion`) has, by bytecode defaults:
- `[features] itementity_radiation = true`: dropped radioactive item entities act as world sources, and items can be thrown or carried by water into a claim
- `[features] chunk_contamination = true`: contamination spreads into nearby chunks
- `[radiation] max_source_radius_m = 64` (range 1..1024)

These keys are in `config/nuclear_radiation-radiation.toml`, which `claude-wave-permissions/nuclear-irradiation-hold` proposes to own and which is not in any Integrated.214 package. This component does not touch that file, to avoid a collision. The owner of that file has to decide.

## Files

- `verify.py`: generates the overlay under `testing/claude-lead216-mp03-radiation/config/Mekanism/general.toml` and checks it.
  - Pins the upstream config, the Mekanism JAR and the radioactivity data map.
  - Asserts the bytecode facts above: `defineInRange(5, 1, 100)`, SERVER type, `MAX_BLOCK_RANGE = radius * 16`, cuboid tracking and lookup, the exposure formula, the dump-to-source gate and the `blockRemoved` dump.
  - Pins all four Integrated.214 receipts, ZIPs and shared locks.
  - Checks that the destination is free in each lock, archive and candidate plan, and in the named Integrated.215 additions and the fission hold.
  - Runs `require_baseline` and `overlay_files`, and composes the base 214 plan plus this component in memory, comparing the client and server bytes.
  - Writes `testing/claude-lead216-mp03-radiation/verification.json`.
- `proposed-plan.json`: component `mekanism-radiation-reach-hold`, requires `mekanism` 10.7.19, no `depends_on`, one overlay (side both) with `sha256` and `upstream_sha256`, preview.20 parent.

## Verified and unverified

Verified (static, `STATIC_VERIFICATION_PASSED`): everything listed under `verify.py` above. No Minecraft launch.

Unverified at runtime:
- actual exposure cut-off at 16 blocks
- whether sources saved under the old radius are re-tracked with the new range when the world loads (`deserializeNBT` → `addNew` is expected but not exercised)
- client and server config sync
- the claim-border residual within 16 blocks

## Rollback

Drop the component. The upstream radius of 5 returns at the next server start, and a world needs nothing else. Existing sources keep their magnitude and decay normally.
