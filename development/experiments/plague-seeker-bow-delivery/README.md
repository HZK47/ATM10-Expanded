# Seeker Bow and Plague Bringer

COMBAT-05 adds one ranged specialization to the existing Seeker Bow. Obtain the native bow from a Twilight Forest Snow Queen or refit its Triple Bow alternative at a Smithing Table with an Ice Bomb and Alpha Yeti Fur. Apply Plague Bringer through its existing supported bow enchantment path. Draw the bow fully in the main hand and fire a regular arrow from inventory or the offhand ammunition slot. The first native accepted direct hit from that arrow can use the bow’s existing Plague Bringer enchantment once.

The server witnesses a real player’s release packet, counts at least 20 ticks of physical draw using the native bow predicate, and compares the actual ammo decrement with the single successful native spawn. The arrow keeps the original firing player session and exact fired enchantment rank. Unloaded arrows lose their eligibility, and reconnecting with the same account cannot transfer an old arrow’s eligibility. The game resolves hit eligibility, friendly fire, damage, homing, bow wear, projectile pickup, and Corail Tombstone’s effect and rank through their existing systems. Triple, Ice and Ender bows, short draws, offhand weapon releases, unpaid Infinity arrows, tipped or spectral arrows, fake players, and copied or indirect arrows retain their previous behavior.

## Rebuild

Run `python -B development/experiments/plague-seeker-bow-delivery/build.py` from `C:\ATM10-Expanded`.

The build pins all four Integrated.209 archive pairs, Minecraft 1.21.1, NeoForge 21.1.266, Twilight Forest 4.8.3345, Corail Tombstone 9.5.6 and ATM10 Expanded Plague Hit Eligibility 0.1.3. Outputs are under `testing/plague-seeker-bow-delivery-build`. The companion is shared so the same server-authoritative hooks cover dedicated and integrated single-player servers. Remove this companion to restore prior eligibility when no game instance is running. Its in-flight marker is transient and needs no save migration.

The detached checks execute the native draw predicate, native ItemStack accounting and selected one-use Plague scope. Bytecode checks bind the native release, debit, spawn and accepted-hit call sites and expected locals. Gameplay, mixin application under the full mod loader and representative dedicated and integrated PvP and modpack claim behavior still require runtime acceptance.
