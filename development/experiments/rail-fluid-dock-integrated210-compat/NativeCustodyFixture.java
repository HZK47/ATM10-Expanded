package dev.atmx.railfluidcustody;

import com.simibubi.create.content.contraptions.actors.psi.PortableFluidInterfaceBlockEntity;
import com.simibubi.create.content.fluids.tank.storage.FluidTankMountedStorage;
import com.simibubi.create.foundation.blockEntity.behaviour.BlockEntityBehaviour;
import com.simibubi.create.foundation.fluid.CombinedTankWrapper;
import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import static net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction.EXECUTE;
import static net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction.SIMULATE;

public final class NativeCustodyFixture {
    public static void main(String[] args) {
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();

        assertState(RailFluidDockBooking.validBookingMode(GameType.SURVIVAL)
                && !RailFluidDockBooking.validBookingMode(GameType.CREATIVE)
                && !RailFluidDockBooking.validBookingMode(GameType.ADVENTURE)
                && !RailFluidDockBooking.validBookingMode(GameType.SPECTATOR)
                && !RailFluidDockBooking.validBookingMode(null), "Only Survival qualifies for authenticated booking");

        var first = new Object();
        var second = new Object();
        var host = new Dock();
        var firstTank = new FluidTankMountedStorage.Handler(8_000, water(4_000));
        var secondTank = new FluidTankMountedStorage.Handler(8_000, water(2_000));
        var nativeHandler = interfaceFor(host, firstTank);
        var gate = new Binding();
        var old = gate.publish(first, nativeHandler);

        // An actual Create inspection before a command would leak its exact mounted tank object.
        var nativeAlias = nativeHandler.getFluidInTank(0);
        assertState(nativeAlias == firstTank.getFluid(), "Native negative control requires the actual mutable alias");
        nativeAlias.setAmount(3_750);
        assertState(firstTank.getFluidAmount() == 3_750, "Native alias changes real cargo without a transfer");
        firstTank.setFluid(water(4_000));

        assertState(old.getTanks() == 0 && old.getFluidInTank(0).isEmpty() && old.fill(water(100), EXECUTE) == 0,
                "Early publication waits for the real binding");
        gate.carrier = first;
        var seen = old.getFluidInTank(0);
        assertState(seen != firstTank.getFluid() && seen.getFluid() == Fluids.WATER && seen.getAmount() == 4_000,
                "The valid view reports an independent exact snapshot");
        seen.setAmount(500);
        assertState(firstTank.getFluidAmount() == 4_000, "Open view inspection cannot change native cargo");

        host.setTimer(0);
        assertState(old.fill(water(1_000), EXECUTE) == 0, "Native disconnected fill still denied");
        host.setTimer(8);
        host.drainAllowed = false;
        assertState(old.drain(1_000, EXECUTE).isEmpty(), "Native drain gate still denies a blocked host");
        host.drainAllowed = true;
        assertState(old.drain(new FluidStack(Fluids.LAVA, 1_000), EXECUTE).isEmpty(),
                "Native drain identity cannot be confused with another fluid");
        assertState(old.drain(water(1_000), SIMULATE).getAmount() == 1_000 && firstTank.getFluidAmount() == 4_000
                && host.transfers == 0, "Native simulation quotes without a debit or keepalive");
        var fluid = old.drain(1_000, EXECUTE);
        assertState(fluid.getAmount() == 1_000 && firstTank.getFluidAmount() == 3_000 && host.transfers == 1,
                "Actual native drain debits once and calls keepalive");
        fluid.setAmount(400);
        assertState(firstTank.getFluidAmount() == 3_000, "Native drained output is already detached");
        assertState(old.fill(water(6_000), SIMULATE) == 5_000 && firstTank.getFluidAmount() == 3_000
                && host.transfers == 1, "Simulated fill preserves native capacity");
        assertState(old.fill(water(6_000), EXECUTE) == 5_000 && firstTank.getFluidAmount() == 8_000
                && host.transfers == 2, "Real fill preserves partial acceptance and keepalive");

        gate.claimApproved = false;
        assertState(old.drain(1_000, SIMULATE).isEmpty() && old.drain(water(1_000), EXECUTE).isEmpty()
                && old.getTankCapacity(0) == 0 && !old.isFluidValid(0, water(1_000)) && host.transfers == 2,
                "Closing authorization blocks reads and both drain signatures before native delegation");
        seen.setAmount(1_000);
        assertState(firstTank.getFluidAmount() == 8_000, "Cached snapshot cannot mutate cargo after authorization closes");
        gate.claimApproved = true;
        gate.carrier = second;
        var replacement = gate.publish(second, interfaceFor(host, secondTank));
        assertState(old.getFluidInTank(0).isEmpty() && old.getTanks() == 0
                && old.fill(water(1_000), EXECUTE) == 0 && replacement.getFluidInTank(0).getAmount() == 2_000,
                "A replaced view cannot read or write the departed carrier");
        gate.carrier = null;
        assertState(replacement.drain(20, EXECUTE).isEmpty() && secondTank.getFluidAmount() == 2_000,
                "A disconnected view cannot transfer");
        System.out.println("PASS exact native fluid handler, live-alias negative control, Survival modes, native capacity and keepalive, stale and closed views");
    }

    private static FluidStack water(int amount) {
        return new FluidStack(Fluids.WATER, amount);
    }

    private static IFluidHandler interfaceFor(Dock dock, FluidTankMountedStorage.Handler tank) {
        return dock.new InterfaceFluidHandler(new CombinedTankWrapper(tank));
    }

    private static void assertState(boolean valid, String operation) {
        if (!valid) throw new AssertionError(operation);
    }

    private static final class Dock extends PortableFluidInterfaceBlockEntity {
        int transfers;
        boolean drainAllowed;

        Dock() {
            super(BlockEntityType.CHEST, BlockPos.ZERO, Blocks.CHEST.defaultBlockState());
        }

        @Override public void addBehaviours(List<BlockEntityBehaviour> list) {}
        @Override protected Integer getTransferTimeout() { return 20; }
        @Override public boolean canTransfer() { return drainAllowed; }
        @Override public void onContentTransferred() { transfers++; }

        void setTimer(int ticks) {
            transferTimer = ticks;
        }
    }

    private static final class Binding {
        Object carrier;
        boolean claimApproved = true;
        LinkedFluidHandler current;

        LinkedFluidHandler publish(Object vehicle, IFluidHandler delegate) {
            current = new LinkedFluidHandler(delegate, view -> view == current && carrier == vehicle && claimApproved);
            return current;
        }
    }
}
