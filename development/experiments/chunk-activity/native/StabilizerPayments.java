package atm10expanded.activity;

import java.util.Map;

import mekanism.api.Action;
import mekanism.api.AutomationType;
import mekanism.api.energy.IEnergyContainer;
import mekanism.api.energy.IEnergyConversionHelper;

final class StabilizerPayments {
    static final class InsufficientEnergy extends IllegalStateException {
        InsufficientEnergy() {
            super("The stabilizer cannot cover its reservation");
        }
    }

    private StabilizerPayments() {}

    static long joulesFor(long fe) {
        var conversion = IEnergyConversionHelper.INSTANCE.feConversion();
        long joules = conversion.convertFrom(fe);
        if (!conversion.isEnabled() || joules <= 0 || conversion.convertTo(joules) != fe) {
            throw new IllegalStateException("Configured energy conversion cannot represent the activity tariff");
        }
        return joules;
    }

    static <K> void debit(Map<K, IEnergyContainer> energy, Map<K, Long> quotes, Map<K, Long> debited) {
        for (var quote : quotes.entrySet()) {
            if (energy.get(quote.getKey()).extract(quote.getValue(), Action.SIMULATE, AutomationType.INTERNAL) != quote.getValue()) {
                throw new InsufficientEnergy();
            }
        }
        for (var quote : quotes.entrySet()) {
            long extracted = energy.get(quote.getKey()).extract(quote.getValue(), Action.EXECUTE, AutomationType.INTERNAL);
            debited.put(quote.getKey(), extracted);
            if (extracted != quote.getValue()) {
                throw new IllegalStateException("The stabilizer returned a partial payment");
            }
        }
    }

    static <K> void refund(Map<K, IEnergyContainer> energy, Map<K, Long> debited, RuntimeException error) {
        for (var debit : debited.entrySet()) {
            try {
                var buffer = energy.get(debit.getKey());
                if (buffer.insert(debit.getValue(), Action.EXECUTE, AutomationType.INTERNAL) != 0) {
                    error.addSuppressed(new IllegalStateException("A stabilizer rejected part of its refund"));
                }
            } catch (RuntimeException refundFailure) {
                error.addSuppressed(refundFailure);
            }
        }
    }
}
