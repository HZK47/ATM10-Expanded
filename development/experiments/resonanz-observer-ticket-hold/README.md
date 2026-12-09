# Resonanz Observer ticket hold

CHUNK-05 and CHUNK-06. The dedicated-server companion suspends the Immersive Engineering Resonanz Observer's artificial chunk tickets under the current private server budget. The default observer selects 16 entity-ticking chunks and adds 48 loaded or ticking neighbors. The Integrated.201 paid Stabilizer coordinator permits 9 additional entity-ticking chunks and has zero halo allowance. Even an isolated single native Observer request produces 24 halo cells. The Observer therefore stays inactive on this profile. Standard player activity and the paid Stabilizer's authorized activity continue normally.

The Observer uses the native disabled branch before any paper or FE is spent. On a positive running timer that branch clears its countdown, releases its native footprint and synchronizes rendering. On restart, NeoForge's exact Observer ticket validation callback removes the Observer's saved block-owned records before any region tickets are reinstated. It never loads the master to validate a ticket. This also covers old saved coordinates from another Observer radius. Claims, native administrative force-loads, player travel, external controllers and the Observer's inventory are outside both hooks.

The companion targets Minecraft 1.21.1, NeoForge 21.1.266 and Immersive Engineering 12.4.2-194 in all four Integrated.201 profiles. It changes no publisher JAR, world generation, recipe or config and adds no commands, custom tickets or saved fields.

Run from the workspace root:

    python -B development/experiments/resonanz-observer-ticket-hold/build.py

The builder verifies all four paired archive digests and provider selections, inspects the exact native gate and restart callback ordering, compiles Java 21, and runs detached saved-ticket tests on the native NeoForge classes. The output and receipt are under `testing/resonanz-observer-ticket-hold-build/`. An existing output must reproduce byte for byte. The detached fixture does not run a Minecraft server or client. Live loader binding, a real Observer's disable and a real save/restart still require gameplay verification.

For rollback, stop the server and remove only this companion. Previously retired tickets remain absent. After restoring native eligibility, naturally load the formed Observer with its normal paper, power and redstone conditions to let IE acquire new tickets. Restore a pre-change backup only if intentionally reverting the wider world to that checkpoint.
