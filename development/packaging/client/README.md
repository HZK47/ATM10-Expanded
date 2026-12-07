# ATM10 Expanded client installation

Import the release ZIP as a new CurseForge profile. Wait for the app to install its pinned files and close the profile before its first Minecraft launch. The profile contains this directory under `atm10-expanded/`.

Use Python 3.13 to run pack_runtime.py apply-client --original <original-client-zip> --profile <new-profile-path>. Run it before the first game launch. If Python is outside PATH, use the full path to python.exe. This step verifies the original ZIP, brings its overrides into the profile and installs pinned supplements from their official publishers. Use an empty profile for this first installation. If the script reports a conflict, preserve the existing profile and create a new one for this pack.

Open the profile using Java 21. Choose Low by starting with six render chunks, minimal particles and shaders off. Standard can start with eight chunks and reduced particles. High can start with twelve chunks and optional shaders if supported by the client. These are suggested graphics settings. The gameplay dependencies are identical across profiles.

See `release-lock.json` for the exact dependencies. The official ATM10 file is available on [CurseForge](https://www.curseforge.com/minecraft/modpacks/all-the-mods-10/files/9620701).
