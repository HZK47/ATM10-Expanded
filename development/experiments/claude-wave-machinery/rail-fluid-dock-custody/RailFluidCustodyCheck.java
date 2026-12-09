package dev.atmx.railfluidcustody;

import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;

/**
 * Detached fixture for LinkedFluidHandler against NeoForge's exact IFluidHandler interface.
 *
 * It needs no game bootstrap. FluidStack values pass as null, and the closed paths that would
 * return FluidStack.EMPTY are not called, so the fluid registry is never initialized. It checks:
 * one real and one simulated 1,000 mB handoff, closure of a retained view after the carrier
 * changes, no write before the native carrier binding finishes, and closure on disconnect.
 */
final class RailFluidCustodyCheck {
    private static final class TankProbe implements IFluidHandler {
        int amount;
        int calls;
        int lastMeasured;

        TankProbe(int amount) {
            this.amount = amount;
        }

        @Override public int getTanks() { return 1; }
        @Override public FluidStack getFluidInTank(int tank) { return null; }
        @Override public int getTankCapacity(int tank) { return 8_000; }
        @Override public boolean isFluidValid(int tank, FluidStack stack) { return true; }

        @Override
        public int fill(FluidStack resource, FluidAction action) {
            calls++;
            int accepted = Math.min(1_000, 8_000 - amount);
            if (action.execute()) {
                amount += accepted;
            }
            return accepted;
        }

        @Override
        public FluidStack drain(FluidStack resource, FluidAction action) {
            return drain(1_000, action);
        }

        @Override
        public FluidStack drain(int maxDrain, FluidAction action) {
            calls++;
            lastMeasured = Math.min(maxDrain, amount);
            if (action.execute()) {
                amount -= lastMeasured;
            }
            return null;
        }
    }

    private static final class Connection {
        Object carrier;
        LinkedFluidHandler current;

        LinkedFluidHandler publish(Object vehicle, TankProbe tank) {
            current = new LinkedFluidHandler(tank, view -> current == view && carrier == vehicle);
            return current;
        }
    }

    private static void require(boolean valid, String message) {
        if (!valid) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        var first = new Object();
        var second = new Object();
        var origin = new TankProbe(4_000);
        var unrelated = new TankProbe(2_500);
        var link = new Connection();
        link.carrier = first;
        var old = link.publish(first, origin);
        require(old.getTanks() == 1 && old.getTankCapacity(0) == 8_000, "valid loading view unavailable");

        old.drain(1_000, IFluidHandler.FluidAction.SIMULATE);
        require(origin.amount == 4_000 && origin.lastMeasured == 1_000, "simulation debited cargo");
        old.drain(1_000, IFluidHandler.FluidAction.EXECUTE);
        require(origin.amount == 3_000 && origin.calls == 2, "valid cargo was not handed to the correct tank once");
        require(old.fill(null, IFluidHandler.FluidAction.EXECUTE) == 1_000 && origin.amount == 4_000 && origin.calls == 3,
            "valid fill did not reach the bound tank once");

        var newer = link.publish(second, unrelated);
        require(newer.fill(null, IFluidHandler.FluidAction.EXECUTE) == 0 && newer.getTanks() == 0 && unrelated.calls == 0,
            "new handler accepted fluid before the native carrier binding finished");

        link.carrier = second;
        require(old.getTanks() == 0 && old.getTankCapacity(0) == 0 && !old.isFluidValid(0, null),
            "retained view read the departed carrier");
        require(old.fill(null, IFluidHandler.FluidAction.EXECUTE) == 0 && origin.calls == 3 && origin.amount == 4_000,
            "stale view reached the departed tank");
        require(newer.getTanks() == 1 && newer.fill(null, IFluidHandler.FluidAction.EXECUTE) == 1_000
            && unrelated.amount == 3_500 && unrelated.calls == 1, "current view did not preserve the native fill");

        link.carrier = null;
        require(newer.getTanks() == 0 && newer.fill(null, IFluidHandler.FluidAction.EXECUTE) == 0 && unrelated.calls == 1,
            "disconnected cargo remained available");
        System.out.println("PASS exact native fluid handler interface, measured simulated and real transfers, and stale carrier rejection");
    }
}
