package dev.atmx.rftoolsbossguard.mixin;

import dev.atmx.rftoolsbossguard.BossGuard;
import mcjty.rftoolsutility.modules.spawner.items.SyringeItem;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * RFTools Utility 1.21-7.0.13 fills a syringe in onLeftClickEntity with the id from findSelectedMobId and skips
 * every change when that id is null. Returning null for a #c:bosses entity therefore leaves the stack untouched.
 */
@Mixin(value = SyringeItem.class, remap = false)
public abstract class SyringeBossMixin {
    @Inject(method = "findSelectedMobId(Lnet/minecraft/world/entity/Entity;)Lnet/minecraft/resources/ResourceLocation;",
            at = @At("HEAD"), cancellable = true, require = 1)
    private void atmx$refuseBoss(Entity entity, CallbackInfoReturnable<ResourceLocation> cir) {
        if (BossGuard.isBoss(entity.getType())) {
            cir.setReturnValue(null);
        }
    }

    /** The client has no copy of this guard and fills its own stack; resend the server's unchanged inventory. */
    @Inject(method = "onLeftClickEntity(Lnet/minecraft/world/item/ItemStack;Lnet/minecraft/world/entity/player/Player;Lnet/minecraft/world/entity/Entity;)Z",
            at = @At("HEAD"), require = 1)
    private void atmx$resyncRefused(ItemStack stack, Player player, Entity entity, CallbackInfoReturnable<Boolean> cir) {
        if (player instanceof ServerPlayer server && entity instanceof LivingEntity && BossGuard.isBoss(entity.getType())) {
            server.containerMenu.sendAllDataToRemote();
        }
    }
}
