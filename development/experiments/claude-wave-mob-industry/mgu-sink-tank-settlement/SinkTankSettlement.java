package dev.atmx.sinktank;

import net.minecraft.world.entity.player.Player;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction;

/**
 * XP-01 settlement for the Mob Grinding Utils 1.1.10 XP Sink Tank.
 *
 * <p>Native {@code TileEntitySinkTank.captureDroppedXP} fills one 20 mB lot of MGU XP fluid with EXECUTE, ignores
 * the accepted amount, then always takes one point from the player. Its tank is an unvalidated 32,000 mB
 * {@code FluidTank}. When it holds another fluid, the fill accepts nothing and the player still loses a point on
 * every capture, until all their XP is gone. When it holds a lot just short of capacity, the player pays a full
 * point for a partial fill. This module stores the lot only when the tank accepts all of it, and takes the point
 * only after that whole lot is stored. Otherwise the tank and the player both stay unchanged.
 */
@Mod(value = SinkTankSettlement.ID, dist = Dist.DEDICATED_SERVER)
public final class SinkTankSettlement {
    static final String ID = "atmxsinktank";
    /** Native MGU grade: 20 mB of its XP fluid per experience point. */
    static final int POINT_MB = 20;
    private static final ThreadLocal<Boolean> STORED = new ThreadLocal<>();

    public SinkTankSettlement() {}

    @FunctionalInterface
    public interface Filler {
        int fill(FluidStack lot, FluidAction action);
    }

    /** Replaces the native fill. Returns the amount stored: all of the lot or nothing. */
    public static int depositWholeLot(IFluidHandler tank, FluidStack lot, FluidAction requested, Filler nativeFill) {
        STORED.remove();
        if (requested != FluidAction.EXECUTE || lot.isEmpty() || lot.getAmount() != POINT_MB) {
            return nativeFill.fill(lot, requested);
        }
        int stored = settle(tank, lot, nativeFill);
        STORED.set(stored == POINT_MB);
        return stored;
    }

    /** Wraps the native one-point debit. Takes the point only after a whole lot was stored in this capture. */
    public static void debitAfterStore(Player player, int points, PointDebit nativeDebit) {
        boolean stored = Boolean.TRUE.equals(STORED.get());
        STORED.remove();
        if (points != -1 || stored) {
            nativeDebit.add(player, points);
        }
    }

    @FunctionalInterface
    public interface PointDebit {
        void add(Player player, int points);
    }

    /**
     * Quotes first and executes only for a full quote. A plain FluidTank cannot accept a different amount between
     * the two calls on the server thread. If a handler still accepts a partial lot, that part is drained back so
     * nothing is stored without payment.
     */
    static int settle(IFluidHandler tank, FluidStack lot, Filler nativeFill) {
        int amount = lot.getAmount();
        if (nativeFill.fill(lot.copy(), FluidAction.SIMULATE) != amount) {
            return 0;
        }
        int accepted = nativeFill.fill(lot.copy(), FluidAction.EXECUTE);
        if (accepted == amount) {
            return amount;
        }
        if (accepted > 0) {
            tank.drain(lot.copyWithAmount(accepted), FluidAction.EXECUTE);
        }
        return 0;
    }
}
