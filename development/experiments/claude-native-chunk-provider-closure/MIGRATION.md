# Stopped-world migration and rollback guide

This guide covers the native chunk-provider closure components. Codex owns installed configurations, worlds and shared plans, so it performs every step below. Run them only on a stopped server. Make a backup of the world first with the project's backup tooling. Never delete or overwrite an existing backup.

Each component can be selected on its own. Install and roll back only the components you selected.

## 0. Before installing

1. Stop the server. Confirm the Java process has exited.
2. Take a world backup and run `check_backup_snapshot.py` on it.
3. Record the current saved tickets as a reference:
   - Run `/forceload query` in each dimension on the last running session, if available.
   - Keep a copy of `world/data/chunks.dat` and of each dimension's `DIM*/data/chunks.dat`. NeoForge saves its controller tickets in the same `chunks` saved data.
4. Confirm the server package is one of the four exact Integrated.209 pairs, or a successor that keeps the same provider pins. Each `build.py` checks the provider pins.

## 1. Mixin adapters

The Mixin adapters are AE2, Compact Machines, Steve's Carts, PneumaticCraft, Ars Additions and the Goety block loaders.

Install:
1. Copy the verified JAR into `mods/` on the dedicated server only. Clients do not need it.
2. Start the server once. Check the log for Mixin errors. Each adapter uses `require=1`, so a selector that no longer matches fails loudly at load.

Saved tickets at first start:

| Adapter | Who retires the saved tickets |
| --- | --- |
| AE2 | The adapter's validator retires every saved `ae2` block ticket before reinstatement. The anchors stay placed, load nothing, and draw no chunk power. |
| Compact Machines | The native `RoomUpgradeHelper` validator retires saved upgrade tickets. The ServerStarted replay is refused. |
| Steve's Carts and PneumaticCraft | The adapter registers the same controller id with a retire-all validator. Before this, saved tickets would have been reinstated forever. Steve's Carts also clears saved cart loader flags on the cart's next tick. |
| Ars Additions | The native validator still runs the old vanilla-flag migration. The adapter then retires the remaining partition. Running rituals finish on their next tick, and native `onEnd` releases their data. |
| Goety blocks | Saved `ChunkLoadData` positions get a transient 20-tick check at world load. Goety's `worldLoad` then drops them, because `shouldChunkLoad` is now false. |

Verify after the first start:
- `/forceload query` lists only administrative force loads.
- The log shows no reinstatement for the held controllers.
- Stop and start a second time, and confirm nothing returns.

Roll back:
1. Stop the server and remove the adapter JAR.
2. Expect no immediate return of tickets. Retired tickets are not restored. Native loading resumes only when players act again: re-insert or re-activate the loader, re-run the ritual, refuel the cart, or re-power the crystal.
3. For Steve's Carts and PneumaticCraft, removing the adapter also removes the startup validator. Tickets acquired after the rollback would again persist across restarts. That is native behavior.

## 2. Goety servant configuration (`config/goety/goety-mobs.toml`)

`MobsConfig` is a COMMON config, so the file lives in the instance `config/` folder, not in `world/serverconfig`.

Install:
1. With the server stopped, place the overlay at `config/goety/goety-mobs.toml`.
2. If the instance already has that file, edit only these keys under the sections shown, and leave the others in place:

   | Section | Keys |
   | --- | --- |
   | `[Servants]` | `stayingServantChunkLoad = false`, `guardingServantChunkLoad = false` |
   | `[Servants."Natural Servants"]` | `blackBeastChunkLoad = false` |
   | `[Servants."Illager Servants"]` | `illagerServantChunkLoadMark = false`, `illagerServantChunkLoadRaid = false` |

   Keep `followingServantChunkLoad = true`.
3. Start the server. NeoForge fills missing keys with defaults; this is unverified at runtime, so check the file after the first start.

Servant tickets are timed region tickets and are not saved, so there is nothing to migrate.

Roll back: stop the server, set the five keys back to `true` or delete the overlay file, then start.

## 3. MineColonies colony force-load (`minecolonies-server.toml`)

`ServerConfiguration` is a SERVER config. Its location depends on the world:

| World | Path |
| --- | --- |
| New worlds | `defaultconfigs/minecolonies-server.toml`, copied on world creation |
| Existing worlds | `world/serverconfig/minecolonies-server.toml`. `defaultconfigs` does not affect an existing world. |

Install on an existing world:
1. With the server stopped, open `world/serverconfig/minecolonies-server.toml`.
2. Under `[gameplay]`, set `forceloadcolony = false`. Leave `loadtime` unchanged.
3. Start the server.

Colony keep-loaded tickets are region tickets and are not saved, so a restart is already clean.

This changes colony residency. Codex must record the CITY-01 interplay in `reference/DECISIONS.md` before selecting this component.

Roll back: stop the server, set `forceloadcolony = true` or delete the key, then start.

## 4. Not changed by this lane

- The five Integrated.209 holds stay as they are: NaturesAura, AE Infinity Booster, Neo Vitae, RFTools Builder and Mahoutsukai.
- The paid Mekanism Stabilizer controller stack stays as it is.
- So do transient essential tickets: Ars Nouveau Planarium, Goety Pithos and SkullLord, and Sable physics.
- Goety Arca stays an open hold.
