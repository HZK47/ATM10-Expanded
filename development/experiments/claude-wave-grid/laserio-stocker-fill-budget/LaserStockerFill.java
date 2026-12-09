package dev.atmx.laserfe;

import java.util.function.Predicate;

/**
 * Charges native LaserIO Stocker Fill against the Stocker card's physical slot allowance.
 *
 * <p>LaserIO plans Fill as {@code min(card.extractAmt, target - stored)}, previews every matching inserter
 * source, then commits each planned source debit and credits the Stocker's own storage. The card's stored
 * rate is not clamped by the server's MAX_FE_TICK, and the path never reached the shared per-slot budget.
 * This plan caps the native batch at the slot's remaining allowance and charges actual committed debits only.
 * Native source selection, channel routing, thresholds and the Exact preflight are unchanged.
 */
public final class LaserStockerFill {
    @FunctionalInterface
    public interface SourceDebit {
        int extract(int amount, boolean simulate);
    }

    private final boolean exact;
    private int allowance;
    private int debited;
    private boolean succeeded;

    private LaserStockerFill(boolean exact) {
        this.exact = exact;
    }

    public static boolean transfer(LaserPassiveIngress budget, int tick, int face, int slot, int rate, boolean exact,
                                   Predicate<LaserStockerFill> nativeFill) {
        var plan = new LaserStockerFill(exact);
        // The budget declines without calling native Fill once this slot and face spent its tick allowance.
        budget.forward(tick, face, slot, rate, rate, false, allowed -> {
            plan.allowance = allowed;
            plan.succeeded = nativeFill.test(plan);
            return plan.debited;
        });
        return plan.succeeded;
    }

    /** Replaces the native {@code Math.min(extractAmt, target - stored)} batch. */
    public int batch(int nativeBatch) {
        // A foreign tank reporting negative or over-capacity stock can wrap target - stored. Never preview it.
        if (nativeBatch <= 0) return 0;
        if (!exact) return Math.min(nativeBatch, allowance);
        if (nativeBatch <= allowance) return nativeBatch;
        // Native Exact moves the whole planned batch or nothing. A smaller batch would change its meaning.
        allowance = 0;
        return 0;
    }

    /** Wraps each committed native source debit and records the amount actually removed. */
    public int debit(int requested, boolean simulate, SourceDebit nativeExtract) {
        int offer = Math.min(requested, allowance - debited);
        if (offer <= 0) return 0;
        int removed = nativeExtract.extract(offer, simulate);
        if (removed < 0 || removed > offer) {
            // A malformed receipt cannot authorize a Stocker credit. Treat the slot allowance as spent.
            if (!simulate) debited = allowance;
            return 0;
        }
        if (!simulate) debited += removed;
        return removed;
    }
}
