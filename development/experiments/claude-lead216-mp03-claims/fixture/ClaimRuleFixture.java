import dev.atmx.radiationclaims.ClaimRule;
import java.util.UUID;

/** Plain-JVM cases for the radiation claim rule: when a source is left out of a reading. */
public final class ClaimRuleFixture {
    private static int passed;

    public static void main(String[] args) {
        UUID alpha = UUID.fromString("00000000-0000-0000-0000-00000000000a");
        UUID beta = UUID.fromString("00000000-0000-0000-0000-00000000000b");
        expect("wilderness source read in wilderness", false, ClaimRule.excludes(null, null));
        expect("claimed source read in wilderness", false, ClaimRule.excludes(alpha, null));
        expect("own source read in own claim", false, ClaimRule.excludes(alpha, alpha));
        expect("wilderness source read in a claim", true, ClaimRule.excludes(null, alpha));
        expect("other team's source read in a claim", true, ClaimRule.excludes(beta, alpha));
        expect("source of the reader's team read in another claim", true, ClaimRule.excludes(alpha, beta));
        System.out.println("PASS " + passed + " ClaimRule cases");
    }

    private static void expect(String name, boolean expected, boolean actual) {
        if (expected != actual) {
            throw new AssertionError(name + ": expected " + expected + " but was " + actual);
        }
        passed++;
    }
}
