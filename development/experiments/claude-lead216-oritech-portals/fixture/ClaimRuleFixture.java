import dev.atmx.oritechportalclaims.ClaimRule;
import java.util.UUID;

/** Plain-JVM cases for the FTB piston rule that the Oritech collision portal claim boundary reuses. */
public final class ClaimRuleFixture {
    private static int passed;

    public static void main(String[] args) {
        UUID alpha = UUID.fromString("00000000-0000-0000-0000-00000000000a");
        UUID beta = UUID.fromString("00000000-0000-0000-0000-00000000000b");
        expect("wilderness to wilderness", false, ClaimRule.prevents(null, null, false));
        expect("claimed machine into wilderness", false, ClaimRule.prevents(alpha, null, false));
        expect("same team across chunks", false, ClaimRule.prevents(alpha, alpha, false));
        expect("wilderness machine into a claim", true, ClaimRule.prevents(null, alpha, false));
        expect("other team's private claim", true, ClaimRule.prevents(beta, alpha, false));
        expect("other team's public-edit claim", false, ClaimRule.prevents(beta, alpha, true));
        expect("wilderness into a public-edit claim", false, ClaimRule.prevents(null, alpha, true));
        System.out.println("PASS " + passed + " ClaimRule cases");
    }

    private static void expect(String name, boolean expected, boolean actual) {
        if (expected != actual) {
            throw new AssertionError(name + ": expected " + expected + " but was " + actual);
        }
        passed++;
    }
}
