package dev.atmx.machinecontrol;

/**
 * Bounded per-grant quota. Pure logic so the offline fixture can exercise it without Minecraft.
 * One grant allows at most {@link #MAX_OPERATIONS} calls, one call per {@link #SPACING_TICKS},
 * at most {@link #MAX_MODE_CHANGES} native mode changes, and expires {@link #LIFETIME_TICKS} after arming.
 * Tick arithmetic uses subtraction so it stays correct across int wrap of the server tick counter.
 */
public final class OperationBudget {
    public static final int LIFETIME_TICKS = 1200;
    public static final int SPACING_TICKS = 20;
    public static final int MAX_OPERATIONS = 60;
    public static final int MAX_MODE_CHANGES = 8;

    public enum Admission { ALLOWED, EARLY, EXHAUSTED, EXPIRED }

    private final int armedTick;
    private int lastTick;
    private boolean used;
    private int operations;
    private int modeChanges;

    public OperationBudget(int armedTick) {
        this.armedTick = armedTick;
    }

    public Admission admission(int tick, boolean modeChange) {
        if (tick - armedTick >= LIFETIME_TICKS || tick - armedTick < 0) return Admission.EXPIRED;
        if (operations >= MAX_OPERATIONS || (modeChange && modeChanges >= MAX_MODE_CHANGES)) return Admission.EXHAUSTED;
        if (used && tick - lastTick < SPACING_TICKS) return Admission.EARLY;
        return Admission.ALLOWED;
    }

    /** Consume one operation. Call only after {@link #admission} returned ALLOWED on the same tick. */
    public void take(int tick, boolean modeChange) {
        used = true;
        lastTick = tick;
        operations++;
        if (modeChange) modeChanges++;
    }

    public int ticksLeft(int tick) {
        return Math.max(0, LIFETIME_TICKS - (tick - armedTick));
    }

    public int operationsLeft() {
        return MAX_OPERATIONS - operations;
    }

    public int modeChangesLeft() {
        return MAX_MODE_CHANGES - modeChanges;
    }
}
