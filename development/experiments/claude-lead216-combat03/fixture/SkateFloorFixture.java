import dev.atmx.skateresidual.RollerSkateFloor;

/** Plain-JVM cases for the Roller Skate floor arithmetic. */
public final class SkateFloorFixture {
    private static int cases;

    private static void check(boolean condition, String label) {
        cases++;
        if (!condition) throw new AssertionError(label);
    }

    private static float nativeSkate(float original, double resistance, int duration) {
        float reduction = (float) ((double) original * (resistance * (double) ((float) duration / 100.0F)));
        return (float) Math.max(0.0, (double) original - (double) reduction);
    }

    public static void main(String[] args) {
        // Max-level skate (0.99988) after five seconds of sprinting: native leaves about 0.012 % of the hit.
        float nativeFull = nativeSkate(20.0F, 0.99988, 100);
        check(nativeFull < 0.01F, "native near-zero baseline");
        check(RollerSkateFloor.residual(nativeFull, 20.0F, 20.0F) == 2.0F, "full skate keeps one tenth");
        // Two skates summed past the hit: native writes zero.
        check(RollerSkateFloor.residual(0.0F, 20.0F, 20.0F) == 2.0F, "zero becomes one tenth");
        // Partial resistance above the floor is unchanged.
        float partial = nativeSkate(20.0F, 0.5, 100);
        check(RollerSkateFloor.residual(partial, 20.0F, 20.0F) == partial, "partial skate unchanged");
        // Native proposal above the incoming amount (skate rewrites from the original) is left as native.
        check(RollerSkateFloor.residual(14.0F, 8.0F, 20.0F) == 14.0F, "native rewrite above incoming unchanged");
        // Earlier defence already below the floor stays in force.
        check(RollerSkateFloor.residual(0.0F, 1.0F, 20.0F) == 1.0F, "earlier lower amount stays");
        check(RollerSkateFloor.residual(0.5F, 1.0F, 20.0F) == 1.0F, "earlier lower amount not undercut");
        // Rounding: the floor is never below the exact tenth.
        float odd = 0.3F;
        float floor = RollerSkateFloor.floor(odd);
        check((double) floor >= (double) odd * 0.10 && (double) Math.nextDown(floor) < (double) odd * 0.10, "rounded up");
        check(RollerSkateFloor.residual(0.0F, odd, odd) == floor, "tiny hit floored");
        // Unusable inputs leave the native proposal alone.
        check(RollerSkateFloor.residual(0.0F, 0.0F, 20.0F) == 0.0F, "nothing incoming");
        check(RollerSkateFloor.residual(0.0F, 5.0F, Float.NaN) == 0.0F, "invalid original");
        check(RollerSkateFloor.residual(0.0F, 5.0F, 0.0F) == 0.0F, "zero original");
        check(Float.isNaN(RollerSkateFloor.residual(Float.NaN, 5.0F, 5.0F)), "NaN proposal untouched");
        check(RollerSkateFloor.residual(0.0F, Float.POSITIVE_INFINITY, 20.0F) == 0.0F, "infinite incoming untouched");
        // Huge hit.
        check(RollerSkateFloor.residual(0.0F, 1.0E30F, 1.0E30F) >= 1.0E29F, "large hit floored");
        // Monotone: never below min(before, floor) and never above max(proposed, before).
        java.util.Random random = new java.util.Random(216L);
        for (int i = 0; i < 20000; i++) {
            float original = random.nextFloat() * 200.0F + 1.0E-3F;
            float before = random.nextFloat() * original * 1.2F;
            float proposed = random.nextFloat() * original;
            float out = RollerSkateFloor.residual(proposed, before, original);
            float bound = Math.min(before, RollerSkateFloor.floor(original));
            if (before <= 0.0F) { check(out == proposed, "random zero incoming"); continue; }
            check(out >= bound && out >= proposed && out <= Math.max(proposed, before), "random monotone " + i);
        }
        System.out.println("PASS " + cases + " Roller Skate floor cases");
    }
}
