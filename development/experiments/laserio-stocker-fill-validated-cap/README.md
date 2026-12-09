# LaserIO Stocker Fill validated batch cap

This successor bounds committed source debits by both the native Fill batch and the remaining allowance for the physical Laser Node face and card slot. A malformed source that promises power after a zero or wrapped batch cannot cause a debit. A false larger preview against a positive batch cannot cause extraction beyond that batch. A malformed committed receipt still spends the physical slot for the tick.

Native Exact preflight checks each source preview independently. Several Inserter entries can resolve to one battery, so successful previews can overstate the combined available charge. Exact continues to refuse a known insufficient preview or a batch larger than the slot allowance. Native commit can still move a partial result, and a receiver may refuse power after it has been removed from the source. Only actual debits are counted in ordinary transfers. Forge Energy supplies no portable rollback for these paths.

The candidate modifies one helper class and the mod version. Both Mixins, native routing and the shared meter stay byte-identical to Claude's exact local 0.1.4 draft. Only one version of the shared mod belongs on both sides of a stopped profile. Exact 0.1.3 is the selected predecessor in Integrated.206 and the two audited Integrated.207 variants. Rollback uses the matching prior package. No saved data format changes.

Run from the workspace root.

```powershell
python -B development/experiments/laserio-stocker-fill-validated-cap/build.py
```

Outputs are under `testing/laserio-stocker-fill-validated-cap-build`. The detached fixture compares both exact artifacts against false previews and shared-source Exact behavior, then repeats the existing ingress, scheduled, Regulate and Fill checks against the successor. Live Mixin application and real transfers are separate acceptance work.
