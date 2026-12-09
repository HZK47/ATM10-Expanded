package dev.atmx.seekerplague.mixin;

import atm10expanded.combat.PlagueProjectile;
import dev.atmx.seekerplague.SeekerDelivery;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = PlagueProjectile.class, remap = false)
abstract class NativePlagueImpactMixin {
    @Inject(method = "impact(Lnet/minecraft/world/entity/projectile/Projectile;Lnet/minecraft/world/damagesource/DamageSource;"
            + "Lnet/minecraft/world/entity/Entity;Lnet/minecraft/world/item/ItemStack;ZLjava/lang/Runnable;)V",
            at = @At("HEAD"), cancellable = true, require = 1, allow = 1)
    private static void atmx$offerPaidSeekerEffect(Projectile arrow, DamageSource source, Entity target, ItemStack weapon,
                                                   boolean acceptedDamage, Runnable effects, CallbackInfo callback) {
        if (SeekerDelivery.approve(arrow, source, target, weapon, acceptedDamage, effects)) callback.cancel();
    }
}
