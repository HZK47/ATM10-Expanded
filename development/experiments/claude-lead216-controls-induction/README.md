# CraftOS Mekanism induction matrix monitor (`computercraft-induction-status-monitor`)

COMP-01 (optional industrial control), companion to `claude-lead211-controls-create-stress` and `claude-lead216-controls-fission`. Lane notebook: `reference/coordination/claude-wave-205/lead216-controls-induction.md`.

## What it adds

- `atmx_induction_status <top|bottom|left|right|front|back|none> [low 1-95 %]` (default 20). It needs exactly one attached `inductionPort`. Once per second it reads `getEnergy`, `getStorageCap`, `getLastInput` and `getLastOutput` (all `long`, Mekanism joules; rates per tick), prints a line when the readout changes, and drives an optional redstone alarm on this computer.
- Alarm on below the low percentage of capacity (a reading exactly at it does not alarm), off at 5 points above. A missing method, error, negative, NaN, infinite or non-numeric value, zero capacity (an unformed matrix) or stored above capacity turns the alarm on. Ctrl+T drops it. Bad arguments or a wrong port count leave redstone untouched.
- Read-only: only the four getters are called; the fixture and a mutant that adds a setter check this.
- Delivery: OpenLoader pack `atmx_induction_status_monitor`, program `rom/programs/atmx_induction_status.lua`, Field Manual entry `Watch an Induction Matrix from CraftOS` (Operations). None of these paths or names exists in any 214 archive or in the fission monitor plan.

## Reproduce

`py -3.13 -B development/experiments/claude-lead216-controls-induction/verify.py`

Checks four Integrated.214 pairs (checksums, collisions, manual title, required components), pins of Mekanism 10.7.19.85, CC: Tweaked 1.120.2 and OpenLoader 21.1.5, the native getters by `javap` (`MatrixMultiblockData` synthetic getters on the client fields, peripheral name `inductionPort`), 10 cases in the exact Cobalt of CC 1.120.2, seven rejected mutants, and plan hashes. Report: `testing/claude-lead216-controls-induction/verify-report.json`.

## Unverified

No Minecraft launch. Runtime attachment, unformed-matrix behavior (assumed to hide or zero the methods), joule scale of live values, OpenLoader ROM visibility and Patchouli rendering remain T-COMP-01 acceptance. The default 20% threshold is untuned.

## Rollback

Remove the component from the plan and rebuild. No saved data.
