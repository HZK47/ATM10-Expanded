package dev.atmx.laserfe;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import net.neoforged.neoforge.energy.EnergyStorage;
import net.neoforged.neoforge.energy.IEnergyStorage;

public final class StockerFillFixture {
    private static final int FACE = 2;
    private static final int SLOT = 0;
    private static final int RATE = 500;

    public static void main(String[] args) {
        // A card tuned to 900 before the server lowered MAX_FE_TICK to 500 shares the slot with an earlier push.
        var budget = new LaserPassiveIngress();
        var first = source(400);
        var second = source(400);
        var tank = new EnergyStorage(10_000, 10_000, 10_000, 0);
        require(budget.forward(1, FACE, SLOT, RATE, 200, false, offer -> offer) == 200, "earlier committed push");
        fill(budget, 1, 900, false, 10_000, tank, List.of(first, second));
        require(tank.getEnergyStored() == 300 && first.getEnergyStored() == 100 && second.getEnergyStored() == 400,
            "Fill moves only the remaining physical allowance from the native first source");
        require(budget.forward(1, FACE, SLOT, RATE, 10, false, offer -> offer) == 0, "slot ceiling spent by measured debits");
        require(budget.forward(1, FACE + 1, SLOT, RATE, 10, false, offer -> offer) == 10, "other face independent");
        require(budget.forward(1, FACE, SLOT + 1, RATE, 10, false, offer -> offer) == 10, "other slot independent");

        // The next tick may draw across several native sources up to the hard ceiling.
        fill(budget, 2, 900, false, 10_000, tank, List.of(first, second));
        require(tank.getEnergyStored() == 800 && first.getEnergyStored() == 0 && second.getEnergyStored() == 0,
            "multi-source Fill shares one 500 FE allowance");

        // A small deficit charges only what actually moved. The remainder stays available to other dispatches.
        var full = source(5_000);
        var nearlyFull = new EnergyStorage(1_000, 1_000, 1_000, 960);
        fill(budget, 3, 900, false, 1_000, nearlyFull, List.of(full));
        require(nearlyFull.getEnergyStored() == 1_000 && full.getEnergyStored() == 4_960, "deficit bound");
        require(budget.forward(3, FACE, SLOT, RATE, 500, false, offer -> offer) == 460, "charges the actual 40 FE debit");

        // Regulate and Fill share the same physical slot in one native stockEnergy call.
        var regulated = source(5_000);
        var receiver = new EnergyStorage(5_000, 5_000, 5_000, 0);
        require(LaserScheduledPull.transfer(budget, 4, FACE, SLOT, RATE, 350, false, regulated, (metered, allowed) -> {
            int debit = metered.extractEnergy(allowed, false);
            return receiver.receiveEnergy(debit, false) == debit && debit > 0;
        }), "earlier Regulate debit");
        var shared = new EnergyStorage(5_000, 5_000, 5_000, 0);
        fill(budget, 4, 900, false, 5_000, shared, List.of(source(5_000)));
        require(receiver.getEnergyStored() == 350 && shared.getEnergyStored() == 150, "Regulate and Fill total 500 FE");

        // Exact keeps its whole-batch meaning. It refuses rather than moving a smaller batch.
        var exactSource = source(5_000);
        var exactTank = new EnergyStorage(5_000, 5_000, 5_000, 0);
        fill(budget, 5, 900, true, 5_000, exactTank, List.of(exactSource));
        require(exactTank.getEnergyStored() == 0 && exactSource.getEnergyStored() == 5_000, "Exact over the ceiling refused");
        require(budget.forward(5, FACE, SLOT, RATE, 500, false, offer -> offer) == 500, "refused Exact spends no allowance");
        fill(budget, 6, 300, true, 5_000, exactTank, List.of(exactSource));
        require(exactTank.getEnergyStored() == 300 && exactSource.getEnergyStored() == 4_700, "Exact batch inside the ceiling");
        fill(budget, 6, 300, true, 5_000, exactTank, List.of(exactSource));
        require(exactTank.getEnergyStored() == 300, "second Exact batch exceeds the 200 FE remainder");

        // An empty network spends nothing.
        fill(budget, 7, 900, false, 5_000, new EnergyStorage(5_000), List.of(source(0)));
        require(budget.forward(7, FACE, SLOT, RATE, 500, false, offer -> offer) == 500, "failed preview spends nothing");

        // A foreign source that reports more than requested cannot credit the Stocker and consumes the allowance.
        var malformed = new EnergyStorage(5_000, 5_000, 5_000, 5_000) {
            @Override public int extractEnergy(int requested, boolean simulate) {
                return simulate ? requested : requested + 1;
            }
        };
        var guarded = new EnergyStorage(5_000, 5_000, 5_000, 0);
        fill(budget, 8, 900, false, 5_000, guarded, List.of(malformed));
        require(guarded.getEnergyStored() == 0, "malformed receipt credits nothing");
        require(budget.forward(8, FACE, SLOT, RATE, 500, false, offer -> offer) == 0, "malformed receipt spends the slot");

        // Signed-int boundaries: the largest card rate and capacity neither overflow nor exceed the ceiling.
        var large = new EnergyStorage(Integer.MAX_VALUE, Integer.MAX_VALUE, Integer.MAX_VALUE, Integer.MAX_VALUE);
        var largeTank = new EnergyStorage(Integer.MAX_VALUE, Integer.MAX_VALUE, Integer.MAX_VALUE, 0);
        var largeBudget = new LaserPassiveIngress();
        LaserStockerFill.transfer(largeBudget, 9, FACE, SLOT, Integer.MAX_VALUE, false,
            plan -> nativeFill(plan, Integer.MAX_VALUE, false, Integer.MAX_VALUE, largeTank, List.of(large)));
        require(largeTank.getEnergyStored() == Integer.MAX_VALUE && large.getEnergyStored() == 0, "int maximum moved once");
        require(largeBudget.forward(9, FACE, SLOT, Integer.MAX_VALUE, 1, false, offer -> offer) == 0, "int maximum allowance spent");

        // A foreign tank reporting negative stock wraps the native deficit. Nothing is previewed or moved.
        var wrapping = new EnergyStorage(5_000, 5_000, 5_000, 0) {
            @Override public int getEnergyStored() { return Integer.MIN_VALUE + 10; }
        };
        var witness = new EnergyStorage(5_000, 5_000, 5_000, 5_000) {
            @Override public int extractEnergy(int requested, boolean simulate) {
                require(requested >= 0, "negative batch reached a source");
                return super.extractEnergy(requested, simulate);
            }
        };
        fill(budget, 11, 900, false, Integer.MAX_VALUE, wrapping, List.of(witness));
        require(witness.getEnergyStored() == 5_000, "wrapped deficit moves nothing");
        require(budget.forward(11, FACE, SLOT, RATE, 500, false, offer -> offer) == 500, "wrapped deficit spends nothing");

        // A slot with no usable rate never reaches native Fill.
        var unmetered = new LaserPassiveIngress();
        require(!LaserStockerFill.transfer(unmetered, 10, FACE, SLOT, 0, false, plan -> {
            throw new AssertionError("A zero rate must not reach native Fill");
        }), "zero rate refused before native Fill");

        System.out.println("PASS Stocker Fill uses shared hard ceiling, measured multi-source debits, Exact refusal and slot isolation");
    }

