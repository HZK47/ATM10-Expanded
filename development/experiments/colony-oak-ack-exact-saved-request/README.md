# Exact saved Oak Planks request recovery

CITY-01. This settlement 0.1.17 successor tightens the interrupted acknowledgment route from the isolated 0.1.16 build. The PostBox owner command retries only after the already-saved region record confirms the original stock publication and MineColonies SavedData confirms the matching open request.

On the server thread, the exact validated live request is serialized by the pinned native factory. The saved identity-store envelope must match it in full, including the factory, requester, item, exact count and request flags. The exact original resolver and its assignment mirror must still own the request, and the acknowledgment witness must be absent. Before acknowledgment, the callback again verifies the same live PostBox and request, together with the same publication marker and stock. The retry reuses the existing saved region readback with no snapshot submission. It moves no items and leaves the receipt at ACK_INTENT until a separate verification confirms saved closure.

The isolated identity 0.1.1 and authority 0.1.10 JARs remain byte-identical. Settlement changes only the exact request recovery class members and its version metadata. The build uses MineColonies 1.1.1420, Minecraft 1.21.1 and NeoForge 21.1.266 as previously pinned. Recipe, payment, journal and receipt wire formats are unchanged relative to the 0.1.16 predecessor.

Run this command from the workspace root.

    python -B development/experiments/colony-oak-ack-exact-saved-request/build.py

The build recompiles and verifies the exact 0.1.16 class inputs before compiling the successor. The detached fixture uses a native-shaped request envelope and refuses malformed or mismatched requester, requested stock and factory fields under the same token. Bytecode checks verify main-thread envelope capture and existing-region readback with unchanged stock and receipt call counts. Live restart, native PostBox operation and consumer metadata integration remain pending.

Build results are private and unselected under testing/colony-oak-ack-exact-saved-request-build. Packaging must use the exact three Oak successors together and retarget the actual latest candidate's direct and transitive consumers. Take a coherent stopped-world and project data backup before selecting the upgrade. After any Oak claim or route-10 receipt, restore the exact pre-upgrade world, colony data, journals, receipts and prior packages together for rollback. The older authority still reads a retired Oak claim row before it reads the later retirement.
