package atm10expanded.xp.mixin;

import java.util.List;
import java.util.TreeMap;

import com.blamejared.clumps.helper.IClumpedOrb;
import com.blamejared.clumps.mixin.ExperienceOrbAccess;

import mob_grinding_utils.ModBlocks;
import mob_grinding_utils.tile.TileEntityAbsorptionHopper;
import net.minecraft.world.entity.ExperienceOrb;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction;
import net.neoforged.neoforge.fluids.capability.templates.FluidTank;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = TileEntityAbsorptionHopper.class, remap = false)
abstract class XPAbsorptionHopperMixin {
    @Shadow public FluidTank tank;
    @Shadow public abstract List<ExperienceOrb> getCaptureXP();

    @Inject(method = "captureDroppedXP()Z", at = @At("HEAD"), cancellable = true, require = 1, allow = 1)
    private void atmx$captureWholeOrbUnits(CallbackInfoReturnable<Boolean> result) {
        var orbs = getCaptureXP();
        result.setReturnValue(!orbs.isEmpty());
        if (orbs.isEmpty()) {
            return;
        }

        var orb = orbs.getFirst();
        // Clumps represents different orb denominations in the map. Its value already totals them.
        var grouped = (IClumpedOrb) orb;
        var remaining = new TreeMap<>(grouped.clumps$getClumpedMap());
        int millibucketsPerPoint = 20;
        int room = (tank.getCapacity() - tank.getFluidAmount()) / millibucketsPerPoint;
        int unusedRoom = room;
        for (var units = remaining.entrySet().iterator(); units.hasNext();) {
            var entry = units.next();
            int points = entry.getKey();
            int count = entry.getValue();
            if (points <= 0 || count <= 0) {
                return;
            }
            if (points > unusedRoom) {
                break;
            }
            int taken = Math.min(count, unusedRoom / points);
            unusedRoom -= taken * points;
            if (taken == count) {
                units.remove();
            } else {
                entry.setValue(count - taken);
            }
        }

        if (unusedRoom == room) {
            return;
        }
        var offered = new FluidStack(ModBlocks.FLUID_XP.get(), (room - unusedRoom) * millibucketsPerPoint);
        if (tank.fill(offered, FluidAction.SIMULATE) != offered.getAmount()) {
            return;
        }

        // This concrete tank uses the same validator and capacity for simulation and execution.
        tank.fill(offered, FluidAction.EXECUTE);
        if (remaining.isEmpty()) {
            orb.discard();
        } else {
            grouped.clumps$setClumpedMap(remaining);
            long count = remaining.values().stream().mapToLong(Integer::longValue).sum();
            ((ExperienceOrbAccess) orb).clumps$setCount((int) Math.min(count, Integer.MAX_VALUE));
        }
    }

    @Redirect(method = "lambda$serverTick$1(Lmob_grinding_utils/tile/TileEntityAbsorptionHopper;"
            + "Lnet/neoforged/neoforge/fluids/capability/IFluidHandler;)V",
            at = @At(value = "INVOKE", target = "Lnet/neoforged/neoforge/fluids/capability/templates/FluidTank;"
                    + "drain(Lnet/neoforged/neoforge/fluids/FluidStack;"
                    + "Lnet/neoforged/neoforge/fluids/capability/IFluidHandler$FluidAction;)"
                    + "Lnet/neoforged/neoforge/fluids/FluidStack;"),
            require = 1, allow = 1)
    private static FluidStack atmx$offerWithoutDraining(FluidTank source, FluidStack requested, FluidAction action) {
        return source.drain(requested, FluidAction.SIMULATE);
    }

    @Redirect(method = "lambda$serverTick$1(Lmob_grinding_utils/tile/TileEntityAbsorptionHopper;"
            + "Lnet/neoforged/neoforge/fluids/capability/IFluidHandler;)V",
            at = @At(value = "INVOKE", target = "Lnet/neoforged/neoforge/fluids/capability/IFluidHandler;"
                    + "fill(Lnet/neoforged/neoforge/fluids/FluidStack;"
                    + "Lnet/neoforged/neoforge/fluids/capability/IFluidHandler$FluidAction;)I"),
            require = 1, allow = 1)
    private static int atmx$transferAcceptedFluid(IFluidHandler destination, FluidStack offered, FluidAction action,
                                                  TileEntityAbsorptionHopper hopper, IFluidHandler output) {
        if (offered.isEmpty()) {
            return 0;
        }
        int accepted = destination.fill(offered, FluidAction.SIMULATE);
        if (accepted <= 0) {
            return 0;
        }

        var source = hopper.tank;
        var reserved = source.drain(offered.copyWithAmount(Math.min(accepted, offered.getAmount())), FluidAction.EXECUTE);
        if (reserved.isEmpty()) {
            return 0;
        }
        int transferred = destination.fill(reserved.copy(), action);
        if (transferred < reserved.getAmount()) {
            source.fill(reserved.copyWithAmount(reserved.getAmount() - transferred), FluidAction.EXECUTE);
        }
        return transferred;
    }
}
