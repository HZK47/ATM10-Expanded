# Shared Reliquified defense floor

The Flame Pendant, Withered Bracelet, Strider Shoes and Charm of Sinking share one limit on passive damage reduction. The family retains at least one tenth of the original positive hit where it still has that amount available. An earlier defense's lower amount stays in force. The floor is rounded upward to a representable float. The original hit is the same for both handler orders, even when an earlier effect amplified the currently exposed amount.

The Flame Pendant still blocks ordinary fire damage outside lava. Strider Shoes still block ordinary fire damage while striding, and the Withered Bracelet still blocks Wither damage ticks. A qualifying attack whose causing entity is distinct from the wearer keeps positive damage. A source without a causing entity qualifies only when it has a direct projectile and the actual damage type is in the projectile tag. Falling, lava, hot blocks, fire ticks and Wither ticks keep their native paths. The existing hooks leave canceled events alone. The Charm of Sinking keeps its depth-based reduction and stationary brace. Armor, shields, enchantments, active avoidance, and other effects keep their current event behavior.

Charm of Sinking 0.1.1 exports the small shared floor method and retains the existing two-argument method for consumers. Reliquified Attributed Residual 0.1.1 requires the exact Charm successor and calls the same method. The Charm successor owns the adjusted English descriptions for all four relics. No combat settings or saved fields are added.

## Rebuild and select

Run from the workspace root.

    python -B development/experiments/defense-residual-integrated209/build.py

The builder uses the exact native and companion JARs from the four Integrated.209 package pairs. It audits installed reverse metadata pins, checks existing binary references, reuses the original scoped Mixin hooks, compiles the two successors and runs a separate JVM floor fixture. The in-memory base composer verifies normal shared deployment and the expected exact JAR swap.

The two JARs and component proposal are under testing/defense-residual-integrated209-build. The proposal replaces the exact Charm of Sinking component definition and adds Reliquified Attributed Residual. Select both in a later matching package. Restore the preceding matching client and dedicated server packages while stopped to roll back. Relic inventory and rank data use their original formats.

The detached checks cover the relic-family damage boundary. In-game damage, health subtraction, full PvP builds, and Mixin transformation need runtime acceptance.
