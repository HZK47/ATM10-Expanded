# Railcraft Coke Oven recovery cap

RES-02, REPL-02 and T-REPL-03. The same native Crusher recipe still takes one Coke Oven Bricks block and returns three fired Bricks plus a 50% chance of a fourth. The Sand byproduct now has two independent 50% rolls. One crushed block yields at most two Sand, with the same mean of one. Per-block Sand variance drops from 0.75 to 0.50. The chance of receiving no Sand falls from 31.64% to 25%.

The stock crafting recipe spends four Brick, four Sand and one Clay block to make two Coke Oven Bricks blocks. At maximum rolls the two crusher jobs return eight Brick and four Sand. Keeping the four Sand restores the full Sand input. Washing any of it consumes one Sand per attempted Clay Ball and leaves a Sand shortfall. Restoring both material inputs therefore still requires fresh stock. The proof covers this native crafting, crushing and washing chain. The existing Brick Stairs cap is separate. Replicator admission, pricing and other recipes are outside this overlay.

The selected Railcraft 1.2.17 Crusher recipe keeps its native 200-tick duration, item cost, 80 FE per eligible work tick and power-availability threshold. The matching Create 6.0.10 washing recipe still consumes one literal Sand per roll, with a 25% chance of one Clay Ball. The native crafting and output identities remain unchanged. Native processing still depends on available machine power and output capacity.

Build from the workspace:

    python -B development/experiments/railcraft-coke-recovery-cap/build.py

Select only the one shared KubeJS overlay file at its existing Railcraft resource path. The detached check compares all four exact Integrated.199 profiles, exercises the native recipe codecs and manager, and records the original and bounded lot. No new mod, item, block or saved state is added. During a stopped update, finish or leave the Crusher idle before adding or removing the one overlay. Removal restores the original Sand byproduct. In-world recipe reload and machine operation remain unverified.
