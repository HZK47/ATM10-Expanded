package dev.atmx.groundmace.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import com.llamalad7.mixinextras.sugar.Share;
import com.llamalad7.mixinextras.sugar.ref.LocalRef;
import dev.atmx.groundmace.GroundedMace;
import dev.atmx.groundmace.MaceControl;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(value = Player.class, remap = false)
abstract class GroundedMacePrimaryHitMixin {
    @WrapOperation(method = "attack(Lnet/minecraft/world/entity/Entity;)V", at = @At(value = "INVOKE",
        target = "Lnet/minecraft/world/entity/Entity;hurt(Lnet/minecraft/world/damagesource/DamageSource;F)Z"),
        require = 1, allow = 1)
    private boolean atmx$applyBracedImpact(Entity target, DamageSource source, float amount, Operation<Boolean> hurt,
                                          @Local(index = 3) ItemStack weapon, @Local(index = 6) float originalCharge,
                                          @Share("atmxMaceMastery") LocalRef<MaceControl.Contact> contact) {
        var player = (Player) (Object) this;
        float damage = GroundedMace.primaryDamage(player, target, source, amount, weapon, originalCharge);
        var before = MaceControl.capture(player, target, source, weapon, originalCharge, amount, damage);
        boolean accepted = hurt.call(target, source, damage);
        contact.set(MaceControl.afterPrimary(before, accepted));
        return accepted;
    }

    @WrapOperation(method = "attack(Lnet/minecraft/world/entity/Entity;)V", at = @At(value = "INVOKE",
        target = "Lnet/minecraft/world/item/ItemStack;hurtEnemy(Lnet/minecraft/world/entity/LivingEntity;Lnet/minecraft/world/entity/player/Player;)Z"),
        require = 1, allow = 1)
    private boolean atmx$observeDeliveredSmash(ItemStack item, LivingEntity target, Player attacker,
                                                Operation<Boolean> hurtEnemy,
                                                @Share("atmxMaceMastery") LocalRef<MaceControl.Contact> contact) {
        var capture = contact.get();
        boolean smash = MaceControl.isNativeSmash(capture, item, target, attacker);
        boolean accepted = hurtEnemy.call(item, target, attacker);
        if (smash && accepted) MaceControl.completeSmash(capture);
        return accepted;
    }
}
