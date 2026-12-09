package dev.atmx.ignisadvanced;

/**
 * Pure decision rules for the advanced Ignis rematch. No Minecraft types, so a plain-JVM fixture can check them.
 */
public final class CrucibleRule {
    /** Native Cataclysm 3.33 starts the enhanced third phase at one third of maximum health. */
    public static final float NATIVE_THIRD_PHASE = 1.0F / 3.0F;
    /** The advanced rematch starts the same native transition at one half of maximum health. */
    public static final float ADVANCED_THIRD_PHASE = 0.5F;
    /** The native second phase starts at two thirds; the advanced start must stay below it. */
    public static final float NATIVE_SECOND_PHASE = 2.0F / 3.0F;
    public static final int ARM_RANGE = 32;

    private CrucibleRule() {}

    /** Arming is accepted only on an untouched, still first-phase boss. */
    public static boolean untouched(float health, float maxHealth, int bossPhase, boolean alive) {
        return alive && bossPhase == 0 && maxHealth > 0.0F && health >= maxHealth;
    }

    /**
     * Mirrors the native third-phase start condition in Ignis_Entity.tick, with the advanced threshold. The native
     * shield-break transition keeps priority, as it does in the native tick.
     */
    public static boolean startThirdPhase(boolean noAi, boolean idle, boolean shieldBreakPending, int bossPhase,
                                          float health, float maxHealth) {
        return !noAi && idle && !shieldBreakPending && bossPhase == 1 && maxHealth > 0.0F
            && health > 0.0F && health <= maxHealth * ADVANCED_THIRD_PHASE;
    }

    /** Share of maximum health spent in the enhanced phase for a given start threshold. */
    public static float enhancedShare(float threshold) {
        return threshold;
    }
}
