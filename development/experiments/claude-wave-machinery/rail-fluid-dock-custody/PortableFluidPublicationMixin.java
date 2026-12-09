package dev.atmx.railfluidcustody.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import com.simibubi.create.content.contraptions.Contraption;
import com.simibubi.create.content.contraptions.actors.psi.PortableFluidInterfaceBlockEntity;
import com.simibubi.create.content.contraptions.actors.psi.PortableStorageInterfaceBlockEntity;
import com.simibubi.create.content.trains.entity.CarriageContraptionEntity;
import dev.atmx.railfluidcustody.LinkedFluidHandler;
import dev.atmx.railfluidcustody.RailFluidDockBooking;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import org.objectweb.asm.Opcodes;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Binds each fluid capability that Create 6.0.10 publishes in
 * PortableFluidInterfaceBlockEntity.startTransferringTo to the exact carrier that supplied it.
 *
 * Native order: put the new InterfaceFluidHandler in `capability`, invalidate the capability,
 * then call the parent, which records `connectedEntity`. Capability users that react to the
 * invalidation would otherwise see the new handler before the carrier is recorded. On the
 * server the invalidation is moved to the end of the method. The client keeps native order.
 * Unlike the item interface, the native fluid path sends no neighbor update, and none is added.
 */
@Mixin(value = PortableFluidInterfaceBlockEntity.class, remap = false)
abstract class PortableFluidPublicationMixin extends PortableStorageInterfaceBlockEntity {
    @Shadow protected IFluidHandler capability;

    @Shadow protected abstract void invalidateCapability();

    protected PortableFluidPublicationMixin(BlockEntityType<?> type, BlockPos position, BlockState state) {
        super(type, position, state);
    }

    @WrapOperation(method = "startTransferringTo(Lcom/simibubi/create/content/contraptions/Contraption;F)V",
        at = @At(value = "FIELD", opcode = Opcodes.PUTFIELD,
            target = "Lcom/simibubi/create/content/contraptions/actors/psi/PortableFluidInterfaceBlockEntity;"
                + "capability:Lnet/neoforged/neoforge/fluids/capability/IFluidHandler;"),
        require = 1, allow = 1)
    private void atmx$bindPublishedFluid(PortableFluidInterfaceBlockEntity host, IFluidHandler nativeHandler,
            Operation<Void> original, @Local(index = 1, argsOnly = true) Contraption source) {
        var carrier = source.entity;
        original.call(host, new LinkedFluidHandler(nativeHandler, view -> atmx$matches(view, carrier)));
    }

    @WrapOperation(method = "startTransferringTo(Lcom/simibubi/create/content/contraptions/Contraption;F)V",
        at = @At(value = "INVOKE", target = "Lcom/simibubi/create/content/contraptions/actors/psi/"
            + "PortableFluidInterfaceBlockEntity;invalidateCapability()V"), require = 1, allow = 1)
    private void atmx$deferCapabilityNotice(PortableFluidInterfaceBlockEntity host, Operation<Void> original) {
        if (!(getLevel() instanceof ServerLevel)) {
            original.call(host);
        }
    }

    @Inject(method = "startTransferringTo(Lcom/simibubi/create/content/contraptions/Contraption;F)V",
        at = @At("RETURN"), require = 1, allow = 1)
    private void atmx$notifyAfterCarrierBinding(Contraption source, float distance, CallbackInfo callback) {
        if (getLevel() instanceof ServerLevel) {
            invalidateCapability();
        }
    }

    @Unique
    private boolean atmx$matches(LinkedFluidHandler view, Entity carrier) {
        if (capability != view || carrier == null || connectedEntity != carrier || isRemoved()
            || !(getLevel() instanceof ServerLevel world) || !world.getServer().isSameThread()
            || !carrier.isAlive() || carrier.level() != world) {
            return false;
        }
        // Non-rail contraptions keep native behavior apart from the stale-view check above.
        return !(carrier instanceof CarriageContraptionEntity carriage)
            || RailFluidDockBooking.permits((PortableFluidInterfaceBlockEntity) (Object) this, carriage);
    }
}
