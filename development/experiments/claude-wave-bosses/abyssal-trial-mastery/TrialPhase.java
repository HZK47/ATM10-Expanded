package dev.atmx.leviathantrial;

/**
 * Native Leviathan phase boundary for each trial variant. Cataclysm divides maximum health by 2.0 for its own
 * second phase; the trial only replaces that one divisor while a matching armed boss is in its eligible arena.
 */
final class TrialPhase {
    private static final float NATIVE_DIVISOR = 2.0f;

    /** Standard trial: the native phase starts at 60% health. Deep trial (mastery only): at 75% health. */
    enum Variant {
        STANDARD(5.0f / 3.0f),
        DEEP(4.0f / 3.0f);

        private final float divisor;

        Variant(float divisor) {
            this.divisor = divisor;
        }
    }

    private TrialPhase() {}

    static float divisor(float original, boolean enabled, Variant variant) {
        return original == NATIVE_DIVISOR && enabled ? variant.divisor : original;
    }

    static boolean earlyTransition(float health, float maximum, Variant variant) {
        return Float.isFinite(health) && Float.isFinite(maximum) && maximum > 0
            && health > maximum / NATIVE_DIVISOR && health <= maximum / variant.divisor;
    }
}
