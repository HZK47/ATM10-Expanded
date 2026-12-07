package org.atm10expanded.anvils;

/** Material limits and XP calculations shared by all tiered anvils. */
public enum AnvilTier {
    IRON(0),
    ALLTHEMODIUM(50),
    VIBRANIUM(70),
    UNOBTAINIUM(90),
    STELLAR(100),
    TRANSCENDENT(100);

    private final int percentage;

    AnvilTier(int percentage) {
        this.percentage = percentage;
    }

    public int maximumApplication(int original, int expanded) {
        return Math.max(original, Math.toIntExact((long) expanded * percentage / 100));
    }

    public boolean allowsChange(int existing, int offered, int result, int original, int expanded) {
        if (result <= existing) {
            return result == existing;
        }
        return result >= offered && result <= maximumApplication(original, expanded)
            && (result <= original || result <= Math.max(existing, offered));
    }

    public boolean permitsPair(boolean nativeCompatibility, boolean exceptionalPair) {
        return exceptionalPair ? this == TRANSCENDENT : nativeCompatibility;
    }

    public static long extraPoints(int existing, int result, int original) {
        int previous = Math.max(0, existing - original);
        int requested = Math.max(0, result - original);
        return 250L * ((long) requested * requested - (long) previous * previous);
    }

    public static long totalPoints(int level) {
        if (level < 0) {
            throw new IllegalArgumentException("XP level cannot be negative");
        }
        long value = level;
        if (level <= 16) {
            return value * (value + 6);
        }
        if (level <= 31) {
            return (5 * value * value - 81 * value + 720) / 2;
        }
        long squared = value * value;
        if (squared > Long.MAX_VALUE / 9) {
            return Long.MAX_VALUE;
        }
        return (9 * squared - 325 * value + 4440) / 2;
    }

    /** Returns a native anvil level cost that covers at least the requested points. */
    public static int levelCost(int baseLevels, long extraPoints) {
        if (baseLevels <= 0 || extraPoints < 0) {
            return 0;
        }
        long base = totalPoints(baseLevels);
        if (base > Integer.MAX_VALUE || extraPoints > Integer.MAX_VALUE - base) {
            return 0;
        }
        long required = base + extraPoints;
        int low = baseLevels;
        int high = 1;
        while (totalPoints(high) < required) {
            high *= 2;
        }
        while (low < high) {
            int midpoint = (low + high) >>> 1;
            if (totalPoints(midpoint) < required) {
                low = midpoint + 1;
            } else {
                high = midpoint;
            }
        }
        return totalPoints(low) <= Integer.MAX_VALUE ? low : 0;
    }
}
