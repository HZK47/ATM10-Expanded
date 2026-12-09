# Goety block chunk-load hold (part B, proposed)

Requirements: CHUNK-01, CHUNK-04 (no unbudgeted loaders), CHUNK-05, CHUNK-06.

## Problem (read from the pinned JAR with javap)

`goety-3.2.3.jar` (`aac7ab93f540d0c2994e90abdda9da71c652d110adae527bccfb7ea61142cb79`). These block entities implement `IChunkLoader` and call `chunkLoadBlock()` from their tick. The method:
- adds a `goety:block` region ticket (vanilla, 20-tick lifespan, renewed while `shouldChunkLoad()` is true);
- uses radius `selfLoadRadius()`, which is 5 by default (level 28: about 7x7 entity-ticking, 9x9 block-ticking, 11x11 border), or 9 for the Ominous Idol (about 15x15 entity-ticking);
- records the position in the saved `ChunkLoadData`.

`ModEvents.worldLoad` replays every saved position on level load, so these loaders survive restarts. No config gates them.

| Block entity | Native `shouldChunkLoad()` | Held |
| --- | --- | --- |
| ArcaBlockEntity | always `true` | yes |
| ResonanceCrystalBlockEntity | while `POWERED` (redstone) | yes |
| NightBeaconBlockEntity | active and beam sections present | yes |
| OminousIdolBlockEntity | tracked UUID list non-empty (radius 9) | yes |
| PithosBlockEntity | while `TRIGGERED` (structure trap) | no (bounded, structure-bound) |

## Change

A server-only Mixin injects at the HEAD of `shouldChunkLoad()Z` in the four targets and returns `false`. Goety's own false branch in `chunkLoadBlock()` then removes the ticket and the `ChunkLoadData` position. The world-load replay calls `shouldChunkLoad()`, removes its 20-tick bootstrap ticket and drops positions saved before installation. No other block behavior is changed.

## Exact inputs

- Source: `GoetyBlockChunkLoadHoldMixin.java`, `atmxgoetyblockhold.mixins.json`, `neoforge.mods.toml`.
- Build: `../build.py`.
- Output: `testing/claude-native-chunk-provider-closure-b/atmx-goety-block-chunk-load-hold-0.1.0.jar`, `d89274b5ed746287188e8fb586ca094491be1647b7f5a3a737d1d3bd0ec381eb`.

## Evidence

Implementation, verified statically:
- Pins hold.
- The false branch removes both the ticket and the saved position.
- The replay re-checks `shouldChunkLoad`.
- `goety:block` is a 20-tick ticket.
- Each target declares `shouldChunkLoad` and calls `chunkLoadBlock`.
- The JAR compiles and the annotations were checked. The Pithos is excluded.
- A rebuild is byte-identical.

Runtime, **NOT RUN**:
- With the block placed and the player away, the chunk unloads.
- Restart drains a pre-existing `ChunkLoadData` position.
- **Gameplay check needed:** Arca soul-energy access, Night Beacon and Ominous Idol still behave correctly while their chunk is naturally loaded, and remote use of the Arca's soul energy does not depend on its chunk being loaded. This is unverified.

## Rollback

Remove the JAR. Goety re-registers positions on the next tick of each block entity in a loaded chunk. No project data is written.
