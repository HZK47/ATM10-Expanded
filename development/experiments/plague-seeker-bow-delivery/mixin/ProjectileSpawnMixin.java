package dev.atmx.seekerplague.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import dev.atmx.seekerplague.SeekerDelivery;
import java.util.List;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ProjectileWeaponItem;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(value = ProjectileWeaponItem.class, remap = false)
abstract class ProjectileSpawnMixin {
    @WrapOperation(method = "shoot", at = @At(value = "INVOKE",
            target = "Lnet/minecraft/server/level/ServerLevel;addFreshEntity(Lnet/minecraft/world/entity/Entity;)Z"),
            require = 1, allow = 1)
    private boolean atmx$witnessSeekerSpawn(ServerLevel level, Entity entity, Operation<Boolean> next,
                                          @Local(argsOnly = true, index = 2) LivingEntity player,
                                          @Local(argsOnly = true, index = 4) ItemStack bow,
                                          @Local(argsOnly = true, index = 5) List<ItemStack> ammo,
                                          @Local(argsOnly = true, index = 8) boolean fullDraw,
                                          @Local(index = 14) int index) {
        boolean added = next.call(level, entity);
        SeekerDelivery.spawned(level, entity, player, bow, ammo, index, fullDraw, added);
        return added;
    }
}
