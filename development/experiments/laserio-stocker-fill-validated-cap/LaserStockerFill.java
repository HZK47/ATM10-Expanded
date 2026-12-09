package dev.atmx.laserfe;

import java.util.function.Predicate;

/** Charges native Fill against the same physical card budget as other energy modes. */
public final class LaserStockerFill {
    @FunctionalInterface
    public interface SourceDebit {
        int extract(int amount, boolean simulate);
    }

    private final boolean exact;
    private int allowance;
    private int batchLimit;
    private int debited;
    private boolean succeeded;

    private LaserStockerFill(boolean exact) {
        this.exact = exact;
    }

    public static boolean transfer(LaserPassiveIngress budget, int tick, int face, int slot, int rate, boolean exact,
                                   Predicate<LaserStockerFill> nativeFill) {
        var plan = new LaserStockerFill(exact);
        budget.forward(tick, face, slot, rate, rate, false, allowed -> {
            plan.allowance = allowed;
            plan.succeeded = nativeFill.test(plan);
            return plan.debited;
        });
        return plan.succeeded;
    }

    /** Bind every committed debit to the native deficit as well as the physical slot allowance. */
    public int batch(int nativeBatch) {
        if (nativeBatch <= 0 || (exact && nativeBatch > allowance)) {
            batchLimit = 0;
        } else {
            batchLimit = Math.min(nativeBatch, allowance);
        }
        return batchLimit;
    }

    public int debit(int requested, boolean simulate, SourceDebit nativeExtract) {
        int offer = Math.min(requested, batchLimit - debited);
        if (offer <= 0) return 0;
        int removed = nativeExtract.extract(offer, simulate);
        if (removed < 0 || removed > offer) {
            // A malformed committed receipt might have moved power. Close the physical slot for this tick.
            if (!simulate) debited = allowance;
            return 0;
        }
        if (!simulate) debited += removed;
        return removed;
    }
}
