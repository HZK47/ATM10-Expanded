package dev.atmx.seekerplague.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.seekerplague.SeekerDelivery;
import java.util.List;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.BowItem;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(value = BowItem.class, remap = false)
abstract class BowDrawMixin {
    @WrapOperation(method = "releaseUsing", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/item/BowItem;draw("
            + "Lnet/minecraft/world/item/ItemStack;Lnet/minecraft/world/item/ItemStack;"
            + "Lnet/minecraft/world/entity/LivingEntity;)Ljava/util/List;"), require = 1, allow = 1)
    private List<ItemStack> atmx$witnessSeekerArrowDebit(ItemStack bow, ItemStack ammo, LivingEntity player,
                                                        Operation<List<ItemStack>> next) {
        return SeekerDelivery.draw(bow, ammo, player, () -> next.call(bow, ammo, player));
    }
}
