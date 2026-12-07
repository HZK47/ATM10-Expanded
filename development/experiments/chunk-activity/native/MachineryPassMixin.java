package atm10expanded.activity.mixin;

import java.util.ArrayList;
import java.util.List;

import atm10expanded.activity.ScopedMachineTicks;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.entity.TickingBlockEntity;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = Level.class, remap = false)
abstract class MachineryPassMixin implements ScopedMachineTicks.NativeTicker {
    @Shadow protected abstract void tickBlockEntities();
    @Shadow @Final protected List<TickingBlockEntity> blockEntityTickers;
    @Shadow @Final private List<TickingBlockEntity> pendingBlockEntityTickers;
    @Shadow @Final private ArrayList<BlockEntity> freshBlockEntities;
    @Shadow @Final private ArrayList<BlockEntity> pendingFreshBlockEntities;

    @Unique private static final int ATMX_MAX_DORMANT_SCAN = 4096;

    @Unique private ScopedMachineTicks.Pass atmx$machineryPass;

    @Inject(method = "tickBlockEntities", at = @At("HEAD"), require = 1)
    private void atmx$beginMachineryPass(CallbackInfo callback) {
        if (atmx$machineryPass == null && (Object) this instanceof ServerLevel level) {
            atmx$machineryPass = ScopedMachineTicks.begin(level, false, true);
        }
    }

    @Inject(method = "tickBlockEntities", at = @At("RETURN"), require = 1)
    private void atmx$endMachineryPass(CallbackInfo callback) {
        atmx$machineryPass = null;
    }

    @Redirect(method = "tickBlockEntities", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/world/level/Level;shouldTickBlocksAt(Lnet/minecraft/core/BlockPos;)Z"),
            require = 1, allow = 1)
    private boolean atmx$selectMachines(Level level, BlockPos pos) {
        return atmx$allowsPaidMachine(pos)
                || ((atmx$machineryPass == null || !atmx$machineryPass.onlySelected()) && level.shouldTickBlocksAt(pos));
    }

    @Override
    public boolean atmx$allowsPaidMachine(BlockPos pos) {
        return atmx$machineryPass != null && atmx$machineryPass.allows(pos)
                && (Object) this instanceof ServerLevel level
                && ScopedMachineTicks.compatible(level.getBlockEntity(pos));
    }

    @Override
    public void atmx$tickDormantMachinery() {
        if (!((Object) this instanceof ServerLevel level)) return;
        long entries = (long) blockEntityTickers.size() + pendingBlockEntityTickers.size()
                + freshBlockEntities.size() + pendingFreshBlockEntities.size();
        var pass = ScopedMachineTicks.begin(level, true, entries <= ATMX_MAX_DORMANT_SCAN);
        if (pass == null) return;

        // The native on-load queue runs before ticker eligibility checks. Keep unselected callbacks pending.
        var heldFresh = atmx$holdUnselected(freshBlockEntities, pass);
        var heldPending = atmx$holdUnselected(pendingFreshBlockEntities, pass);
        atmx$machineryPass = pass;
        try {
            tickBlockEntities();
        } finally {
            freshBlockEntities.addAll(0, heldFresh);
            pendingFreshBlockEntities.addAll(0, heldPending);
            atmx$machineryPass = null;
        }
    }

    @Unique
    private static List<BlockEntity> atmx$holdUnselected(List<BlockEntity> queue, ScopedMachineTicks.Pass pass) {
        if (queue.isEmpty()) return List.of();
        var held = new ArrayList<BlockEntity>();
        queue.removeIf(entity -> !pass.allows(entity.getBlockPos()) && held.add(entity));
        return held;
    }
}
