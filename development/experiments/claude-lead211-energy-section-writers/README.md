# ENERGY-03: unobserved section writers in the exact package (Claude lead211, proposed)

Requirements: **ENERGY-03** (§6.3: "Inspect explosions, block edits, moving contraptions, world edits, schematics, rollback… Prevent stale metadata from keeping destroyed structures online"), with CHUNK-06 and T-ENERGY-02 as context.

## Gap closed

The Stellar owner console (0.2.72, `ff3a7dcf…`, packaged in Integrated.211-stellar.1) invalidates surveyed ring sectors from four native hooks:
- `LevelChunk.setBlockState`;
- `PalettedContainer.getAndSet(int, T)`;
- `PalettedContainer.set(int, T)`;
- `PalettedContainer.read(FriendlyByteBuf)`.

Its mutation-audit README leaves one boundary unverified: a mod that swaps a section or storage reference without a bound setter. This component turns that statement into exact-package evidence, and holds the one real bypass it found.

## 1. Audit (`build.py`)

`build.py` pins the 211-stellar server ZIP (`c5131fdd…`), the client ZIP (`d97bc121…`) and `release-lock.json` (`3dc382d8…`). It resolves all **788 locked server JARs** at their lock SHA-256 from:
- the package overlay;
- `downloads/candidates`;
- `downloads/ServerFiles-8.6/mods`;
- `development/experiments/assembly-control/artifacts` (OC2 and markdown_manual).

It parses every class (**180,390**, nested Jar-in-Jar included) and flags:
- writes to `LevelChunkSection.states`, `PalettedContainer.data`, `ChunkAccess.sections` or `LevelChunk.sections`, including Mixin `@Shadow` writes matched by name and type;
- construction of `LevelChunkSection` or `LevelChunk`;
- Mixins whose declared `@Mixin` targets are those classes;
- reflection near chunk storage;
- region-file writes.

Each candidate class is then confirmed with javap (putfield, aastore, injector kinds, declared targets).

Each site gets one of:
- an explicit rule, for Mixins whose declared targets exclude storage classes or that only `@Inject`;
- a per-class review in `reviewed.json`, with its rationale;
- `UNREVIEWED`, which makes the run exit 1.

Output, frozen: `testing/claude-lead211-energy/section-writer-audit.json`.

Results: see `section-writer-audit.json` `counts`.
- Virtual, preview, client and copy-only levels (Create/Ponder, IE fakeworld, BlockUI, GuideME, Gander, JourneyMap, Astral Sorcery, SecurityCraft camera) never touch a live `ServerLevel` chunk.
- Create `BlockHelper.placeRailWithoutUpdate` creates a section only when it is `null`.
- ModernFix imposter chunks share the live section array, the same objects with the same bound palettes.
- FerriteCore overwrites only `acquire`/`release`.
- ModernFix compact storage only `@Inject`s into `read`, and the observer's HEAD hook still fires.
- connectivity redirects only the client packet path.

**One true bypass:** NuclearCraft.

## 2. Hold: `fission-void-observer`

NuclearCraft 1.3.14 `PrimedFissionBombEntity.voidSection(level, chunkX, sectionY, chunkZ)`:
- In protected chunks it clears cell by cell. That path is observed.
- In other chunks it replaces the loaded section wholesale: `new LevelChunkSection(biomes)` is stored with `aastore` straight into `LevelChunk.getSections()`. No hook fires, so a surveyed Stellar sector inside a crater would stay valid while its chunk remained loaded. That is the "stale metadata keeps a destroyed structure online" case.

The server-only Mixin injects at the single `NEW LevelChunkSection` in `voidSection` (`require=1, allow=1`). Just before the swap, it clears each non-air cell of the section about to be discarded through the native `LevelChunkSection.setBlockState(x, y, z, AIR, false)`. `build.py` proves from the pinned patched NeoForge server JAR that this path is `getAndSetUnchecked` → `getAndSet(int, T)`, which is the observer's HEAD hook.

The world result is unchanged, because NuclearCraft drops the old section object immediately. The hold does not depend on the Stellar console: without a bound observer, the writes touch only the discarded object.

| Output | SHA-256 |
| --- | --- |
| `testing/claude-lead211-energy/atmx-nc-fission-void-observer-0.1.0.jar` (mod `atmxncvoidobserver`, server only) | `9c35986f3158a5a7c8a9ce6f230187d178e39345da1f2056bb500a04a638cb3e` |

The JAR was reproduced byte for byte in separate runs. Its inputs:
- NuclearCraft `d8ba2eb6…`;
- NeoForge 21.1.266 server `1e2d1236…` and universal `5bea2a49…`;
- Minecraft srg `26ca9c40…` and extra `24a5d2d1…`;
- sponge-mixin `921a2ca0…`.

The component's `proposed-plan.json` uses parent `0.1.0-preview.20` and declares `depends_on: ["native-fusion"]`, which publishes NuclearCraft.

## Evidence split

Implementation, verified statically:
- every pin;
- the bytecode proofs of the observed setter chain and of the single wholesale replacement;
- an offline compile with the compiled annotations checked (`NEW` target, `allow=1`, `require=1`, setter call);
- the full-package audit with no unreviewed site, and a frozen rerun.

Runtime, **NOT RUN** (no Minecraft):
- Mixin application.
- A fission bomb over a surveyed loaded sector marks it invalidated, and `/atmxstellar status` reports it.
- Crater appearance and performance are unchanged. The extra cost is at most 4,096 reads and setter calls per voided non-empty section.

## Limits

This is static analysis. It shows which installed code can replace or bypass observed storage, not runtime reachability. JNI, `Unsafe` or other non-reflective tricks outside the matched names are not modeled. Offline region edits, external restores and rollback are still covered only by the load-time fingerprint audit, as documented in the mutation-audit README. The other NuclearCraft `aastore`s in the class are local arrays in the same blast routine, and the hold covers the only section store.

## Rebuild

```powershell
py -3.13 -B development/experiments/claude-lead211-energy-section-writers/build.py
```

Run from `development/tools`. It takes about 4 minutes. `--refresh` is needed only after a reviewed change to the frozen audit.

## Rollback

Remove `atmx-nc-fission-void-observer-0.1.0.jar`. No saved data, configs or tickets are involved. The audit is evidence only.
