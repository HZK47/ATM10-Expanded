# CraftOS Create stress monitor (`computercraft-create-stress-monitor`)

COMP-01 (optional industrial control). Lane notebook: `reference/coordination/claude-wave-205/lead211-controls.md`.

## Gap closed

The Assembly side already has an OC2 example, `assembly-control/examples/create-stress-warning.tis`, but no CraftOS path watched a Create kinetic network. Create 6.0.10 ships native ComputerCraft peripherals for its Stressometer and Speedometer. This component adds only data: one CraftOS program and one Field Manual entry. It adds no mod, Mixin, recipe, registry entry or saved data.

## What it adds

- `atmx_create_stress <top|bottom|left|right|front|back|none> [warn 50-100]` (default 90). It needs exactly one attached `Create_Stressometer`, and at most one `Create_Speedometer`. Once per second it reads `getStress`, `getStressCapacity` and `getSpeed`, prints a line when the readout changes, and drives an optional redstone alarm on this computer. The alarm turns on at the warn level and off at 5 points below. A zero capacity with stress counts as 100%, and an idle network counts as 0%.
- Safe by construction: the program calls only the read functions. An unreadable, detached, negative, NaN or infinite reading turns the alarm on. Ctrl+T drops the alarm. Bad arguments or a wrong number of gauges leave redstone untouched.
- Field Manual entry `Watch Create Stress from CraftOS` (Operations).
- Delivery uses OpenLoader pack `atmx_create_stress_monitor`, exposed as `rom/programs/atmx_create_stress.lua`, the same mechanism as `computercraft-maintenance`.

Authority: Create's peripherals are the native access path, so the program does not use grants or claims. Limits are a one-second poll and a read-only pair of gauges.

## Reproduce

```
py -3.13 -B development/experiments/claude-lead211-controls-create-stress/verify.py
```

Checks, against all four Integrated.211 pairs (base, mobility.1, skyfall.1, stellar.1): archive checksums, no overlay path or program-name collision in the server or client archive, no manual title clash, Operations category present, `computercraft-provider-selection` and `field-manual` selected; Create 6.0.10, CC: Tweaked 1.120.2 and OpenLoader 21.1.5 SHA-256 pins; the Create peripheral contract by `javap` (type names `Create_Stressometer` and `Create_Speedometer`, exactly `getStress`, `getStressCapacity` and `getSpeed` as `@LuaFunction`); 12 program cases in the exact Cobalt 0.9.9 interpreter embedded in CC 1.120.2; two mutants (alarm off on unreadable gauge, alarm left on after terminate) that the fixture must reject; plan overlay hashes. Output: `testing/claude-lead211-controls/verify-report.json`.

## Unverified

No Minecraft launch. Whether Create's peripheral attaches to a real computer, rom program visibility through OpenLoader in game, Patchouli rendering of the entry, and wired-modem naming remain runtime acceptance (T-COMP-01). The 1.113.1 CC jar in the parent is retired by `computercraft-provider-selection`.

## Rollback

Remove the component from the plan and rebuild. No saved data.
