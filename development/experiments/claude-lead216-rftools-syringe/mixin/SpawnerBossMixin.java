package dev.atmx.rftoolsbossguard.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.rftoolsbossguard.BossGuard;
import mcjty.rftoolsutility.modules.spawner.blocks.SpawnerTileEntity;
import mcjty.rftoolsutility.modules.spawner.data.SpawnerData;
import mcjty.rftoolsutility.modules.spawner.data.SyringeData;
import net.minecraft.resources.ResourceLocation;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

/**
 * The RFTools Spawner treats a null mob id as "no mob": testSyringe clears its matter and records nothing,
 * addMatter refuses matter, and tickServer returns before spending energy or matter. Reporting a #c:bosses id as
 * null closes the syringe route and also any spawner whose stored data or item component already names a boss.
 */
@Mixin(value = SpawnerTileEntity.class, remap = false)
public abstract class SpawnerBossMixin {
    private static final String SYRINGE_MOB =
            "Lmcjty/rftoolsutility/modules/spawner/data/SyringeData;mob()Lnet/minecraft/resources/ResourceLocation;";
    private static final String SPAWNER_MOB =
            "Lmcjty/rftoolsutility/modules/spawner/data/SpawnerData;mob()Lnet/minecraft/resources/ResourceLocation;";

    @WrapOperation(method = "testSyringe()V", at = @At(value = "INVOKE", target = SYRINGE_MOB), require = 1, allow = 1)
    private ResourceLocation atmx$syringeMob(SyringeData data, Operation<ResourceLocation> original) {
        ResourceLocation mob = original.call(data);
        return BossGuard.isBoss(mob) ? null : mob;
    }

    @WrapOperation(method = "tickServer()V", at = @At(value = "INVOKE", target = SPAWNER_MOB), require = 1, allow = 1)
    private ResourceLocation atmx$spawnMob(SpawnerData data, Operation<ResourceLocation> original) {
        ResourceLocation mob = original.call(data);
        return BossGuard.isBoss(mob) ? null : mob;
    }

    @WrapOperation(method = "addMatter(Lnet/minecraft/world/item/ItemStack;IF)Z", at = @At(value = "INVOKE", target = SPAWNER_MOB),
            require = 1, allow = 1)
    private ResourceLocation atmx$matterMob(SpawnerData data, Operation<ResourceLocation> original) {
        ResourceLocation mob = original.call(data);
        return BossGuard.isBoss(mob) ? null : mob;
    }
}
