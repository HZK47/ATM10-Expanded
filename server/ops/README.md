# ATM10 Expanded official server

The stable local folder is C:\ATM10-Expanded-Server. Versioned matching ZIPs and checksums are under packages. The deployed runtime, world, and operator controls are under runtime. The server binds to 127.0.0.1 with online account authentication and the whitelist enabled. Keep this operating folder outside Git.

## Start, check, and stop

Run PowerShell from C:\ATM10-Expanded-Server. Java 21 and Python 3.13 must be on PATH.

    .\ops\Start-Server.ps1
    python -B .\ops\server_host.py status --runtime .\runtime
    python -B .\ops\server_host.py stop --runtime .\runtime

Wait for READY before joining 127.0.0.1:25665. A stop request asks Minecraft to flush the world and shut down gracefully. Wait for STOPPED before maintenance. Do not start a second copy of the server.

## Whitelist and secret

Edit runtime\whitelist.txt while the server is running. Put one Minecraft Java Edition username per line. Lines beginning with # are comments. The host checks for changes every five seconds and submits Minecraft's native whitelist add or remove commands. The server owns runtime\whitelist.json. Use the text file for live changes and confirm the game accepts your account.

The separately provisioned OpenAI key lives in runtime\.env.local. Keep that file local. The host reads it for hourly review and reopens it at each review, so rotation does not need a server restart.

## Logs and hourly review

The managed console log and model reviews share runtime\server-log.sqlite3. The managed database normally retains INFO and higher messages. An ERROR or FATAL event after the server is ready opens a two-minute window for retaining DEBUG. NeoForge exposes DEBUG on the host pipe so the host can start recording incident detail without restarting Minecraft. Console output outside the window is filtered before it reaches the log database. The host removes managed rows based on their recorded timestamps after three hours. Garbage collection runs while the host runs and catches up when it restarts.

On each hour the optional Terra review sends aggregate error signatures and counts to the OpenAI Responses API. The review does not send raw messages, player chat, or world files. It does not run commands or modify server state. The three-hour retention covers the local managed database. Launcher or mod-specific diagnostics written directly by other software are outside this policy.

    python -B .\ops\server_host.py reviews --runtime .\runtime

## Upgrade in place after a rehearsal

1. Stop the official server cleanly. Verify a separate backup of its world, runtime configuration, exact release lock, whitelist, and local operations files. Keep the API secret in its approved local location and avoid bundling it in shared backups.
2. Install the new server package into a separate empty staging runtime. Copy the stopped world and relevant config into the staging runtime. Test startup, authenticated join, claims, quests, machines, dimensions, save, and restart on the copy.
3. After review, promote the staged release to the same official root. Preserve the canonical runtime path and local operator files including .env.local, whitelist.txt, whitelist.json, and server-log.sqlite3. Import the matching client release separately and keep the previous package and stopped world for rollback.
4. Roll back with the complete pre-upgrade world and matching runtime. A world saved by a new build may have a different data format. Treat compatibility as specific to a tested upgrade.
