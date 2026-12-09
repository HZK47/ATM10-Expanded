# CraftOS Mekanism fission status monitor (`computercraft-fission-status-monitor`)

COMP-01 (optional industrial control), companion to `claude-lead211-controls-create-stress`. Lane notebook: `reference/coordination/claude-wave-205/lead216-controls-fission.md`.

## Gap closed

The pack has fission quests and a meltdown hold, but no CraftOS path that watches a reactor. Mekanism Generators 10.7.19.85 ships native ComputerCraft methods on the Fission Reactor Logic Adapter and Port. This component adds only data: one CraftOS program and one Field Manual entry. No mod, Mixin, recipe, registry entry or saved data.

## What it adds

- `atmx_fission_status <top|bottom|left|right|front|back|none> [warn 400-1200 K]` (default 1000). It needs exactly one attached `fissionReactorLogicAdapter` or `fissionReactorPort` (a total of one). Once per second it reads `getTemperature`, `getDamagePercent` (0-100), `getCoolantFilledPercentage`, `getWasteFilledPercentage`, `getFuelFilledPercentage` (0-1), `getStatus` and `isForceDisabled`, prints a line when the readout changes, and drives an optional redstone alarm on this computer.
- Alarm on: temperature at or above the warn level (releases 50 K below), any damage (>= 1%, releases at 0), coolant below 25% (releases at 30%), waste at or above 80% (releases at 75%), or a force-disabled reactor. Fuel and status are display only.
- Fail-safe: a missing method, detached or unformed reactor, error, NaN, infinite or out-of-range value turns the alarm on. Ctrl+T drops it. Bad arguments or a wrong peripheral count leave redstone untouched.
- Read-only: the program calls only the seven getters. It never calls `scram`, `activate`, `setBurnRate` or any setter (the fixture and verify.py check this; the mutant that adds `scram` is rejected).
- Integrated.214 disables meltdowns (`fission-meltdown-hold`): an over-limit reactor force-disables itself instead of exploding. The alarm is therefore an operator warning, not containment. The Field Manual entry says so.
- Delivery: OpenLoader pack `atmx_fission_status_monitor`, program `rom/programs/atmx_fission_status.lua`, entry `Watch a Fission Reactor from CraftOS` (Operations). Same mechanism as the stress monitor; none of these paths or names exists in any 214 archive.

Authority: Mekanism's peripheral is the native access path, so no grants or claims.

## Reproduce

```
py -3.13 -B development/experiments/claude-lead216-controls-fission/verify.py
```

Checks, against all four Integrated.214 pairs: archive checksums (base pair pinned to the 214 receipt), no overlay path or name collision, no manual title clash, Operations category, `computercraft-provider-selection` and `field-manual` present; SHA-256 pins for MekanismGenerators, Mekanism, CC: Tweaked 1.120.2 and OpenLoader 21.1.5; the native contract by `javap` (annotation names for all seven reads, wrapper method lists, 0-100 damage scale, 1200 K damage threshold, peripheral names `fissionReactorLogicAdapter` and `fissionReactorPort`, and that `scram`, `activate` and `setBurnRate` exist and are therefore deliberately unused); 14 program cases in the exact Cobalt 0.9.9 inside CC 1.120.2; six mutants the fixture must reject; plan overlay hashes. Output: `testing/claude-lead216-controls-fission/verify-report.json`.

## Unverified

No Minecraft launch. Not verified at runtime: peripheral attachment to a real computer, that an unformed reactor really hides the multiblock methods (assumed from Mekanism's MULTIBLOCK restriction), percent-fill 0-1 scale from a live reactor (read from the wrapper contract, not observed), OpenLoader ROM visibility, Patchouli rendering, and whether 1000 K and the other thresholds suit real builds (T-COMP-01).

## Rollback

Remove the component from the plan and rebuild. No saved data.
