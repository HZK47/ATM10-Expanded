package dev.atmx.laserfe;

import net.neoforged.neoforge.energy.EnergyStorage;

public final class StockerRegulationFixture {
    public static void main(String[] args) {
        var budget = new LaserPassiveIngress();
        var source = new EnergyStorage(2_000, 2_000, 500, 1_500);
        var receiver = new EnergyStorage(2_000, 2_000, 2_000);

        // An already tuned card can retain 900 after the server limit is reduced to 500.
        require(budget.forward(1, 2, 0, 500, 200, false, offer -> offer) == 200, "earlier committed push");
        require(LaserScheduledPull.transfer(budget, 1, 2, 0, 500, 900, false, source, (metered, offered) -> {
            require(offered == 300, "Stocker Regulate sees the existing physical slot remainder");
            require(metered.extractEnergy(300, true) == 300, "preview reads but does not debit");
            int debit = metered.extractEnergy(175, false);
            require(debit == 175 && receiver.receiveEnergy(debit, false) == debit, "exact first debit and credit");
            require(budget.forward(1, 2, 0, 500, 10, false, amount -> amount) == 0, "nested same slot refused");
            require(budget.forward(1, 3, 0, 500, 10, false, amount -> amount) == 10, "different face independent");
            require(budget.forward(1, 2, 1, 500, 10, false, amount -> amount) == 10, "different slot independent");
            return true;
        }), "valid native-style regulation");
        require(source.getEnergyStored() == 1_325 && receiver.getEnergyStored() == 175, "source and destination count");
        require(budget.forward(1, 2, 0, 500, 500, false, offer -> offer) == 125, "charges only the measured debit");

        require(!LaserScheduledPull.transfer(budget, 2, 2, 0, 500, 500, false, source, (metered, offered) -> {
            require(metered.extractEnergy(offered, true) == 500, "other native preflight may decline");
            return false;
        }), "controlled native refusal");
        require(source.getEnergyStored() == 1_325, "no physical debit on refusal");
        require(budget.forward(2, 2, 0, 500, 500, false, offer -> offer) == 500, "refusal spends no budget");

        // Model a native receiver taking less between preview and commit. The original transfer can
        // lose residual energy. The hold accounts for the actual full debit and cannot spend it again.
        var changingReceiver = new EnergyStorage(2_000, 2_000, 2_000) {
            @Override public int receiveEnergy(int offered, boolean simulate) {
                return super.receiveEnergy(simulate ? offered : Math.min(offered, 20), simulate);
            }
        };
        require(LaserScheduledPull.transfer(budget, 3, 2, 0, 500, 800, false, source, (metered, offered) -> {
            int preview = changingReceiver.receiveEnergy(100, true);
            int debit = metered.extractEnergy(preview, false);
            require(debit == 100 && changingReceiver.receiveEnergy(debit, false) == 20, "actual partial destination acceptance");
            return debit > 0;
        }), "retains the native debit-based transfer result");
        require(source.getEnergyStored() == 1_225 && changingReceiver.getEnergyStored() == 20, "no invented source credit");
        require(budget.forward(3, 2, 0, 500, 500, false, offer -> offer) == 400, "actual debit rather than receiver preview or credit");
        require(budget.forward(4, 2, 0, 500, 500, false, offer -> offer) == 500, "ordinary next-tick reset");

        System.out.println("PASS Stocker Regulate uses shared hard ceiling, exact source debit, refusal and slot isolation");
    }

    private static void require(boolean condition, String detail) {
        if (!condition) throw new AssertionError(detail);
    }
}
