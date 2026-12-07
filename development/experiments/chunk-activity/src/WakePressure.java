package atm10expanded.activity;

/** Hysteresis over periodic samples of the server's rolling tick-time average. */
public final class WakePressure {
    public enum Band { OPEN, HOLD, REDUCED, SUSPENDED }

    private Band band = Band.OPEN;
    private int above;
    private int below;

    public Band band() {
        return band;
    }

    public Band observe(long averageNanos) {
        if (averageNanos < 0) throw new IllegalArgumentException("Tick duration must be nonnegative");
        int measured = averageNanos > 45_000_000 ? 3
                : averageNanos > 40_000_000 ? 2 : averageNanos >= 35_000_000 ? 1 : 0;
        if (measured > band.ordinal()) {
            below = 0;
            if (++above == 2) {
                band = Band.values()[measured];
                above = 0;
            }
        } else if (measured < band.ordinal() && averageNanos < recoveryLimit(band)) {
            above = 0;
            if (++below == 3) {
                band = Band.values()[band.ordinal() - 1];
                below = 0;
            }
        } else {
            above = 0;
            below = 0;
        }
        return band;
    }

    private static long recoveryLimit(Band current) {
        return switch (current) {
            case OPEN -> 0;
            case HOLD -> 33_000_000;
            case REDUCED -> 38_000_000;
            case SUSPENDED -> 43_000_000;
        };
    }
}
