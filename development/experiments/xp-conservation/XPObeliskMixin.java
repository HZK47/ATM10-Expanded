package atm10expanded.xp.mixin;

import com.enderio.enderio.content.machines.obelisks.xp.XPObeliskBlockEntity;
import com.enderio.enderio.foundation.io.fluid.MachineFluidTank;
import net.neoforged.neoforge.fluids.FluidStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyArg;

@Mixin(value = XPObeliskBlockEntity.class, remap = false)
abstract class XPObeliskMixin {
    @Shadow public abstract MachineFluidTank getFluidTank();

    @ModifyArg(method = "removePlayerXp(Lnet/minecraft/world/entity/player/Player;J)V",
            at = @At(value = "INVOKE", target = "Lcom/enderio/enderio/foundation/io/fluid/TankAccess;"
                    + "fill(Lcom/enderio/enderio/foundation/attachment/FluidTankUser;"
                    + "Lnet/neoforged/neoforge/fluids/FluidStack;"
                    + "Lnet/neoforged/neoforge/fluids/capability/IFluidHandler$FluidAction;)I"),
            index = 1, require = 1, allow = 1)
    private FluidStack atmx$depositWholePoints(FluidStack offered) {
        var tank = getFluidTank();
        int available = tank.getCapacity() - tank.getFluidAmount();
        return offered.copyWithAmount(Math.min(offered.getAmount(), wholePointFluid(available)));
    }

    @ModifyArg(method = "addPlayerXp(Lnet/minecraft/world/entity/player/Player;J)V",
            at = @At(value = "INVOKE", target = "Lcom/enderio/enderio/foundation/io/fluid/TankAccess;"
                    + "drain(Lcom/enderio/enderio/foundation/attachment/FluidTankUser;"
                    + "ILnet/neoforged/neoforge/fluids/capability/IFluidHandler$FluidAction;)"
                    + "Lnet/neoforged/neoforge/fluids/FluidStack;"),
            index = 1, require = 1, allow = 1)
    private int atmx$withdrawWholePoints(int requested) {
        return Math.min(requested, wholePointFluid(getFluidTank().getFluidAmount()));
    }

    private static int wholePointFluid(int millibuckets) {
        // Ender IO 8.2.13 uses 20 mB per point for both player actions.
        return millibuckets - millibuckets % 20;
    }
}
