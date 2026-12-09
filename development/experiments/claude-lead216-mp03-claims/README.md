# Mekanism radiation claim boundary (atmxradiationclaims 0.1.0)

MP-03 (section 17.3: "Preserve actual protected land, even if an effect originates outside a claim") and MP-02. This component closes the claim-border residual left by `mekanism-radiation-reach-hold` (`../claude-lead216-mp03-radiation/`). That component cuts each Mekanism world source's reach from ±80 to ±16 blocks, but within 16 blocks a radioactive spill just outside a claim still doses people inside it. This server-only companion stops that.

The Nuclear Radiation part of this lane is a separate component in `nuclear-radiation/`; see its README.

## Native seam (Mekanism 10.7.19.85, SHA-256 `004dbc9f…4f43`)

`RadiationManager` reads world radiation at a position in exactly two places:
- `getRadiationLevel(Level, BlockPos)`; `getRadiationLevel(Entity)` delegates to it. This path feeds `PlayerExposure.updateEntityRadiation`, which is the dose.
- `getRadiationLevelAndMaxMagnitude(Entity)`, which feeds the client HUD and Geiger sync.

Both call `RadiationLevelData.getRadiationLevelAndMaxMagnitude(BlockPos)`. That method sums `magnitude / max(1, distSqr)` and takes the max magnitude over the iterator from `IndexedCuboidMap.find(pos)`, which returns the sources whose tracked cuboid holds the position.

## Change

- `RadiationManagerClaimMixin` wraps both read call sites with MixinExtras `@WrapOperation` (`require = 1`, `allow = 1`). It records the `ServerLevel` in a thread-local for the duration of the native call, then runs the native call unchanged.
- `RadiationLevelDataClaimMixin` wraps the single `IndexedCuboidMap.find` call in that sum. It passes the native iterator through `RadiationClaims.filter`.
- `RadiationClaims.filter` drops a source when `ClaimRule.excludes(sourceTeam, queriedTeam)` holds. That is the case when the queried position's chunk is claimed by an FTB team and the source's chunk is wilderness or belongs to a different team. Sources in the same chunk as the queried position are always kept. Readings in wilderness are untouched.
- Sources themselves are never removed, changed or decayed. The source still exists and still doses anyone in wilderness or in the source's own claim. The native exposure formula is unchanged.
- The filter reads loaded claim data only. It writes no blocks and loads no chunks.
- Administrator switch: the filter is active only while the FTB Chunks manager is loaded and `disable_protection` is false.

Coexistence: the existing `atmx-radiation-attenuation` companion also mixes into `RadiationManager`, but only into `radiate(LivingEntity, D)` and `PlayerExposure.updateEntityRadiation`. `build.py` checks that no other packaged JAR touches the wrapped reading.

Game effect: a team cannot irradiate another team's claim from outside it. Inside your own claim, your own sources still count in full. A side effect: a team that spills waste in wilderness right next to its own claim is shielded from that spill while inside the claim. The spill still irradiates the wilderness around it, and it still has to be avoided or waited out there. No resource or energy is created, and no source is deleted.

## Files

- `ClaimRule.java`: the plain rule.
- `RadiationClaims.java`: FTB lookup, thread-local and filtering iterator.
- `mixin/`: the two server mixins.
- `atmxradiationclaims.mixins.json`: server list only.
- `neoforge.mods.toml`: every dependency `side="SERVER"`.
- `fixture/ClaimRuleFixture.java`: 6 plain-JVM cases.
- `build.py`: copies the style of `claude-lead216-permissions-oritech-machines/build.py`. Run `py -3.13 -B development/experiments/claude-lead216-mp03-claims/build.py`. It:
  - pins the Integrated.215 server ZIP `0b5a7dc9…cbc6` and checks that its lock pins Mekanism, FTB Chunks 2101.1.24, FTB Teams 2101.1.12, FTB Library 2101.1.39 and Architectury;
  - pins the NeoForge 21.1.266, Minecraft, Sponge Mixin and MixinExtras 0.5.5 platform JARs;
  - scans every baseline and overlay JAR, including nested jars, for references to the target classes;
  - checks the native seams;
  - compiles offline and packages deterministically. A rebuild gives the same bytes; that was checked twice.
  - checks the compiled scope: no world writes, source edits, damage or chunk loads, and the mixins stay server-only;
  - runs the fixture (`PASS 6 ClaimRule cases`);
  - writes `testing/claude-lead216-mp03-claims/radiation-claims-0.1.0.json`.
- `proposed-plan.json`: component `mekanism-radiation-claims`. It requires `mekanism` 10.7.19, `ftbchunks` 2101.1.24, `ftbteams` 2101.1.12 and `ftblibrary` 2101.1.39, and has no `depends_on`. The compiled JAR is `testing/claude-lead216-mp03-claims/atmx-radiation-claims-0.1.0.jar`, side server, `31e0a884279af95d907264459b6b2e095f8f5d04ee674dea6d7f927534cdba23`. It is independent of, and complementary to, `mekanism-radiation-reach-hold`.

## Verified and unverified

Verified (static and offline):
- the seams, the compile, the reproducible bytes, the compiled scope and the fixture;
- an in-memory composition of the Integrated.215 plan with this component and `nuclear-radiation-reach-hold`, which gives a server-only addition with `client: false`.

Unverified (runtime):
- that Mixin applies both wrap points and `@Local(argsOnly)` resolves at load;
- the dose and Geiger reading inside a foreign claim next to a wilderness spill;
- the reading in wilderness and in the source's own claim;
- the cost on servers with many sources (one claim lookup per source per reading in a claimed chunk);
- the `disable_protection` switch;
- behavior on an integrated (single-player) server. The mixins are in the `server` list, as in the Oritech claim companions.

## Rollback

Remove the server JAR from stopped profiles. It adds no registry IDs, saved data or config, and radiation sources are untouched.
