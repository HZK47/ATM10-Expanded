# LaserIO Stocker Fill card budget

GRID-02 and GRID-04. A LaserIO Energy Card in Stocker mode fills its own storage from matching inserter sources on the same channel. Native Fill (`LaserNodeBE.findEnergyForStocker`) plans the batch as `min(card.extractAmt, target - stored)`. The card's stored rate is not clamped by the server's `MAX_FE_TICK`, and the planned batch never reached the shared physical card budget. A card tuned to 900 FE/t before the server lowered the maximum to 500 kept filling at 900 FE/t. Fill also ignored FE that the same slot had already moved through an external push, scheduled extraction or Stocker Regulate in the same tick.

This successor charges Fill to the existing allowance for the same Laser Node, face and slot. The lower of the card's selected rate and `MAX_FE_TICK` is the hard ceiling for each tick. Regulate and Fill can both run in one native `stockEnergy` call, and they share the same ceiling. Three hooks do this:

- A wrapper around the whole Fill method opens a plan only for a valid, active card. It refuses when the slot has no allowance left.
- The single native `Math.min` batch is capped at the remaining allowance. A non-positive batch, possible when a foreign tank reports negative or over-capacity stock and the native `target - stored` wraps, becomes zero. An Exact card keeps its whole-batch meaning: it refuses a batch larger than the allowance and never moves a smaller one.
- Each committed source debit (ordinal 1 of `IEnergyStorage.extractEnergy(IZ)I`) is capped at the remaining allowance and charged at the amount actually removed. A source that reports removing more than it was asked credits nothing to the Stocker and spends the slot.

Native source selection, channel matching, the exact integer thresholds from the earlier exact-percent change, the redstone and scheduling settings, the Exact preflight and the Stocker credit stay native. Previews spend nothing. If a foreign receiver accepts less than the debit after the source has paid, the shortfall is still lost natively rather than duplicated. Forge Energy offers no portable rollback.

    py -3.13 -B development/experiments/claude-wave-grid/laserio-stocker-fill-budget/build.py

The build checks all four Integrated.205 client and server pairs, LaserIO 1.9.11, NeoForge 21.1.266 and the selected 0.1.3 companion. It reconstructs the 0.1.3 Mixin byte for byte and pins the native Fill bytecode shape. It adds the Fill hooks and the `LaserStockerFill` helper, and confirms that only metadata, the shared Mixin and the helper change. It then runs the ingress, scheduled, Regulate and Fill fixtures with no Minecraft running. Output goes to `testing/claude-wave-grid/laserio-stocker-fill-budget/`.

Unverified: normal Mixin application, live Stocker transfers, persistence and multiplayer behavior. Minecraft was not launched.

Rollback: replace `atmx-laserio-energy-ingress-0.1.4.jar` with the packaged 0.1.3 jar (SHA-256 `7abc5d2c…3827f13`) on both sides of a stopped profile. All allowance state is transient, so no saved data changes.
