package dev.atmx.relicfloorb;

/**
 * Plain arithmetic for the shared Reliquified original-hit floor (D-276): one tenth of the original positive hit,
 * rounded up to the next representable float. Same rule as Charm of Sinking 0.1.1 and the Roller Skate residual.
 */
public final class RelicFloor {
    static final double MIN_REMAINDER = 0.10;

    private RelicFloor() {}

    /** The smallest float not below one tenth of the original hit, or NaN for an unusable basis. */
    public static float floor(float original) {
        if (!Float.isFinite(original) || original <= 0.0F) return Float.NaN;
        double exact = (double) original * MIN_REMAINDER;
        float rounded = (float) exact;
        if ((double) rounded < exact) rounded = Math.nextUp(rounded);
        return rounded;
    }

    /**
     * @param proposed the amount the native handler is about to write
     * @param before   the amount exposed to the handler (after earlier reductions on this hit)
     * @param original the hit's original amount
     * @return the native proposal lifted only as far as {@code min(before, floor(original))}
     */
    public static float residual(float proposed, float before, float original) {
        if (!Float.isFinite(proposed)) return proposed;
        if (!Float.isFinite(before) || before <= 0.0F) return proposed;
        float floor = floor(original);
        if (Float.isNaN(floor)) return proposed;
        return Math.max(proposed, Math.min(before, floor));
    }
}
