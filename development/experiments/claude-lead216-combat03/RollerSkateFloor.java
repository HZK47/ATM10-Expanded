package dev.atmx.skateresidual;

/**
 * Plain arithmetic for the Roller Skate residual. It uses the same original-hit floor as the shared
 * Reliquified defense family (Charm of Sinking 0.1.1 SinkingResistance): one tenth of the original positive
 * hit, rounded up to the next representable float.
 */
public final class RollerSkateFloor {
    static final double MIN_REMAINDER = 0.10;

    private RollerSkateFloor() {}

    /** The smallest float that is not below one tenth of the original hit, or NaN for an unusable basis. */
    public static float floor(float original) {
        if (!Float.isFinite(original) || original <= 0.0F) return Float.NaN;
        double exact = (double) original * MIN_REMAINDER;
        float rounded = (float) exact;
        if ((double) rounded < exact) rounded = Math.nextUp(rounded);
        return rounded;
    }

    /**
     * @param proposed the amount the native skate handler is about to write
     * @param before   the amount that reached the handler (after earlier reductions on this hit)
     * @param original the hit's original amount
     * @return the native proposal, lifted only as far as {@code min(before, floor(original))}. An earlier lower
     *         amount stays in force, and a native proposal at or above that bound is returned unchanged.
     */
    public static float residual(float proposed, float before, float original) {
        if (!Float.isFinite(proposed)) return proposed;
        if (!Float.isFinite(before) || before <= 0.0F) return proposed;
        float floor = floor(original);
        if (Float.isNaN(floor)) return proposed;
        return Math.max(proposed, Math.min(before, floor));
    }
}
