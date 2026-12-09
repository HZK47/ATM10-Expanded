import dev.atmx.sinkingguard.SinkingResistance;

public final class SharedFloorFixture {
    private static int checks;

    private static void check(boolean valid, String message) {
        if (!valid) throw new AssertionError(message);
        checks++;
    }

    private static float relic(float current, float original) {
        return (float) SinkingResistance.representable(0.0, current, original);
    }

    private static float sinking(float current, float original, double nativeDepth, boolean braced) {
        double reduction = SinkingResistance.contribution(nativeDepth, braced);
        return (float) SinkingResistance.representable(current * (1.0 - reduction), current, original);
    }

    public static void main(String[] args) {
        float[] magnitudes = {Float.MIN_VALUE, Math.nextUp(Float.MIN_VALUE), Float.MIN_NORMAL, 1.0E-6F,
            0.25F, 1.0F, 7.0F, 8.0F, 16.0F, 1000.0F, Float.MAX_VALUE};
        for (float original : magnitudes) {
            for (float current : magnitudes) {
                double exactFloor = (double) original * 0.10;
                float expected = relic(current, original);
                check(expected > 0.0F && expected <= current, "positive and never greater than a prior amount");
                check(expected == current || expected >= exactFloor && Math.nextDown(expected) < exactFloor,
                    "lowest positive representable floor");
                check(relic(expected, original) == expected, "two identical family reductions are idempotent");
                for (double depth : new double[]{0.0, 0.2, 0.9, 1.0}) {
                    for (boolean braced : new boolean[]{false, true}) {
                        float nativeThenRelic = relic(sinking(current, original, depth, braced), original);
                        float relicThenNative = sinking(expected, original, depth, braced);
                        check(nativeThenRelic == expected && relicThenNative == expected, "either order shares the same floor");
                    }
                }
            }
        }
        check(relic(16.0F, 8.0F) == relic(8.0F, 8.0F), "earlier amplification cannot rebase the family floor");
        check(sinking(0.25F, 8.0F, 1.0, true) == 0.25F, "earlier deeper protection remains intact");
        check(sinking(8.0F, 8.0F, 0.25, false) == 6.0F, "native weaker protection remains intact");
        check(relic(8.0F, Float.NaN) == 8.0F && relic(8.0F, 0.0F) == 8.0F,
            "invalid raw amount cannot cause repeated family reduction");
        check(relic(0.0F, 8.0F) == 0.0F && relic(-1.0F, 8.0F) == 0.0F, "nonpositive exposure is not restored");
        check(Double.isNaN(SinkingResistance.representable(Double.NaN, 8.0F, 8.0F)),
            "an invalid provider result is left to its original pipeline");
        check(SinkingResistance.representable(0.0, 8.0F) == SinkingResistance.representable(0.0, 8.0F, 8.0F),
            "the existing two-argument entry point still resolves");
        System.out.println("PASS " + checks + " detached family-floor checks");
    }
}
