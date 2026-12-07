package atm10expanded.activity;

import atm10expanded.activity.WakePressure.Band;

public final class WakePressureTest {
    public static void main(String[] args) {
        var pressure = new WakePressure();
        equal(Band.OPEN, pressure.observe(35_000_000));
        equal(Band.OPEN, pressure.observe(34_000_000));
        equal(Band.OPEN, pressure.observe(35_000_000));
        equal(Band.HOLD, pressure.observe(35_000_000));
        equal(Band.HOLD, pressure.observe(41_000_000));
        equal(Band.REDUCED, pressure.observe(41_000_000));
        equal(Band.REDUCED, pressure.observe(47_000_000));
        equal(Band.SUSPENDED, pressure.observe(47_000_000));
        for (int tick = 0; tick < 3; tick++) equal(Band.SUSPENDED, pressure.observe(43_000_000));
        cool(pressure, Band.SUSPENDED, Band.REDUCED, 42_000_000);
        cool(pressure, Band.REDUCED, Band.HOLD, 37_000_000);
        equal(Band.HOLD, pressure.observe(32_000_000));
        equal(Band.HOLD, pressure.observe(33_000_000));
        cool(pressure, Band.HOLD, Band.OPEN, 32_000_000);
        try {
            pressure.observe(-1);
            throw new AssertionError("Negative tick duration accepted");
        } catch (IllegalArgumentException expected) {
            equal(Band.OPEN, pressure.band());
        }
        System.out.println("PASSED: threshold boundaries, spike rejection, progressive recovery, hysteresis and invalid sample");
    }

    private static void cool(WakePressure pressure, Band before, Band after, long time) {
        equal(before, pressure.observe(time));
        equal(before, pressure.observe(time));
        equal(after, pressure.observe(time));
    }

    private static void equal(Band expected, Band actual) {
        if (actual != expected) throw new AssertionError("Expected " + expected + " but was " + actual);
    }
}
