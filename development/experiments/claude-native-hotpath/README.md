# Functional Storage transfer scan

PERF-04. This dedicated-server companion uses the exact Functional Storage 1.5.8 push and pull upgrade behavior. When a complete target scan reaches no simulated insertion because every slot is at its limit, the method returns. A later source item cannot move in that invocation because no code in the failed scan changed the target. An incompatible item can still be followed by a compatible one when a slot has room.

The overwrite preserves the order of real insertions and extractions, the one-operation item amount, the original simulated checks for any target with room, and the native upgrade schedule. The pinned provider and Titanium JARs remain intact. The patch assumes synchronous item handlers that honor the simulation contract.

Run from the workspace root with Java 21 and the pinned local server dependencies.

    python -B development/experiments/claude-native-hotpath/build.py

The detached comparison runs the stock and patched methods with the same handlers. It counts capability calls and compares final inventories and mutating operations. A full 27-slot puller case made 163 calls before the change and six after it. A full pusher moving toward a 54-slot inventory dropped from 496 calls to 165. Outcomes matched across 20,000 generated cases. These are method call counts. Live Mixin binding, gameplay behavior and server tick time remain unverified.

The companion adds no block, item, world data, or setting. Remove its dedicated JAR during a stopped update to restore the stock transfer scan.
