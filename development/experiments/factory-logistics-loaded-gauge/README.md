# Loaded-only factory gauge support checks

An item, fluid, or chemical Factory Gauge measures the block it faces to determine whether it is a restocker. Both pinned lazy-tick implementations ask the live world for the support block or block entity. On a chunk edge this can synchronously request a full neighboring chunk while nobody is using that factory lane.

The server companion checks the support's existing full chunk before those two lookups. When the support is unavailable it defers classification and preserves the previous restocker state. On the next ordinary lazy tick after the support returns, the native gauge checks it again. Existing empty-gauge cleanup, valid loaded lookup, mode updates, redstone, promises, order routing, amounts, and pricing use the original methods.

The in-game setup uses the normal Factory Gauge and Packager or Jar Packager. Out-of-height support positions retain the native absent-block result. Pinning the edge case to the gauge's adjacent support avoids cross-network behavior changes. Remove the companion from a stopped server to restore the original probe.

Run `python -X utf8 -B build.py` with the pinned project Java 21. The exact bytecode and detached archive checks establish the code paths. Live Mixin application and paired chunk-edge profiling remain open.