    private static void fill(LaserPassiveIngress budget, int tick, int cardRate, boolean exact, int target,
                             IEnergyStorage tank, List<IEnergyStorage> sources) {
        LaserStockerFill.transfer(budget, tick, FACE, SLOT, RATE, exact,
            plan -> nativeFill(plan, cardRate, exact, target, tank, sources));
    }

    /** Mirrors LaserIO 1.9.11 LaserNodeBE.findEnergyForStocker after the exact integer threshold. */
    private static boolean nativeFill(LaserStockerFill plan, int cardRate, boolean exact, int target,
                                      IEnergyStorage tank, List<IEnergyStorage> sources) {
        int remaining = plan.batch(Math.min(cardRate, target - tank.getEnergyStored()));
        Map<IEnergyStorage, Integer> planned = new LinkedHashMap<>();
        for (var source : sources) {
            int preview = source.extractEnergy(remaining, true);
            if (preview == 0) continue;
            int accepted = tank.receiveEnergy(preview, true);
            if (accepted == 0) return false;
            planned.put(source, accepted);
            remaining -= accepted;
            if (remaining == 0) break;
        }
        if (exact && remaining > 0 || planned.isEmpty()) return false;
        for (var entry : planned.entrySet()) {
            var source = entry.getKey();
            int removed = plan.debit(entry.getValue(), false, source::extractEnergy);
            tank.receiveEnergy(removed, false);
        }
        return false;
    }

    private static EnergyStorage source(int stored) {
        return new EnergyStorage(Math.max(stored, 1), stored, stored, stored);
    }

    private static void require(boolean condition, String detail) {
        if (!condition) throw new AssertionError(detail);
    }
}
