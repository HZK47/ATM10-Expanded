package dev.atmx.laserfe;

import net.neoforged.neoforge.energy.EnergyStorage;
import net.neoforged.neoforge.energy.IEnergyStorage;

public final class ValidatedFillFixture {
    private static final int FACE = 2;
    private static final int SLOT = 0;
    private static final int RATE = 500;

    public static void main(String[] args) {
        boolean former = args[0].equals("predecessor");
        invalidPositivePreview(0, new EnergyStorage(5000), former ? 400 : 0);
        invalidPositivePreview(Integer.MAX_VALUE, new EnergyStorage(5000) {
            @Override public int getEnergyStored() { return Integer.MIN_VALUE + 10; }
        }, former ? 400 : 0);
        invalidPositivePreview(40, new EnergyStorage(5000), former ? 400 : 40);
        sharedSourceExactPreflight();
        System.out.println(former
            ? "PASS frozen 0.1.4 reproduces false-preview debit at zero and small native deficits"
            : "PASS 0.1.5 closes false-preview debit at zero and caps the positive native deficit");
    }

    private static void invalidPositivePreview(int threshold, IEnergyStorage tank, int expected) {
        var budget = new LaserPassiveIngress();
        var source = new EnergyStorage(5000, 5000, 5000, 5000) {
            @Override public int extractEnergy(int request, boolean simulate) {
                // Only the preview misbehaves. Committed extraction follows real Forge Energy bounds.
                return simulate ? 400 : super.extractEnergy(request, false);
            }
        };
        int[] actual = {0};
        LaserStockerFill.transfer(budget, 1, FACE, SLOT, RATE, false, plan -> {
            int remaining = plan.batch(Math.min(RATE, threshold - tank.getEnergyStored()));
            int preview = source.extractEnergy(remaining, true);
            int planned = tank.receiveEnergy(preview, true);
            actual[0] = plan.debit(planned, false, source::extractEnergy);
            tank.receiveEnergy(actual[0], false);
            return false;
        });
        require(actual[0] == expected && source.getEnergyStored() == 5000 - expected,
            "Only the admitted native deficit may be removed");
        require(budget.forward(1, FACE, SLOT, RATE, RATE, false, offer -> offer) == RATE - expected,
            "The physical lane charges the actual debit");
    }

    private static void sharedSourceExactPreflight() {
        var budget = new LaserPassiveIngress();
        var underlying = new EnergyStorage(300, 300, 300, 300);
        var tank = new EnergyStorage(5000);
        LaserStockerFill.transfer(budget, 2, FACE, SLOT, RATE, true, plan -> {
            int batch = plan.batch(RATE);
            // Two native Inserter identities can resolve to this same actual storage.
            int first = tank.receiveEnergy(underlying.extractEnergy(batch, true), true);
            int second = tank.receiveEnergy(underlying.extractEnergy(batch - first, true), true);
            require(first + second == batch, "The native per-source preflight appears complete");
            for (int promised : new int[] {first, second}) {
                tank.receiveEnergy(plan.debit(promised, false, underlying::extractEnergy), false);
            }
            return false;
        });
        require(tank.getEnergyStored() == 300 && underlying.getEnergyStored() == 0,
            "Native Exact preflight permits partial settlement from aliased sources");
        require(budget.forward(2, FACE, SLOT, RATE, RATE, false, offer -> offer) == 200,
            "Only the genuine 300 FE debit uses the physical lane");
    }

    private static void require(boolean condition, String description) {
        if (!condition) throw new AssertionError(description);
    }
}
