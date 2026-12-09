package dev.atmx.sinktank;

import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction;
import net.neoforged.neoforge.fluids.capability.templates.FluidTank;

/** Detached input and output deltas with genuine NeoForge FluidTank instances. Water stands in for MGU XP fluid. */
public final class SinkTankFixture {
    private static int checked;
    private static int points;
    private static int debits;

    public static void main(String[] args) {
        // Empty mod list so vanilla feature flags bootstrap outside FML, as the AE2 settlement fixture does.
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();

        var empty = new FluidTank(32000);
        points = 3;
        capture(empty);
        check(empty.getFluidAmount() == 20 && points == 2 && debits == 1, "empty tank stores one lot and takes one point");

        var foreign = new FluidTank(32000);
        foreign.fill(new FluidStack(Fluids.LAVA, 100), FluidAction.EXECUTE);
        points = 5;
        debits = 0;
        for (int i = 0; i < 50; i++) {
            capture(foreign);
        }
        check(points == 5 && debits == 0 && foreign.getFluid().is(Fluids.LAVA) && foreign.getFluidAmount() == 100,
            "a tank holding another fluid never drains the player (native would take all 5 points)");

        var nearlyFull = new FluidTank(32000);
        nearlyFull.fill(new FluidStack(Fluids.WATER, 31990), FluidAction.EXECUTE);
        points = 4;
        debits = 0;
        capture(nearlyFull);
        check(points == 4 && debits == 0 && nearlyFull.getFluidAmount() == 31990,
            "a partial lot is neither stored nor paid (native stores 10 mB for a 20 mB point)");

        var exactRoom = new FluidTank(32000);
        exactRoom.fill(new FluidStack(Fluids.WATER, 31980), FluidAction.EXECUTE);
        points = 4;
        capture(exactRoom);
        capture(exactRoom);
        check(points == 3 && exactRoom.getFluidAmount() == 32000, "the last whole lot fits; the full tank then refuses");

        var shortExecute = new FluidTank(32000) {
            @Override
            public int fill(FluidStack resource, FluidAction action) {
                return action.simulate() ? super.fill(resource, action) : super.fill(resource.copyWithAmount(7), action);
            }
        };
        points = 2;
        debits = 0;
        capture(shortExecute);
        check(points == 2 && debits == 0 && shortExecute.isEmpty(),
            "a receiver accepting less on EXECUTE than it quoted is rolled back and not paid");

        var simulated = new FluidTank(32000);
        int quoted = SinkTankSettlement.depositWholeLot(simulated, lot(), FluidAction.SIMULATE, simulated::fill);
        check(quoted == 20 && simulated.isEmpty(), "a SIMULATE request keeps native behavior");

        points = 9;
        debits = 0;
        SinkTankSettlement.debitAfterStore(null, -1, (player, amount) -> { points += amount; debits++; });
        check(points == 9 && debits == 0, "a debit without a stored lot in this capture is skipped");
        var once = new FluidTank(32000);
        SinkTankSettlement.depositWholeLot(once, lot(), FluidAction.EXECUTE, once::fill);
        SinkTankSettlement.debitAfterStore(null, -1, (player, amount) -> { points += amount; debits++; });
        SinkTankSettlement.debitAfterStore(null, -1, (player, amount) -> { points += amount; debits++; });
        check(points == 8 && debits == 1 && once.getFluidAmount() == 20, "one stored lot pays exactly one point once");
        SinkTankSettlement.debitAfterStore(null, 3, (player, amount) -> { points += amount; debits++; });
        check(points == 11, "other addPlayerXP amounts pass through unchanged");

        System.out.println("PASS " + checked + " detached Sink Tank whole-lot settlement assertions");
    }

    /** Mirrors one native capture: one fill, then one addPlayerXP(player, -1), both routed through the module. */
    private static void capture(FluidTank tank) {
        if (points <= 0 || tank.getFluidAmount() >= tank.getCapacity()) {
            return;
        }
        SinkTankSettlement.depositWholeLot(tank, lot(), FluidAction.EXECUTE, tank::fill);
        SinkTankSettlement.debitAfterStore(null, -1, (player, amount) -> { points += amount; debits++; });
    }

    private static FluidStack lot() {
        return new FluidStack(Fluids.WATER, SinkTankSettlement.POINT_MB);
    }

    private static void check(boolean result, String scenario) {
        if (!result) {
            throw new AssertionError(scenario);
        }
        checked++;
    }
}
