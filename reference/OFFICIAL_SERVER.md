# Official local ATM10 Expanded server

The permanent server folder is C:\ATM10-Expanded-Server. Integrated.219.4 is the pinned initial build. It contains Base, Stellar, Mobility, and Skyfall. Keep the same folder and runtime paths when moving to later builds.

## Join from the same computer

Use 127.0.0.1:25665 with the Integrated.219.4 CurseForge client at C:\ATM10-Expanded-Server\packages\0.1.0-dev.integrated.219.4\ATM10-Expanded-Client.zip. Import it as a fresh profile. Once CurseForge finishes resolving the listed dependencies, open that profile's directory and apply the included supplement.

    $profile = '<folder opened from the Integrated.219.4 CurseForge profile>'
    python -B (Join-Path $profile 'atm10-expanded\pack_runtime.py') apply-client --root 'C:\ATM10-Expanded' --original 'C:\ATM10-Expanded\downloads\All-the-Mods-10-8.6.zip' --profile $profile

Use Java 21. Before joining, add your Java Edition username to C:\ATM10-Expanded-Server\runtime\whitelist.txt. Save one username per line. The local host applies changes with Minecraft's native whitelist commands while the server runs. The native whitelist JSON, provisioned API key file, and managed log database stay together under runtime. [Server operations](../server/ops/README.md)

## What passed

The exact pair passed archive CRC and SHA-256 checks, matching release locks, static dedicated dependency and Mixin namespace checks, and two disposable dedicated boots. Both boots reported ready and passed a loopback connection check. The first boot saved a fresh world and the second reopened, saved, and shut it down cleanly. The static quest check parsed 5,039 quests with matching client and server quest files. The matching CurseForge client and an authenticated player join still need a live check. [Evidence](audits/official-integrated-219-4.json)

The launch review fixed an exact Ponder dependency mismatch, a split Java package in the colony settlement adapter, Skyfall's incorrect glide selector, MixinExtras declarations for LaserIO and paid source withdrawal, and a paid-lamp tick hook that depended on an unavailable transformed local.

The server still logged content errors while loading successfully. Examples include Railways loot entries with missing registry items, an invalid Create Enchantment Industry custom print-cost entry, and an Almost Unified ore tag conflict. Treat Integrated.219.4 as a playable preview and carry these findings into the final integration work.

## Upgrade policy

Keep the official root, key, whitelist, and log paths stable. Before promoting a later build, stop the server, verify a separate backup, and rehearse the upgrade on a copy of the stopped world. Compare the exact client and server locks before switching. Migration to the future final build remains open until tested against that build. [Recovery procedure](../server/ops/README.md#upgrade-in-place-after-a-rehearsal)
