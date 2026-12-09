package dev.atmx.stellar.commissioning;

import es.degrassi.mmreborn.common.entity.FluidInputHatchEntity;
import es.degrassi.mmreborn.common.manager.handler.FluidHandler;
import es.degrassi.mmreborn.common.manager.handler.slot.HybridTank;
import java.io.IOException;
import java.lang.ref.WeakReference;
import java.util.Collections;
import java.util.Map;
import java.util.WeakHashMap;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction;

/**
 * Custodial guard for a partially or completely staged coolant dose in the surveyed Tiny MMR Fluid Input Hatch.
 * Prevents unverified external fills, overfilling past 50 mB, drains, or direct slot overwrites until release.
 */
public final class StellarCoolantHold {
    public static final String HATCH_MARKER = "atmx_stellar_held_coolant_stage";
    public static final String DONOR_MARKER = "atmx_stellar_coolant_adj_donor";
    public static final int TARGET_MB = 50;
    public static final int TINY_CAPACITY = 100;

    private static final Map<FluidHandler, WeakReference<FluidInputHatchEntity>> HELD =
        Collections.synchronizedMap(new WeakHashMap<>());
    private static final ThreadLocal<Permit> FILLING = new ThreadLocal<>();

    private static final class Permit {
        final FluidHandler tank;
        final int amount;
        boolean executed;

        Permit(FluidHandler tank, int amount) {
            this.tank = tank;
            this.amount = amount;
        }
    }

    /**
     * A coolant step that ended with both native balances exactly at their pre-step values.
     * Either no water left the donor, or all drained water was returned to the same donor.
     * The caller may restore the prior hatch marker so reconciliation can roll the unsaved step back.
     */
    public static final class StepRefused extends IOException {
        public StepRefused(String message) {
            super(message);
        }
    }

    private StellarCoolantHold() {}

    public static boolean marked(BlockEntity tile) {
        return tile instanceof FluidInputHatchEntity && !tile.isRemoved()
            && tile.getPersistentData().contains(HATCH_MARKER);
    }

    public static void link(FluidInputHatchEntity hatch) {
        if (marked(hatch)) {
            HELD.put(hatch.getTank(), new WeakReference<>(hatch));
        }
    }

    public static void linkTank(FluidHandler tank) {
        if (tank != null) {
            HELD.put(tank, new WeakReference<>(null));
        }
    }

    public static void unlink(FluidInputHatchEntity hatch) {
        if (hatch != null) {
            HELD.remove(hatch.getTank());
        }
    }

    public static void unlinkTank(FluidHandler tank) {
        if (tank != null) {
            HELD.remove(tank);
        }
    }

    public static boolean attached(HybridTank slot) {
        return slot != null && HELD.containsKey(slot.getManager());
    }

    public static boolean allowsFill(HybridTank slot, FluidStack fluid, FluidAction action) {
        var permit = FILLING.get();
        if (permit == null || slot == null || permit.tank != slot.getManager() || permit.executed) {
            return false;
        }
        if (!isPlainWater(fluid) || fluid.getAmount() != permit.amount) {
            return false;
        }
        int current = slot.getFluidAmount();
        if (current < 0 || current + permit.amount > TARGET_MB) {
            return false;
        }
        if (action.execute()) {
            permit.executed = true;
        }
        return true;
    }

    public static boolean isPlainWater(FluidStack stack) {
        return stack != null && !stack.isEmpty()
            && stack.getFluid() == Fluids.WATER
            && stack.getComponentsPatch().isEmpty();
    }

    public static int readPlainWaterOrEmpty(IFluidHandler handler, String label) throws IOException {
        if (handler == null || handler.getTanks() != 1) {
            throw new IOException("Expected a single-tank native fluid handler for " + label);
        }
        FluidStack current = handler.getFluidInTank(0);
        if (current.isEmpty()) {
            return 0;
        }
        if (!isPlainWater(current)) {
            throw new IOException("Foreign fluid or modified fluid components rejected in " + label);
        }
        int amount = current.getAmount();
        if (amount <= 0 || amount > handler.getTankCapacity(0)) {
            throw new IOException("Invalid native fluid amount in " + label);
        }
        return amount;
    }

    /** Quotes the exact transferable plain-water step bounded by the remaining 50 mB coolant deficit. */
    public static int quoteStep(IFluidHandler donor, FluidHandler hatchTank, IFluidHandler hatchCap, int committedHatch)
            throws IOException {
        if (hatchCap != hatchTank || hatchTank.getTanks() != 1 || hatchTank.getTankCapacity(0) != TINY_CAPACITY) {
            throw new IOException("The controller coolant hatch capability does not match its Tiny 100 mB tank");
        }
        int liveHatch = readPlainWaterOrEmpty(hatchTank, "coolant input hatch");
        if (liveHatch != committedHatch || committedHatch < 0 || committedHatch >= TARGET_MB) {
            throw new IOException("The coolant input hatch balance disagrees with the committed recovery state");
        }
        int liveDonor = readPlainWaterOrEmpty(donor, "adjacent donor inventory");
        if (liveDonor <= 0) {
            throw new IOException("The adjacent donor inventory contains no transferable plain water");
        }
        int deficit = TARGET_MB - committedHatch;
        FluidStack simDrained = donor.drain(new FluidStack(Fluids.WATER, deficit), FluidAction.SIMULATE);
        if (simDrained.isEmpty() || !isPlainWater(simDrained)) {
            throw new IOException("The adjacent donor refused simulated plain-water extraction");
        }
        int candidate = Math.min(deficit, Math.min(liveDonor, simDrained.getAmount()));
        if (candidate <= 0) {
            throw new IOException("No positive plain-water step is available");
        }
        if (FILLING.get() != null) {
            throw new IOException("Another guarded Stellar coolant transfer is already active on this thread");
        }
        FILLING.set(new Permit(hatchTank, candidate));
        final int accepted;
        try {
            accepted = hatchCap.fill(new FluidStack(Fluids.WATER, candidate), FluidAction.SIMULATE);
        } finally {
            FILLING.remove();
        }
        if (accepted <= 0 || accepted > candidate || committedHatch + accepted > TARGET_MB) {
            throw new IOException("The coolant input hatch rejected the bounded simulated water offer");
        }
        // Re-verify donor can drain the exact accepted quantum without rounding error.
        FluidStack exactSim = donor.drain(new FluidStack(Fluids.WATER, accepted), FluidAction.SIMULATE);
        if (!isPlainWater(exactSim) || exactSim.getAmount() != accepted) {
            throw new IOException("The adjacent donor could not quote the exact accepted water quantum");
        }
        return accepted;
    }

