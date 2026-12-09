# Native chunk configuration holds

CHUNK-01, CHUNK-03 and CHUNK-05. These five configuration changes use the exact mod versions selected by all four Integrated.208 variants. They own only the configuration files below. The existing paid chunk controller and unrelated native ticket providers are outside this change.

| Provider and version | Native setting and placement | Effect |
| --- | --- | --- |
| Nature's Aura 41.10 | Shared config/naturesaura-common.toml, features.chunkLoader | Stops the aura loader tick and vanilla force flags. The mod's native condition hides the loader recipe. Other Aura machines keep their native settings. |
| AE Infinity Booster 2.1.2 | Shared config/aeinfinitybooster-common.toml, general.chunkLoadingEnabled | Blocks new Wireless Access Point flags and keeps its client tooltip accurate. Wireless range and dimension behavior use their existing paths. |
| Neo Vitae 1.1.53 | Dedicated config/neovitae-server.toml, sanguine_crafter.chunk_loading | Blocks Sanguine Crafter tickets and removes saved crafter tickets through native validation. A loaded crafter still runs its normal processing. |
| RFTools Builder 1.21-7.0.8 | Dedicated config/rftoolsbuilder-server.toml, builder.quarryChunkloads | Keeps the loaded-target path and suspends on an unavailable target. Exact bytecode uses removal-only ticket flags even in the default-enabled branch. |
| Mahoutsukai 1.21.1-v1.36.31 | Shared config/mahoutsukai-server.toml, familiar / summon familiar / FAMILIAR_CHUNKLOADS | Stops familiar region tickets. Loaded familiar AI, map, reporting and garden updates keep running. |

NeoForge 21.1.266 and FancyModLoader 4.0.45 read an existing world serverconfig file ahead of the root config file. They consult defaultconfigs only when the selected file is absent. The overlays therefore use root config paths. The package builder requires a shared overlay to replace upstream config. Mahoutsukai replaces only its familiar flag in the byte-identical upstream client and server file. AE Infinity Booster uses shared configuration because the client displays the same setting. Nature's Aura has a common spec and a recipe condition, so the shared pack uses the same setting on both sides.

## Archived packages

Use the project Python to rebuild from the workspace root.

    python -B development/experiments/chunk-native-config-integrated208/build.py

The builder checks both original archives, the four existing exact archive pairs and their release locks, the provider bytecode, all five config destinations, and the saved-world precedence fixture. It prepares proposed-plan.json and two deterministic overlay ZIPs under testing/chunk-native-config-integrated208-build. The plan is ready to select as native-chunk-loader-config-holds for a new package. The verification receipt records exact hashes and staged scope. No runtime tests have been run.

## Existing server migration

Before installing the hold, preserve each world's player, claim, machine, and ticket data in a backup. While the old config is still active, depower or remove every Nature's Aura Chunk Loader and remove the Dimension and Infinity Cards from each Wireless Access Point. The Nature's Aura tile can clear its recorded flags only with the feature enabled. An AE access point can clear a flag only while it still remembers adding it in that session. Review remaining vanilla flags in each dimension and remove only entries you can attribute to the old loaders. Existing operator flags may use the same vanilla record.

Stop the server normally before installing or editing config. Back up the stopped world and its effective config. On an existing server, merge only the five false values into the effective config files so any other settings survive. COMMON files read from the root config directory. For SERVER files, edit the existing world/serverconfig file if it exists and edit root config otherwise. A root override cannot replace an existing world override. For a new root file on an existing server, use the supplied package config and preserve any previously configured unrelated values.

From the workspace root, check the actual instance and existing world folder before starting the server.

    python -B development/experiments/chunk-native-config-integrated208/check_existing_world.py C:\ATM10-Expanded\server\runtime baseline-world

A nonzero result means the effective configuration needs attention or could not be read. The command reports the exact destination it checked and makes no changes. Verify the load boundary and ordinary loaded operation on a disposable server before updating the live server.

Neo Vitae retires saved crafter tickets and may drop its saved anchor record when the crafter ticks. Restore the previous config files and matching package while stopped for rollback. Re-enabling a hold allows providers to use their native rules again. Restore the matched stopped-world backup if an exact prior ticket state is required.
