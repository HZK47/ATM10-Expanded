package dev.atmx.railfluidcustody;

import java.util.function.Predicate;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;

/**
 * Fluid view published by one stationary Portable Fluid Interface for one exact carrier.
 *
 * Create 6.0.10 replaces the interface's fluid capability each time it connects to a carrier,
 * but a pipe or machine that cached the previous handler can keep calling it. Every call here
 * first asks the owning interface whether this view is still the published one for the same
 * live carrier (and, for a claimed rail dock, whether the booking still holds). A closed view
 * reports no tanks and moves no fluid. An open view delegates to Create's original handler, so
 * the native connection and transfer rules still apply.
 */
public final class LinkedFluidHandler implements IFluidHandler {
    private final IFluidHandler nativeHandler;
    private final Predicate<LinkedFluidHandler> published;

    public LinkedFluidHandler(IFluidHandler nativeHandler, Predicate<LinkedFluidHandler> published) {
        this.nativeHandler = nativeHandler;
        this.published = published;
    }

    @Override
    public int getTanks() {
        return published.test(this) ? nativeHandler.getTanks() : 0;
    }

    @Override
    public FluidStack getFluidInTank(int tank) {
        // Mounted FluidTank exposes its stored stack here. Keep the inspection result outside its custody.
        return published.test(this) ? nativeHandler.getFluidInTank(tank).copy() : FluidStack.EMPTY;
    }

    @Override
    public int getTankCapacity(int tank) {
        return published.test(this) ? nativeHandler.getTankCapacity(tank) : 0;
    }

    @Override
    public boolean isFluidValid(int tank, FluidStack stack) {
        return published.test(this) && nativeHandler.isFluidValid(tank, stack);
    }

    @Override
    public int fill(FluidStack resource, FluidAction action) {
        return published.test(this) ? nativeHandler.fill(resource, action) : 0;
    }

    @Override
    public FluidStack drain(FluidStack resource, FluidAction action) {
        return published.test(this) ? nativeHandler.drain(resource, action) : FluidStack.EMPTY;
    }

    @Override
    public FluidStack drain(int maxDrain, FluidAction action) {
        return published.test(this) ? nativeHandler.drain(maxDrain, action) : FluidStack.EMPTY;
    }
}
