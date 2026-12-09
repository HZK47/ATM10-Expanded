import dev.atmx.shockresidual.ShockAttribution;

public final class ShockAttributionFixture {
    private static int cases;

    private static void check(boolean condition, String label) {
        cases++;
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        check(!ShockAttribution.attributed(false, false, 5F, false, false, false, false), "weather or Channeling bolt stays immune");
        check(ShockAttribution.attributed(false, false, 5F, true, false, false, false), "attacker lightning keeps residual");
        check(!ShockAttribution.attributed(false, false, 5F, true, true, false, false), "self-caused lightning stays immune");
        check(ShockAttribution.attributed(false, false, 5F, false, false, true, true), "ownerless projectile lightning keeps residual");
        check(!ShockAttribution.attributed(false, false, 5F, false, false, true, false), "untagged direct entity stays immune");
        check(!ShockAttribution.attributed(false, false, 5F, false, false, false, true), "tag without projectile stays immune");
        check(!ShockAttribution.attributed(true, false, 5F, true, false, false, false), "client side untouched");
        check(!ShockAttribution.attributed(false, true, 5F, true, false, false, false), "already canceled untouched");
        check(!ShockAttribution.attributed(false, false, 0F, true, false, false, false), "zero hit untouched");
        check(!ShockAttribution.attributed(false, false, Float.NaN, true, false, false, false), "NaN untouched");
        check(!ShockAttribution.attributed(false, false, Float.POSITIVE_INFINITY, true, false, false, false), "infinite untouched");
        System.out.println("PASS " + cases + " ShockAttribution cases");
    }
}
