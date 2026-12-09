# Rail fluid dock custody and claimed booking (VEH-01)

Lane `machinery`, Claude wave 205. This is the dedicated-server companion `atmxrailfluidcustody` 0.1.0 for the exact Integrated.205 mobility server (`0.1.0-dev.integrated.205-mobility.1`, lock `35897888…bdf3`). It pins Minecraft 1.21.1, NeoForge 21.1.266, Create 6.0.10 (`ef87fe57…`), FTB Chunks 2101.1.24, FTB Teams 2101.1.12 and FTB Library 2101.1.39.

## The gap

The packaged `atmxrailitemcustody` 0.1.1 (rail-portable-item-custody plus rail-claimed-item-booking) fixed two problems for Create's **item** Portable Storage Interface:

1. A retained capability handler could keep reaching a train's cargo after the interface reconnected to another carrier.
2. A train could attach to a stationary interface inside someone's FTB claim with no consent.

Its README states that native **fluid** interfaces keep their own behavior. The exact Create 6.0.10 bytecode shows that `PortableFluidInterfaceBlockEntity.startTransferringTo` has the same defect. It stores a new `InterfaceFluidHandler` in `capability` and invalidates the capability before the parent records `connectedEntity`. Neither the handler nor `PortableStorageInterfaceMovement` checks claims. A tank train could therefore be drained or filled through any claimed stationary fluid interface it passes, and a pipe that cached the old handler kept reaching the previous train's tanks.

## Behavior

- **Custody, everywhere.** Every published fluid handler is a `LinkedFluidHandler` bound to the exact carrier entity that supplied it. Each call first checks five conditions. If any fails, the call reports zero tanks and moves no fluid.
  - This view is still the interface's published `capability`.
  - The carrier is still `connectedEntity`.
  - The block entity is live.
  - The call runs on the server thread.
  - The carrier is alive in the same level.
  Open calls go to Create's original handler, so native `isConnected` and `canTransfer` gates and `keepAlive` still apply. On the server, the capability invalidation moves to the end of `startTransferringTo`, after the carrier is recorded. The native fluid path sends no neighbor update, and none is added.
- **Unclaimed fluid docks** keep their native physical connection for any live train.
- **Claimed fluid docks** connect only to a train named in an owner booking:

  ```text
  /atmxrailfluiddock book <station x y z> <fluid port x y z>
  /atmxrailfluiddock revoke <fluid port x y z>
  ```

  The booking binds the exact live train, Station, port, claim team and owner. It requires:
  - The train owner is an authenticated, connected Survival player on an online-mode dedicated server.
  - The owner is in reach of both blocks and has FTB edit rights there.
  - The Station is in the same chunk as the port and less than 9 blocks from it.
  - The owner's train is stopped and not derailed at that Station.

  A booking lasts at most 1,200 server ticks, and the server holds at most 32. They live in memory only and are cleared on stop. Console, RCON, command blocks and `/execute` impersonation cannot book. These rules match the packaged item booking exactly.
- **Out of scope:** item interfaces, which the packaged item booking already covers; the Railways Portable Fuel Interface, which is a separate class with its own handler; and non-rail contraptions, which get only the stale-view check.

## Compatibility evidence (static)

- `RailFluidApproachMixin` wraps the same two call sites as the packaged `RailItemApproachMixin`: `findInterface → findStationaryInterface` and `tick → getStationaryInterfaceAt`. Each wrapper handles only its own block (`PORTABLE_FLUID_INTERFACE` here, `PORTABLE_STORAGE_INTERFACE` there) and calls `Operation.call` for everything else, so MixinExtras can chain them in either order. The build reads the packaged item JAR to confirm it never names the fluid block.
- The wrapper replaces the concrete `InterfaceFluidHandler`. The only outside `instanceof` checks are Create's `FluidNetwork.keepPortableFluidInterfaceEngaged` and Railways 0.2.1 `FluidNetworkMixin`, which copies it. Both test `FluidNetwork.source`. That field is a Create `ICapabilityProvider` wrapper, never the handler, so the branch is already unreachable natively and nothing changes. Native `fill` and `drain` still call `keepAlive` on execute. The build confirms that no other Create class and no other selected addon Mixin (Factory Logistics, Sable, Aeronautics bundle, High Seas) references the fluid interface.

## Build

```powershell
py -3.13 -B development/experiments/claude-wave-machinery/rail-fluid-dock-custody/build.py
```

The build verifies the 205-mobility pair and lock and the Create, FTB, Railways and item-booking pins. It re-reads the native publication order, drain and fill gates, the shared movement call sites (reusing the packaged booking's checks), the unreachable pipe keepalive and the addon Mixin scope. It then compiles against the pinned classpath and runs the detached `RailFluidCustodyCheck` fixture with NeoForge's real `IFluidHandler`. That fixture covers a measured 1,000 mB simulated and executed drain, a fill, a stale view after the carrier changes, no access before binding, and disconnect. It scans the compiled classes for the expected gates, for world writes and for chunk tickets.

Output, verified byte-identical on rebuild on 2026-12-09:

| File | SHA-256 |
| --- | --- |
| `testing/claude-wave-machinery/rail-fluid-dock-custody-build/atmx-rail-fluid-dock-custody-0.1.0.jar` | `4e718d07c2d27d7d1f0babe398c0ffb22f6601c999149034cfe162a6d4505e39` |
| `testing/claude-wave-machinery/rail-fluid-dock-custody-build/rail-fluid-dock-custody-0.1.0-audit.json` | `b6184b42cf3d4456bd4cbe47e9c00b99ea84996df7f0806e8285657d69199c68` |

**Unverified (needs an authorized dedicated runtime):**
- Mixin application alongside `atmxrailitemcustody` 0.1.1.
- A measured unclaimed tank-train transfer.
- A claimed transfer refused without a booking and accepted with one.
- A second unbooked train refused.
- Expiry, owner logout and restart.
- A pipe that kept the old handler after the train departs.

## Rollback

Stop the server and remove `atmx-rail-fluid-dock-custody-0.1.0.jar`. No saved data, files or tickets are created. Fluid already transferred stays in native storage.
