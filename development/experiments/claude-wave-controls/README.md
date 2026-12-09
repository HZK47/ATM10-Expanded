# CraftOS machine control (`atmx_machine`)

COMP-01. This optional server-only companion lets a player read one Mekanism processing machine or factory from a stationary CC: Tweaked computer and change its native redstone control mode. It is the same setting as the machine GUI's redstone button. One small Lua API covers every Mekanism recipe machine and factory. Before this, each CraftOS adapter covered a single block type. Mekanism's own computer peripheral refuses mutating calls on machines that are not Public, so private machines had no computer control path.

## Operate

1. Place a stationary Computer (normal or advanced, not command) with its back against the machine. Keep both blocks loaded and inside your FTB team's claim.
2. Stand within six blocks in Survival and run `/atmxmachine arm <computer x y z>` in chat.
3. Open that computer's terminal and keep it open while programs run.

| CraftOS command | Effect |
| --- | --- |
| `atmx_machine_watch [1-50]` | Prints readings, one per second. |
| `atmx_machine_mode <disabled\|high\|low\|pulse>` | Sets the native redstone mode once and prints the result. |
| `atmx_machine_guard <hold_below%> <release_at%> [checks 1-25]` | Holds the machine while its own energy buffer is low and releases it once the buffer recovers. On exit, including Ctrl+T, it restores the starting mode. |
| `help atmx_machine` | Shows the API reference in the CraftOS help system. |

`/atmxmachine stop` ends the grant. A grant expires after 60 seconds. It allows 60 calls, at most one per second, and up to 8 of them may change the mode.

## Stable interface (version 0.1.0)

- `atmx_machine.read()` returns a table with these fields:
  - `block`: the registry ID string.
  - `redstone_mode`: one of `disabled`, `high`, `low` or `pulse`.
  - `redstone_modes`: the list of modes the machine supports.
  - `powered`, `can_function` and `active`: booleans taken from the native machine.
  - `energy_j` and `energy_capacity_j`: exact decimal strings. This is the Matrix observer's convention, because CraftOS converts Java longs to doubles.
  - `grant_ticks_left`, `grant_operations_left` and `grant_mode_changes_left`: what remains of the current grant.
- `atmx_machine.setRedstoneMode(mode)` validates the mode against the live machine, applies it through native `TileEntityMekanism.setControlType`, confirms it, and returns the same table. If the requested mode is already set, the call costs one operation but no mode change.
- Errors are raised as Lua errors with a short message. The guest programs catch them with `pcall` and print `HOLD <message>`.
- The `atmx.machine` module, loaded with `require("atmx.machine")` from `rom/modules/main`, validates every field before a program uses it.

## Authority and safety

Every call runs on the server thread and closes the grant unless all of the following still hold:

- The computer's level, position and main-thread monitor match the grant.
- The arming player is online, authenticated, connected, alive, in Survival, not a fake player, and holds this exact computer's terminal menu.
- A fresh lookup returns the identical computer block entity and server computer, and the identical machine block entity at the computer's back face.
- Both chunks are already resident. The lookup uses `ChunkMap.getChunkToSend` and never loads a chunk or adds a ticket.
- Both chunks are claimed by the player's team with the same claim times. The player has FTB block-edit permission and may edit and interact at both positions.
- The player passes Mekanism's native `IBlockSecurityUtils.canAccess`, the check the machine runs before opening its GUI.

A changed, broken or replaced block produces a new block entity object, so stale handles fail. Unsupported values are rejected before any quota is spent. Only `TileEntityRecipeMachine` and `TileEntityFactory` blocks in the `mekanism` namespace qualify. Chunk loaders, teleporters, miners, pumps, storage, QIO and multiblocks are excluded. The companion has no Mixins, items, saved data or network access. The only persistent effect is the machine's own `control_type`, which Mekanism saves through `markForSave`. Ordinary GUI, redstone and Mekanism peripheral behavior is unchanged.

## Build and verify

```powershell
py -3.13 -B development/experiments/claude-wave-controls/build.py
```

The build verifies the following, then compiles and packages the JAR deterministically:

- javac 21.0.13.1 and all 16 pinned compile inputs.
- All four exact Integrated.205 pairs (standard, mobility, skyfall and stellar). Each must select CC: Tweaked 1.120.2 with 1.113.1 retired, plus the pinned Mekanism and FTB providers, with no competing module, overlay or companion-JAR ROM path.
- The native bytecode: the mode setter marks for save, `control_type` is saved and loaded, the security API exists, both machine families exist, the computer facing API exists, the API factory exists, the data-pack ROM mount and module path are present, and the chunk lookup does not load chunks.
- The compiled authority order: authorize, then validate, then spend, then make exactly one native change.

It then runs `fixtures/BudgetFixture.java` (32 quota cases, including tick wrap) and `fixtures/programs_fixture.lua` (16 cases of the packaged CraftOS programs in the exact embedded Cobalt 0.9.9) against the packaged bytes. Output: `testing/claude-wave-controls/atmx-machine-control-0.1.0.jar` and its audit JSON.

Not yet verified: loading in NeoForge, API registration in a live computer, ROM visibility, live permission cases, chunk unload during a grant, and server restart. Minecraft and CraftOS were not launched.

## Install and roll back

The proposed composition is in `proposed-plan.json`: the server JAR plus the Field Manual entry `machine_control.json` in the existing Operations category. The lead owns real package plans. To roll back, set each touched machine's preferred mode in its GUI, stop the server, remove `atmx-machine-control-0.1.0.jar` and the guide entry. No other world data remains.
