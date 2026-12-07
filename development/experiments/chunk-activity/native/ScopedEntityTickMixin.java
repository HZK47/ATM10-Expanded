package atm10expanded.activity.mixin;

import java.util.List;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;

import atm10expanded.activity.DimensionWakeGate;
import atm10expanded.activity.ScopedEntityTicks;
import net.minecraft.server.level.DistanceManager;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.util.profiling.ProfilerFiller;
import net.minecraft.world.TickRateManager;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.level.entity.EntityTickList;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.gen.Invoker;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = ServerLevel.class, remap = false)
abstract class ScopedEntityTickMixin {
    @Shadow @Final private EntityTickList entityTickList;
    @Unique private Entity atmx$scopedEntity;

    @Invoker("lambda$tick$2")
    protected abstract void atmx$nativeEntityTick(TickRateManager rate, ProfilerFiller profiler, Entity entity);

    @Redirect(method = "tick(Ljava/util/function/BooleanSupplier;)V", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/world/level/entity/EntityTickList;forEach(Ljava/util/function/Consumer;)V"),
            require = 1, allow = 1)
    private void atmx$addScopedEntities(EntityTickList list, Consumer<Entity> vanilla) {
        var level = (ServerLevel) (Object) this;
        var capture = ScopedEntityTicks.capture(level, false);
        list.forEach(vanilla);
        atmx$runScoped(ScopedEntityTicks.settle(level, list, capture, false), vanilla);
    }

    @Inject(method = "tick(Ljava/util/function/BooleanSupplier;)V", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/world/level/entity/PersistentEntitySectionManager;tick()V"),
            require = 1, allow = 1)
    private void atmx$runDormantEntities(BooleanSupplier hasTime, CallbackInfo callback) {
        var level = (ServerLevel) (Object) this;
        if (!((DimensionWakeGate.DormancyView) level).atmx$isDormant()) return;
        var capture = ScopedEntityTicks.capture(level, true);
        if (capture == null) return;
        atmx$runScoped(ScopedEntityTicks.settle(level, entityTickList, capture, true),
                entity -> atmx$nativeEntityTick(level.tickRateManager(), level.getProfiler(), entity));
    }

    @Redirect(method = "lambda$tick$2(Lnet/minecraft/world/TickRateManager;Lnet/minecraft/util/profiling/ProfilerFiller;Lnet/minecraft/world/entity/Entity;)V",
            at = @At(value = "INVOKE", target = "Lnet/minecraft/server/level/DistanceManager;inEntityTickingRange(J)Z"),
            require = 1, allow = 1)
    private boolean atmx$allowPaidEntity(DistanceManager manager, long chunk,
                                        TickRateManager rate, ProfilerFiller profiler, Entity entity) {
        return (atmx$scopedEntity == entity && entity.chunkPosition().toLong() == chunk)
                || manager.inEntityTickingRange(chunk);
    }

    @Unique
    private void atmx$runScoped(List<Entity> entities, Consumer<Entity> vanilla) {
        for (var entity : entities) {
            atmx$scopedEntity = entity;
            try {
                vanilla.accept(entity);
            } finally {
                atmx$scopedEntity = null;
            }
        }
    }
}
