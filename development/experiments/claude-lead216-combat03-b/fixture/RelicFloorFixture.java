import dev.atmx.relicfloorb.RelicFloor;

/** Plain-JVM cases for the Antidote Vessel and Steadfast Spikes floor arithmetic. */
public final class RelicFloorFixture {
    private static int cases;

    private static void check(boolean condition, String label) {
        cases++;
        if (!condition) throw new AssertionError(label);
    }

    /** Antidote Vessel 1.0.9: max(0, amount * (1 - clamp(perEffect * effects, 0, 1))). */
    private static float nativeAntidote(float amount, double perEffect, int effects) {
        double reduction = Math.max(0.0, Math.min(1.0, perEffect * effects));
        return (float) Math.max(0.0, (double) amount * (1.0 - reduction));
    }

    /** Steadfast Spikes 1.0.9 while wall-sliding: amount * (1 - clamp(resistance, 0, 1)). */
    private static float nativeSpikes(float amount, double resistance) {
        return (float) ((double) amount * (1.0 - Math.max(0.0, Math.min(1.0, resistance))));
    }

    public static void main(String[] args) {
        // Max-level Antidote Vessel (0.10005 per harmful effect) with ten effects: native writes zero.
        float antidoteFull = nativeAntidote(20.0F, 0.10005, 10);
        check(antidoteFull == 0.0F, "native antidote zero baseline");
        check(RelicFloor.residual(antidoteFull, 20.0F, 20.0F) == 2.0F, "antidote zero becomes one tenth");
        // Nine effects leave about 10 %; the floor binds only at or below that.
        float antidoteNine = nativeAntidote(20.0F, 0.10005, 9);
        check(RelicFloor.residual(antidoteNine, 20.0F, 20.0F) == Math.max(antidoteNine, 2.0F), "antidote nine effects");
        // Three effects (about 30 %) are unchanged.
        float antidoteThree = nativeAntidote(20.0F, 0.10005, 3);
        check(RelicFloor.residual(antidoteThree, 20.0F, 20.0F) == antidoteThree, "antidote partial unchanged");
        // Max-level Steadfast Spikes (1.00048 clamps to 1) while wall-sliding: native writes zero.
        float spikesFull = nativeSpikes(20.0F, 1.00048);
        check(spikesFull == 0.0F, "native spikes zero baseline");
        check(RelicFloor.residual(spikesFull, 20.0F, 20.0F) == 2.0F, "spikes zero becomes one tenth");
        float spikesHalf = nativeSpikes(20.0F, 0.5);
        check(RelicFloor.residual(spikesHalf, 20.0F, 20.0F) == spikesHalf, "spikes partial unchanged");
        // Earlier reduction (armor-free example: another relic left 8 of 20) then a full write: floor is 2.
        check(RelicFloor.residual(0.0F, 8.0F, 20.0F) == 2.0F, "floor from original after earlier reduction");
        // Earlier defence already below the floor stays in force.
        check(RelicFloor.residual(0.0F, 1.0F, 20.0F) == 1.0F, "earlier lower amount stays");
        check(RelicFloor.residual(0.5F, 1.0F, 20.0F) == 1.0F, "earlier lower amount not undercut");
        // Rounding: the floor is never below the exact tenth.
        float odd = 0.3F;
        float floor = RelicFloor.floor(odd);
        check((double) floor >= (double) odd * 0.10 && (double) Math.nextDown(floor) < (double) odd * 0.10, "rounded up");
        check(RelicFloor.residual(0.0F, odd, odd) == floor, "tiny hit floored");
        // Unusable inputs leave the native proposal alone.
        check(RelicFloor.residual(0.0F, 0.0F, 20.0F) == 0.0F, "nothing incoming");
        check(RelicFloor.residual(0.0F, 5.0F, Float.NaN) == 0.0F, "invalid original");
        check(RelicFloor.residual(0.0F, 5.0F, 0.0F) == 0.0F, "zero original");
        check(Float.isNaN(RelicFloor.residual(Float.NaN, 5.0F, 5.0F)), "NaN proposal untouched");
        check(RelicFloor.residual(0.0F, Float.POSITIVE_INFINITY, 20.0F) == 0.0F, "infinite incoming untouched");
        // Huge hit.
        check(RelicFloor.residual(0.0F, 1.0E30F, 1.0E30F) >= 1.0E29F, "large hit floored");
        // Monotone: never below min(before, floor) and never above max(proposed, before).
        java.util.Random random = new java.util.Random(216L);
        for (int i = 0; i < 20000; i++) {
            float original = random.nextFloat() * 200.0F + 1.0E-3F;
            float before = random.nextFloat() * original * 1.2F;
            float proposed = random.nextFloat() * original;
            float out = RelicFloor.residual(proposed, before, original);
            float bound = Math.min(before, RelicFloor.floor(original));
            if (before <= 0.0F) { check(out == proposed, "random zero incoming"); continue; }
            check(out >= bound && out >= proposed && out <= Math.max(proposed, before), "random monotone " + i);
        }
        System.out.println("PASS " + cases + " relic floor cases");
    }
}