    /** Executes one exact, conserved plain-water step from the adjacent donor into the held coolant hatch. */
    public static void executeStep(IFluidHandler donor, FluidHandler hatchTank, IFluidHandler hatchCap,
                                   int beforeHatch, int beforeDonor, int delta) throws IOException {
        // Every refusal before the executed drain leaves both native balances untouched.
        if (hatchCap != hatchTank || delta <= 0 || beforeHatch < 0 || beforeHatch + delta > TARGET_MB
                || beforeDonor < delta) {
            throw new StepRefused("Invalid coolant transfer step bounds");
        }
        if (FILLING.get() != null) {
            throw new StepRefused("Concurrent Stellar coolant transfer on the same thread is prohibited");
        }
        if (readPlainWaterOrEmpty(hatchTank, "coolant input hatch") != beforeHatch
                || readPlainWaterOrEmpty(donor, "adjacent donor inventory") != beforeDonor) {
            throw new StepRefused("Live fluid balances changed before native transfer execution");
        }
        linkTank(hatchTank);
        FILLING.set(new Permit(hatchTank, delta));
        try {
            FluidStack simDrain = donor.drain(new FluidStack(Fluids.WATER, delta), FluidAction.SIMULATE);
            if (!isPlainWater(simDrain) || simDrain.getAmount() != delta) {
                throw new StepRefused("Simulated donor drain diverged before execution");
            }
            int simFill = hatchCap.fill(simDrain.copy(), FluidAction.SIMULATE);
            if (simFill != delta) {
                throw new StepRefused("Simulated coolant hatch fill diverged before execution");
            }
            FluidStack drained = donor.drain(new FluidStack(Fluids.WATER, delta), FluidAction.EXECUTE);
            if (!isPlainWater(drained) || drained.getAmount() != delta) {
                // Return any plain water that did leave the donor before reporting the divergence.
                int taken = isPlainWater(drained) ? drained.getAmount() : 0;
                returnToDonor(donor, taken, hatchTank, beforeHatch, beforeDonor,
                    "Executed donor drain did not yield the exact quoted water amount");
            }
            int filled = hatchCap.fill(drained.copy(), FluidAction.EXECUTE);
            var permit = FILLING.get();
            if (filled != delta || permit == null || !permit.executed) {
                // The hatch hold refuses drains, so only water the hatch did not accept can go back.
                int unplaced = delta - Math.max(0, Math.min(filled, delta));
                returnToDonor(donor, unplaced, hatchTank, beforeHatch, beforeDonor,
                    "Executed coolant hatch fill did not accept the exact drained water amount");
            }
            int afterDonor = readPlainWaterOrEmpty(donor, "adjacent donor inventory");
            int afterHatch = readPlainWaterOrEmpty(hatchTank, "coolant input hatch");
            if (afterDonor != beforeDonor - delta || afterHatch != beforeHatch + delta
                    || afterDonor + afterHatch != beforeDonor + beforeHatch) {
                throw new IOException("Fluid conservation check failed after native coolant step");
            }
        } finally {
            FILLING.remove();
        }
    }

    /**
     * Returns water that left the donor but did not reach the held hatch, then always throws.
     * Throws {@link StepRefused} only when both native balances are exactly at their pre-step values.
     * Any other outcome stays an ordinary failure, so reconciliation suspends the torn step as before.
     */
    private static void returnToDonor(IFluidHandler donor, int amount, FluidHandler hatchTank,
                                      int beforeHatch, int beforeDonor, String reason) throws IOException {
        int returned = 0;
        if (amount > 0) {
            returned = donor.fill(new FluidStack(Fluids.WATER, amount), FluidAction.EXECUTE);
        }
        int liveHatch = readPlainWaterOrEmpty(hatchTank, "coolant input hatch");
        int liveDonor = readPlainWaterOrEmpty(donor, "adjacent donor inventory");
        if (liveHatch == beforeHatch && liveDonor == beforeDonor) {
            throw new StepRefused(reason + "; " + returned + " mB returned to the adjacent donor");
        }
        throw new IOException(reason + "; " + returned + " of " + amount + " mB returned, hatch="
            + liveHatch + " mB donor=" + liveDonor + " mB");
    }

    /**
     * Restores the hatch stage marker that preceded a refused step, using the hatch's native persistent data.
     * A first step had no prior marker, so its hold is removed. A later step returns to its verified checkpoint marker.
     */
    public static void restorePriorStage(CompoundTag persistentData, FluidHandler hatchTank, CompoundTag priorMarker) {
        if (priorMarker == null) {
            persistentData.remove(HATCH_MARKER);
            unlinkTank(hatchTank);
        } else {
            persistentData.put(HATCH_MARKER, priorMarker.copy());
            linkTank(hatchTank);
        }
    }
}
