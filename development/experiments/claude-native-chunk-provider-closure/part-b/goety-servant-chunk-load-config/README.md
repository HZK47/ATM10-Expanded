# Goety stationary-servant chunk-load config (part B, proposed)

Requirements: CHUNK-01, CHUNK-04, CHUNK-05.

## Native behavior (javap, `goety-3.2.3.jar` `aac7ab93…`)

`IServant.shouldChunkLoad()` requires `getTrueOwner() instanceof Player`, so the owner must be loaded. It then returns the config value for the servant's mode. `IChunkLoader.chunkLoad()` adds a `goety:servant` region ticket: vanilla, 40-tick lifespan, not saved, radius 5, which gives about 7x7 entity-ticking around **each** servant. A staying or guarding servant is a stationary remote loader with no budget, multiplied by the servant count, for as long as its owner is online.

## Change (config, preferred over Java)

`config/goety/goety-mobs.toml` is a COMMON config registered by `Goety` as `goety/goety-mobs.toml`. Upstream ATM10 does not ship it, because Goety is a project-added mod. The overlay sets only:

```toml
[Servants]
	stayingServantChunkLoad = false   # native default true
	guardingServantChunkLoad = false  # native default true
```

These keys were kept native, with rationale:
- `followingServantChunkLoad`: the servant travels with the owner.
- `[Natural Servants] blackBeastChunkLoad`, `[Illager Servants] illagerServantChunkLoadMark`, `illagerServantChunkLoadRaid`: transient hunts and raids while the owner is online.

## Why the overlay is partial (coordinator review, 2026-12-09)

The review asked for a full copy of the shipped upstream file. **No such file exists.** `build.py` asserts its absence in:
- `ServerFiles-8.6.zip` (`394e4b38…`) and `All-the-Mods-10-8.6.zip` (`752d966c…`): no Goety config at all, because Goety is a project-added mod;
- all four Integrated.210 server and client packages;
- every 210 lock's `overlay_sha256`, `server_overlay_sha256` and `upstream_config_replacements`.

No disposable instance has ever generated the file either. The values the pack runs with today are therefore Goety 3.2.3's compiled defaults. When NeoForge fills the missing keys of this partial file, it fills them with exactly those defaults. The risk raised in review, defaults differing from ATM10's shipped values, cannot occur for this file.

A full file could only be produced by booting Goety, which the live testing hold forbids, or by hand-transcribing about 300 keys from bytecode. Transcription would add exactly the risk of drifting from native values. **Follow-up:** at the next permitted disposable boot, take the Goety-generated `config/goety/goety-mobs.toml`, change only the two keys, pin its SHA-256 in `build.py`, and switch the plan entry to `upstream_sha256`.

## Exact inputs

- Overlay sha256: see `verification.json` (`config_overlays_sha256`).
- The key paths and defaults were derived from `MobsConfig` bytecode, and `build.py` checks them.

## Evidence

- Implementation: the keys exist with default `true`, and the file name was verified in bytecode. The overlay parses and contains exactly these two keys.
- Runtime, **NOT RUN**:
  - NeoForge must correct the partial COMMON file and keep both `false` values. The same open item exists in `claude-wave-chunks`.
  - A staying servant must not keep its area loaded after the owner walks away.

## Rollback

Delete `config/goety/goety-mobs.toml`, or set both keys to `true`. No saved data changes.
