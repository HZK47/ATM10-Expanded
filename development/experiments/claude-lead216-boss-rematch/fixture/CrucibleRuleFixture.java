import dev.atmx.ignisadvanced.CrucibleRule;

public final class CrucibleRuleFixture {
    private static int cases;

    private static void check(boolean condition, String label) {
        cases++;
        if (!condition) throw new AssertionError(label);
    }

    public static void main(String[] args) {
        float max = 600.0F;
        check(CrucibleRule.ADVANCED_THIRD_PHASE > CrucibleRule.NATIVE_THIRD_PHASE, "advanced phase starts earlier");
        check(CrucibleRule.ADVANCED_THIRD_PHASE < CrucibleRule.NATIVE_SECOND_PHASE, "second phase kept");
        check(CrucibleRule.enhancedShare(CrucibleRule.ADVANCED_THIRD_PHASE)
            / CrucibleRule.enhancedShare(CrucibleRule.NATIVE_THIRD_PHASE) > 1.49F, "enhanced phase 1.5x longer");
        check(CrucibleRule.untouched(max, max, 0, true), "fresh boss arms");
        check(!CrucibleRule.untouched(max - 1, max, 0, true), "damaged boss refused");
        check(!CrucibleRule.untouched(max, max, 1, true), "phase 2 boss refused");
        check(!CrucibleRule.untouched(max, max, 0, false), "dead boss refused");
        check(CrucibleRule.startThirdPhase(false, true, false, 1, 300.0F, max), "half health starts phase 3");
        check(CrucibleRule.startThirdPhase(false, true, false, 1, 250.0F, max), "below half starts phase 3");
        check(!CrucibleRule.startThirdPhase(false, true, false, 1, 301.0F, max), "above half waits");
        check(!CrucibleRule.startThirdPhase(false, true, false, 0, 250.0F, max), "first phase uses native order");
        check(!CrucibleRule.startThirdPhase(false, true, false, 2, 250.0F, max), "already enhanced");
        check(!CrucibleRule.startThirdPhase(false, false, false, 1, 250.0F, max), "waits for idle animation");
        check(!CrucibleRule.startThirdPhase(true, true, false, 1, 250.0F, max), "no-AI boss untouched");
        check(!CrucibleRule.startThirdPhase(false, true, true, 1, 250.0F, max), "shield break keeps priority");
        check(!CrucibleRule.startThirdPhase(false, true, false, 1, 0.0F, max), "dying boss untouched");
        System.out.println("PASS " + cases + " CrucibleRule cases");
    }
}
