package dev.atmx.coolantcustody.mixin;

import dev.atmx.stellar.commissioning.StellarCoolantHold;
import es.degrassi.mmreborn.common.manager.handler.slot.HybridTank;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.material.Fluid;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/** Seals a staged coolant HybridTank against external overfill, drain, or recipe mutation until verified release. */
@Mixin(value = HybridTank.class, remap = false)
abstract class CoolantHybridTankCustodyMixin {
    @Inject(method = "getFluid()Lnet/neoforged/neoforge/fluids/FluidStack;", at = @At("RETURN"), cancellable = true, require = 1)
    private void atmx$protectCoolantView(CallbackInfoReturnable<FluidStack> result) {
        if (StellarCoolantHold.attached((HybridTank) (Object) this)) {
            result.setReturnValue(result.getReturnValue().copy());
        }
    }

    @Inject(method = "getFluidInTank(I)Lnet/neoforged/neoforge/fluids/FluidStack;", at = @At("RETURN"), cancellable = true, require = 1)
    private void atmx$protectCoolantSlotView(int slot, CallbackInfoReturnable<FluidStack> result) {
        if (StellarCoolantHold.attached((HybridTank) (Object) this)) {
            result.setReturnValue(result.getReturnValue().copy());
        }
    }

    @Inject(method = "fill(Lnet/neoforged/neoforge/fluids/FluidStack;Lnet/neoforged/neoforge/fluids/capability/IFluidHandler$FluidAction;)I",
            at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$guardStagedCoolantFill(FluidStack fluid, FluidAction action, CallbackInfoReturnable<Integer> result) {
        var slot = (HybridTank) (Object) this;
        if (StellarCoolantHold.attached(slot) && !StellarCoolantHold.allowsFill(slot, fluid, action)) {
            result.setReturnValue(0);
        }
    }

    @Inject(method = "drain(ILnet/neoforged/neoforge/fluids/capability/IFluidHandler$FluidAction;)"
                   + "Lnet/neoforged/neoforge/fluids/FluidStack;", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$holdStagedCoolantDrain(int amount, FluidAction action, CallbackInfoReturnable<FluidStack> result) {
        if (StellarCoolantHold.attached((HybridTank) (Object) this)) {
            result.setReturnValue(FluidStack.EMPTY);
        }
    }

    @Inject(method = "recipeExtract(J)V", at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$holdCoolantRecipeExtract(long amount, CallbackInfo callback) {
        if (StellarCoolantHold.attached((HybridTank) (Object) this)) {
            callback.cancel();
        }
    }

    @Inject(method = "recipeInsert(Lnet/minecraft/world/level/material/Fluid;JLnet/minecraft/nbt/CompoundTag;)V",
            at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$holdCoolantRecipeInsert(Fluid fluid, long amount, CompoundTag data, CallbackInfo callback) {
        if (StellarCoolantHold.attached((HybridTank) (Object) this)) {
            callback.cancel();
        }
    }
}
