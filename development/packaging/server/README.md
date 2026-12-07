# ATM10 Expanded Windows server

Extract this ZIP into the project workspace. Use Java 21 and Python 3.13. From Windows PowerShell in the package directory, run the commands below using your actual original ZIP and Java paths. If Python is outside PATH, invoke python.exe by its full path.

    python.exe pack_runtime.py install-server --original C:\ATM10-Expanded\downloads\ServerFiles-8.6.zip --java "<path to java.exe>" --accept-eula
    python.exe pack_runtime.py start-server --java "<path to java.exe>"

Add the EULA flag only after the authorized owner or legal guardian has accepted the applicable Minecraft EULA. The default runtime is C:\ATM10-Expanded\server\runtime. Use an empty directory for a new install. The installer uses your official archive, the bundled checksum-verified NeoForge installer, and pinned publisher sources.

Wait for the foreground console to report Done. Use list for the actual players, or run python.exe pack_runtime.py status from another terminal for a loopback and log check. Stop by entering save-all flush and then stop in the foreground console. Verify the save completed.

The server binds to loopback with authentication and whitelist enabled. The administrator can add actual authorized accounts with whitelist add <account>. Startup uses 4/8 GiB heap, six slots, view distance eight and simulation distance five.

After graceful shutdown, run python.exe pack_runtime.py backup to create a world backup under backups/ and verify level.dat. Restore a backup into a fresh isolated instance with the same lock and verify boot and save before restoring the active world. Supply --instance and --root if you installed to a different project path.

[Official ATM10 8.6 server file](https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/9620727)
