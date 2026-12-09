# PneumaticCraft offline chunk-load grace (part B, proposed)

Requirements: CHUNK-05 (conservative offline policy), CHUNK-04.

## Native behavior (javap)

Pinned JAR: `pneumaticcraft-repressurized-8.2.24-mc1.21.1.jar` (`03fa2688…`). `DynamicChunkLoader` forces a **ticking** 3x3 area around each Drone or Programmable Controller that has the Chunkloader upgrade. It uses block or entity owners and `forceChunk(..., ticking=true)`. Loading stops when the owner is offline longer than `[drones] chunkload_offline_time`. ATM10 ships 300 s, and 0 means indefinite.

## Change

The overlay is a full copy of the upstream `config/pneumaticcraft-common.toml` (`a619019a…`, verified against `downloads/ServerFiles-8.6.zip`). It differs only in `chunkload_offline_time = 300`, which becomes `1`. `build.py` asserts that this is the only differing line.

## Evidence

- Implementation: verified as above.
- Runtime, **NOT RUN**: a drone stops loading about 1 s after its owner logs out.

## Open

Loading while the owner is online stays outside the paid Stabilizer budget, and no config switch exists for it. A further hold (for example, cancelling `DynamicChunkLoader.updateLoadedChunks` for upgrades) is a lead decision.

## Rollback

Restore the upstream file, or set the value back to 300.
