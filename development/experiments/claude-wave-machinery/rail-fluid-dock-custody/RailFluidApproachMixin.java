package dev.atmx.railfluidcustody.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import com.simibubi.create.AllBlocks;
import com.simibubi.create.content.contraptions.actors.psi.PortableStorageInterfaceBlockEntity;
import com.simibubi.create.content.contraptions.actors.psi.PortableStorageInterfaceMovement;
import com.simibubi.create.content.contraptions.behaviour.MovementContext;
import com.simibubi.create.content.trains.entity.CarriageContraption;
import com.simibubi.create.content.trains.entity.CarriageContraptionEntity;
import dev.atmx.railfluidcustody.RailFluidDockBooking;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.state.BlockState;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.gen.Invoker;
import org.spongepowered.asm.mixin.injection.At;

/**
 * Gates the first attachment and each continued attachment of a train-mounted Portable Fluid
 * Interface. It covers only Create's own fluid interface block on a train carriage. Item
 * interfaces, the Railways fuel interface and non-rail contraptions pass through to the next
 * wrapper or to the native call. The packaged item booking (atmxrailitemcustody 0.1.1) wraps the
 * same two call sites for item interfaces. MixinExtras chains both wrappers, and each handles
 * only its own block type.
 */
@Mixin(value = PortableStorageInterfaceMovement.class, remap = false)
abstract class RailFluidApproachMixin {
    @Invoker("getStationaryInterfaceAt")
    protected abstract PortableStorageInterfaceBlockEntity atmx$nativeFluidPort(Level world, BlockPos position,
                                                                               BlockState movingBlock, Direction facing);

    @WrapOperation(method = "findInterface(Lcom/simibubi/create/content/contraptions/behaviour/MovementContext;Lnet/minecraft/core/BlockPos;)Z",
        at = @At(value = "INVOKE", target = "Lcom/simibubi/create/content/contraptions/actors/psi/PortableStorageInterfaceMovement;"
            + "findStationaryInterface(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;"
            + "Lnet/minecraft/world/level/block/state/BlockState;Lnet/minecraft/core/Direction;)"
            + "Lcom/simibubi/create/content/contraptions/actors/psi/PortableStorageInterfaceBlockEntity;"),
        require = 1, allow = 1)
    private PortableStorageInterfaceBlockEntity atmx$findBookedFluidPort(PortableStorageInterfaceMovement movement,
            Level level, BlockPos position, BlockState movingBlock, Direction facing,
            Operation<PortableStorageInterfaceBlockEntity> original, @Local(index = 1, argsOnly = true) MovementContext context) {
        if (!atmx$isRailFluid(context, movingBlock)) {
            return original.call(movement, level, position, movingBlock, facing);
        }
        // Same two-cell search as the native findStationaryInterface, restricted to permitted ports.
        for (int offset = 0; offset < 2; offset++) {
            var port = atmx$bookedFluidPort(context, level, position.relative(facing, offset), movingBlock, facing);
            if (port != null) {
                return port;
            }
        }
        return null;
    }

    @WrapOperation(method = "tick(Lcom/simibubi/create/content/contraptions/behaviour/MovementContext;)V",
        at = @At(value = "INVOKE", target = "Lcom/simibubi/create/content/contraptions/actors/psi/PortableStorageInterfaceMovement;"
            + "getStationaryInterfaceAt(Lnet/minecraft/world/level/Level;Lnet/minecraft/core/BlockPos;"
            + "Lnet/minecraft/world/level/block/state/BlockState;Lnet/minecraft/core/Direction;)"
            + "Lcom/simibubi/create/content/contraptions/actors/psi/PortableStorageInterfaceBlockEntity;"),
        require = 1, allow = 1)
    private PortableStorageInterfaceBlockEntity atmx$retainBookedFluidPort(PortableStorageInterfaceMovement movement,
            Level level, BlockPos position, BlockState movingBlock, Direction facing,
            Operation<PortableStorageInterfaceBlockEntity> original, @Local(index = 1, argsOnly = true) MovementContext context) {
        return atmx$isRailFluid(context, movingBlock) ? atmx$bookedFluidPort(context, level, position, movingBlock, facing)
            : original.call(movement, level, position, movingBlock, facing);
    }

    @Unique
    private PortableStorageInterfaceBlockEntity atmx$bookedFluidPort(MovementContext context, Level level, BlockPos position,
                                                                     BlockState movingBlock, Direction facing) {
        if (!(level instanceof ServerLevel server) || !(context.contraption.entity instanceof CarriageContraptionEntity carriage)) {
            return null;
        }
        var port = RailFluidDockBooking.ordinaryPort(server, position);
        return port != null && RailFluidDockBooking.permits(port, carriage)
            && atmx$nativeFluidPort(level, position, movingBlock, facing) == port ? port : null;
    }

    @Unique
    private static boolean atmx$isRailFluid(MovementContext context, BlockState movingBlock) {
        return context.contraption instanceof CarriageContraption && AllBlocks.PORTABLE_FLUID_INTERFACE.has(movingBlock);
    }
}
