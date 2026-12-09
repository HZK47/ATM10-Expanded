# Stellar coolant step refusal recovery (lane `stellar`)

ENERGY-02 and ENERGY-03. This lane proposes Stellar owner console **0.2.72**, built on the 0.2.71 console that ships in Integrated.205-stellar.1. It fixes two custody defects in the adjacent coolant staging step. The design, commands, hold and journal format of 0.2.71 are unchanged.

## Defects in 0.2.71

The [coolant recovery](../stellar-coolant-checkpoint-integration/README.md) command moves plain water from an adjacent donor into the Tiny coolant input hatch in journaled steps. `StellarCoolantAdjacencyRecovery.completePreTransfer` writes the in-flight hatch marker and then calls `StellarCoolantHold.executeStep`.

1. **A refused step seals the hatch permanently.** `executeStep` can refuse before any water moves: bounds, a live balance change, or a diverged simulated drain or fill. The hatch still carries the new in-flight marker at its old balance. `reconcileState` matches neither the pre-step frame nor the post-step frame, so it records `torn_or_unverified_in_flight_balances` and suspends. The held hatch blocks the cycle's coolant payment until a coordinated world backup is restored, although no water moved.
2. **Drained water is destroyed when the hatch accepts less.** `executeStep` drains the donor and then fills the hatch. If the executed fill accepts less than the drained amount, the method throws and the difference is lost. The fault has no known in-game trigger, because the simulated fill in the same tick accepted the full amount. It still breaks conservation, and the requirement asks for a safe recovery path.

The detached fixture reproduces both defects on the exact packaged classes (see Verification).

## Change

- `StellarCoolantHold.StepRefused` (new `IOException` subtype) means both native balances are exactly at their pre-step values.
- `executeStep` throws `StepRefused` for every refusal before the executed drain. After a short drain or fill, it returns the water the hatch did not accept to the same donor through its native capability. It reports `StepRefused` only if both balances then read exactly pre-step. Otherwise it reports the ordinary failure, which suspends at reconciliation exactly as before. The hold still refuses drains from the hatch, so water the hatch accepted stays in it.
- `restorePriorStage` puts back the verified prior hatch marker. For a first step it removes the marker and the hold.
- `completePreTransfer` catches only `StepRefused`, restores the prior marker in the same tick, and tells the owner to run `reconcile`. The next readback sees the exact pre-step frame. `reconcileState` returns `RETIRED_UNSAVED_FIRST_STEP` or `ROLLED_BACK_UNSAVED_STEP`, and the existing code retires or rolls back the journal.

The change makes no edits to Mixins, Mixin configs, commands, saved-data keys, the journal format, chunk tickets or pricing. Changed runtime members are the two classes and their nested classes, plus the new `StellarCoolantHold$StepRefused`. Every 0.2.71 member descriptor of both classes is still present, so the five coolant Mixins and the journal link unchanged.

## Files

| Path | Role |
| --- | --- |
| `src/StellarCoolantHold.java`, `src/StellarCoolantAdjacencyRecovery.java` | Patched copies of the 0.2.71 sources. `verify.py` checks that the originals still match the 0.2.71 receipt hashes. |
| `proposed/stellar-coolant-step-refusal.patch` | The same change as a unified diff against `development/experiments/stellar-coolant-checkpoint-integration/`. The lead owns that shared source. `git apply --check` passes. |
| `fixture/CoolantStepRefusalFixture.java` | Detached proof. Runs in `original` and `patched` modes. |
| `verify.py` | Extracts the exact Integrated.205-stellar.1 providers, runs both modes and the packaged recovery fixture, and assembles 0.2.72. |

## Build and verification

```powershell
py -3.13 -B development/experiments/claude-wave-stellar/verify.py
```

Output goes only to `testing/claude-wave-stellar/`. The script checks the 205-stellar shared lock (`20f3cdb7…`), the packaged parent `atmx-stellar-owner-console-0.2.71.jar` (`e47bbd2f724158e042bcfbdd586bc633119b89dad4563c707cc6df7353bb4450`), and 11 providers identical to the 0.2.71 evidence. MMR `1.21.1-3.0.27` comes from `downloads/candidates`.

Observed on 2026-12-09:

| Case | 0.2.71 | 0.2.72 |
| --- | --- | --- |
| Two ordinary steps, hatch 0→20→50 and donor 70→50→20 | conserved | conserved |
| Stale donor balance | refused, balances unchanged | `StepRefused`, balances unchanged |
| Hatch accepts 0 of 20 mB, Mekanism-like `FluidTank` donor | hatch 0, donor 50 (**20 mB lost**) | `StepRefused`, hatch 0, donor 70 |
| Hatch accepts 0 of 20 mB, native MMR output-hatch donor | hatch 0, donor 50 (**20 mB lost**) | `StepRefused`, hatch 0, donor 70 |
| Hatch accepts 5 of 20 mB | hatch 5, donor 50 (**15 mB lost**) | torn failure, hatch 5, donor 65 (conserved) |
| Image after a refused first step | `SUSPENDED` | marker removed → `RETIRED_UNSAVED_FIRST_STEP` |
| Image after a refused later step | `SUSPENDED` | prior marker → `ROLLED_BACK_UNSAVED_STEP`, keeps the 20 mB checkpoint |
| Packaged `CoolantRecoveryFixture` against patched classes | – | PASS |

Two consecutive runs published the same artifact: `atmx-stellar-owner-console-0.2.72.jar`, SHA-256 `ff3a7dcf0ba69860df5adeb10a7b81b9379f396e3295aa8cf0c6c0793f018a03`. Receipt: `testing/claude-wave-stellar/verification.json`.

**Fixture limits.** Mixins are not applied outside Minecraft. `GuardedHatch` reproduces the `CoolantHybridTankCustodyMixin` fill guard on the hatch's native slot. The faults are injected, because no in-game trigger is known. `completePreTransfer` itself needs a live `ServerLevel` and is not run. The fixture runs its parts: `executeStep`, `restorePriorStage` and `reconcileState`, on the same saved-region shape as the packaged fixture. Mixin application, a live refusal followed by `reconcile`, and restart remain unverified.

## Rollback

Select 0.2.71 again with the same world and Stellar records. 0.2.72 writes no new keys or files. A journal retired or rolled back under 0.2.72 is an ordinary 0.2.71 state.
