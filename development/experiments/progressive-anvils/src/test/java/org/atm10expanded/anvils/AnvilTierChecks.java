package org.atm10expanded.anvils;

final class AnvilTierChecks {
    private static void test(boolean condition, String name) {
        if (!condition) {
            throw new AssertionError(name);
        }
    }

    public static void main(String[] args) {
        int[] expected = {5, 10, 14, 18, 20, 20};
        for (var tier : AnvilTier.values()) {
            int cap = expected[tier.ordinal()];
            test(tier.maximumApplication(5, 20) == cap, "configured tier threshold");
            test(tier.allowsChange(0, cap, cap, 5, 20), "apply the known tier limit");
            test(!tier.allowsChange(0, cap + 1, cap + 1, 5, 20), "reject an above-tier enchantment");
        }
        test(!AnvilTier.TRANSCENDENT.allowsChange(19, 19, 20, 5, 20), "two XIX copies must not discover XX");
        test(!AnvilTier.STELLAR.allowsChange(0, 21, 20, 5, 20), "do not consume a silently downgraded source book");
        test(AnvilTier.IRON.allowsChange(19, 0, 19, 5, 20), "repair preserves an existing advanced level");
        test(!AnvilTier.IRON.allowsChange(19, 0, 9, 5, 20), "never downgrade an existing item");
        test(!AnvilTier.STELLAR.permitsPair(true, true), "baseline compatible pair remains exceptional");
        test(AnvilTier.TRANSCENDENT.permitsPair(false, true), "transcendent permits an allowlisted pair");
        test(!AnvilTier.TRANSCENDENT.permitsPair(false, false), "unapproved functional incompatibility remains prohibited");
        test(AnvilTier.extraPoints(0, 20, 4) == 64000, "protection XX surcharge");
        test(AnvilTier.totalPoints(16) == 352 && AnvilTier.totalPoints(17) == 394, "early XP curve boundaries");
        test(AnvilTier.totalPoints(31) == 1507 && AnvilTier.totalPoints(32) == 1628, "late XP curve boundaries");
        test(AnvilTier.totalPoints(1000) == 4339720, "project level 1000 XP reference");
        test(AnvilTier.levelCost(Integer.MAX_VALUE, 1) == 0, "overflowing native cost");
        test(AnvilTier.levelCost(1, Long.MAX_VALUE) == 0, "overflowing surcharge");
        long target = AnvilTier.totalPoints(39) + 64000;
        int requiredLevel = AnvilTier.levelCost(39, 64000);
        test(requiredLevel > 39 && AnvilTier.totalPoints(requiredLevel - 1) < target
            && AnvilTier.totalPoints(requiredLevel) >= target, "native cost rounds upward without an artificial 39 cap");
        System.out.println("PASS progressive anvil limits, material provenance, XP boundaries and overflow checks");
    }
}