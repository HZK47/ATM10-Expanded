package dev.atmx.sinktank.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.sinktank.SinkTankSettlement;
import mob_grinding_utils.tile.TileEntitySinkTank;
import net.minecraft.world.entity.player.Player;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction;
import net.neoforged.neoforge.fluids.capability.templates.FluidTank;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/** captureDroppedXP has exactly one tank fill and one addPlayerXP call; the build verifies both. */
@Mixin(value = TileEntitySinkTank.class, remap = false)
abstract class SinkTankCaptureMixin {
    @WrapOperation(method = "captureDroppedXP", at = @At(value = "INVOKE",
        target = "Lnet/neoforged/neoforge/fluids/capability/templates/FluidTank;fill(Lnet/neoforged/neoforge/fluids/FluidStack;Lnet/neoforged/neoforge/fluids/capability/IFluidHandler$FluidAction;)I"),
        require = 1, allow = 1)
    private int atmx$storeWholeLot(FluidTank tank, FluidStack lot, FluidAction action, Operation<Integer> original) {
        return SinkTankSettlement.depositWholeLot(tank, lot, action, (stack, act) -> original.call(tank, stack, act));
    }

    @WrapOperation(method = "captureDroppedXP", at = @At(value = "INVOKE",
        target = "Lmob_grinding_utils/tile/TileEntitySinkTank;addPlayerXP(Lnet/minecraft/world/entity/player/Player;I)V"),
        require = 1, allow = 1)
    private void atmx$debitAfterStore(Player player, int points, Operation<Void> original) {
        SinkTankSettlement.debitAfterStore(player, points, (who, amount) -> original.call(who, amount));
    }
}
