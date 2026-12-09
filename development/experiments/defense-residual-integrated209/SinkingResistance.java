package dev.atmx.sinkingguard;

/** The shared Reliquified equipment ceiling keeps one tenth of the original positive hit. */
public final class SinkingResistance {
    static final double MAX_REDUCTION = 0.90;
    private static final double MIN_REMAINDER = 0.10;
    private static final double BRACED_REMAINDER_REDUCTION = 0.50;

    private SinkingResistance() {}

    public static double contribution(double nativeReduction, boolean braced) {
        if (!Double.isFinite(nativeReduction) || nativeReduction < 0.0) return 0.0;
        double wanted = braced ? nativeReduction + (1.0 - nativeReduction) * BRACED_REMAINDER_REDUCTION : nativeReduction;
        return Math.min(MAX_REDUCTION, wanted);
    }

    public static double representable(double nativeResult, float before) {
        return representable(nativeResult, before, before);
    }

    /**
     * Restricts this family's prevention without undoing any earlier reduction on the same hit.
     * An invalid original basis leaves the already exposed positive amount alone.
     */
    public static double representable(double nativeResult, float before, float original) {
        if (!Float.isFinite(before) || before <= 0.0F || !Double.isFinite(nativeResult)) return nativeResult;
        if (!Float.isFinite(original) || original <= 0.0F) return before;
        double exactFloor = (double) original * MIN_REMAINDER;
        float floor = (float) exactFloor;
        if ((double) floor < exactFloor) floor = Math.nextUp(floor);
        return Math.min(before, Math.max(floor, nativeResult));
    }

    static boolean fresh(int observed, int current) {
        return Integer.compareUnsigned(current - observed, 1) <= 0;
    }
}
