# Railcraft World Spike ticket hold

CHUNK-04, CHUNK-05 and CHUNK-06. On dedicated servers, the three Railcraft World Spike variants keep their native blocks, cart and claims. The stationary spikes and cart cannot acquire out-of-budget remote residency.

Both stationary spikes request nine native chunk centers on placement. The moving spike requests the same center square under the minecart UUID. A radius-two ticket can put up to 40 neighboring chunks outside the nine centers into FULL status. The current halo budget is zero. These tickets use the stock non-forced-tick flag.

Only the stationary add branch and the moving cart's first add site are held. Stock placement, removal, ownership, rail movement and later ticket-release calls remain in use. The native Railcraft startup validator retires its own block and cart records through NeoForge before restoration. The project leaves other controllers and vanilla ticket state in their own partitions.

From the workspace root, run:

    python -B development/experiments/railcraft-world-spike-ticket-hold/build.py

The verifier checks the exact selected Railcraft and NeoForge artifacts, stock add and release call sites and detached saved ticket handling. Minecraft launch and runtime Mixin binding are pending.

For rollback, stop the server and remove this dedicated companion. Previously retired tickets do not return by themselves. Naturally load and reactivate the applicable spike after confirming the server's intended policy. Restore a complete stopped pre-change backup when the old ticket state must be recovered.
