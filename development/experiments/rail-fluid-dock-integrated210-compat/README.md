# Rail fluid dock custody for Integrated.210 Mobility

This dedicated-server companion 0.1.1 keeps the native Create Portable Fluid Interface transfer path and the machinery-wave 0.1.0 booking design. It requires the booking player to remain in Survival and returns a separate copy when reading a tank. The ordinary fill and drain methods still pass the exact requested action into Create. Native fluid type, capacity, accepted amount and execute-only keepalive apply.

Use `/atmxrailfluiddock book <station x y z> <fluid port x y z>` while standing within edit reach of both blocks. They must be in the same loaded claimed chunk, and the owner's train must be stopped at the station. A valid booking stays active for at most 1,200 server ticks while the owner is connected, in reach and allowed to edit. Use `/atmxrailfluiddock revoke <fluid port x y z>` within reach to close it early. Up to 32 bookings can exist on the dedicated server. A restart clears those bookings. Ordinary unclaimed ports retain native coupling, guarded against stale handler references.

The booking grants access through the matched stationary dock. It applies before train approach, on continued attachment, and to every operation the published view accepts. The native capability carries no accessing player or remote pipe identity, so the booking authorizes the local dock connection and its existing connected plumbing. Item ports keep their separate selected booking. Non-rail contraptions receive stale-view custody only.

Railways 0.2.1's Portable Fuel Interface is a separate native boundary. It extends the common base directly, publishes a different handler, and obtains only the mounted fuel storage types selected by its own manager. Its claim and inspection policy remains a separate open item. No change to its native fuel path is included here.

## Rebuild

Run `python -B development/experiments/rail-fluid-dock-integrated210-compat/build.py` from `C:\ATM10-Expanded`. The build reads both exact Integrated.210 Mobility archives and the frozen original machinery-wave artifact, checks exact selected providers, and writes the dedicated JAR and verification under `testing/rail-fluid-dock-integrated210-compat-build`. The new JAR differs from 0.1.0 in two compiled classes and its version. Both original Mixin classes remain byte-identical.

The detached fixture uses real mounted Create fluid storage and Create's native Portable Fluid Interface handler on a detached test host. It verifies the raw alias as a negative control, the returned snapshot, partial acceptance, fluid identity, simulation, native execute keepalive and stale or closed view refusal. Actual Mixin application, real FTB permission transitions and train transfers require an authorized dedicated runtime. Stop the server and remove the companion to roll it back. The companion introduces no saved fields or tickets, and transferred fluid stays in native storage.

## Review and evidence (verify-goety-rail-211)

Code review of LinkedFluidHandler.java and RailFluidDockBooking.java found no defect. Booking and every recheck pass through authenticated(), which requires GameType.SURVIVAL (validBookingMode). getFluidInTank returns nativeHandler.getFluidInTank(tank).copy(), and a closed view returns EMPTY. The fixture shows the raw alias as a negative control. build.py now writes to testing/verify-goety-rail-211/rail-fluid-build.

Implementation evidence (static and detached only): build passed. atmx-rail-fluid-dock-custody-0.1.1.jar sha256 dd5bff2d4e53fd4fadfc77650db76c563be71bd2227f338fb82b8ea942ebc7bd. verification.json sha256 8ec9d49d1872b8aa50040ba656740784e721271e0fb88a3bcb0bfed9416dcff8. proposed-plan-mobility.json (sha256 0f82aa5454f5fea00f4102154ec06fd71acae2af8f9e62b1fe13f06c53ca61fe) adds rail-fluid-dock-custody to integrated-development-candidate-210-mobility-1 for the Mobility variant only. In-memory composition succeeded with 804 locked JARs. The 0.1.0 component is not selected in 210 mobility, so this is additive, not a replacement.

Runtime evidence: none. Real Mixin application, FTB permission transitions and train transfers are unverified.
