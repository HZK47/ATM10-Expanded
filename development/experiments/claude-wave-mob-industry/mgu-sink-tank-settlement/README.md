# MGU XP Sink Tank whole-lot settlement

XP-01 (T-XP-01). Mob Grinding Utils 1.1.10 `TileEntitySinkTank.captureDroppedXP` takes XP from a player standing on the Sink Tank. Each capture does three things:
1. fills one 20 mB lot of MGU XP fluid with EXECUTE
2. **discards the accepted amount**
3. always calls `addPlayerXP(player, -1)`

The only guard is `amount < capacity`, and the tank is an unvalidated `FluidTank(32000)`. As a result:
- If the tank holds another fluid (for example Ender IO XP Juice or raw CEI Experience piped in), the fill accepts 0 mB. The player still loses one point per capture until their XP reaches 0.
- If the tank is within 20 mB of capacity, the player pays a full point for a partial fill.

The companion quotes the lot with SIMULATE and executes it only when the whole 20 mB fits. It takes the point only after that whole lot is stored in the same capture. Otherwise the player and the tank stay unchanged. If a handler ever accepts less on EXECUTE than it quoted, the accepted part is drained back and no point is taken. Native sound, particles, cadence and the return value are unchanged. Other `addPlayerXP` amounts pass through.

The MGU Tap, Solidifier and Absorption Hopper keep their existing companions.

## Build

```powershell
py -3.13 -B development/experiments/claude-wave-mob-industry/mgu-sink-tank-settlement/build.py
```

The build:
- pins the Integrated.205 pair and lock, plus MGU 1.1.10+mc1.21.1 (`9781e7a5…`)
- verifies the native capture flow (one popped EXECUTE fill of 20 mB followed by `addPlayerXP(-1)`) and the unvalidated 32,000 mB tank
- requires that no packaged companion already targets the Sink Tank, checked on decompressed class bytes
- runs 9 detached assertions with genuine NeoForge `FluidTank` instances (Water stands in for MGU XP). They cover an empty tank, a tank holding another fluid (50 captures with zero loss), a partial lot, the exact last lot, a receiver that accepts less on EXECUTE than quoted, SIMULATE pass-through, and duplicated or stray debits.

The fixture-only vanilla assets JAR is pinned and is not packaged. Output goes to `testing/claude-wave-mob-industry/mgu-sink-tank-settlement/`. Artifact `atmx-mgu-sink-tank-settlement-0.1.0.jar`, SHA-256 `600cdf94ad4555176eddc9e4d747550df27453788acb430623217fc097255b1a` (reproduced twice).

## Verified and unverified

- **Verified offline:** bytecode, compilation and the detached deltas.
- **Unverified (Minecraft was not launched):** Mixin application and a real player standing on a mixed-fluid or nearly full Sink Tank.

## Rollback

Remove the JAR from a stopped server. The companion adds no saved data.
