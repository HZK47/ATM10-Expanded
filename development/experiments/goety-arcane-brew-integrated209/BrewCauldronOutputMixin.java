package dev.atmx.goetyarcane.mixin;

import com.Polarice3.Goety.common.effects.brew.BrewEffectInstance;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.atmx.goetyarcane.ArcaneBrewLimits;
import java.util.Collection;
import java.util.List;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(targets = "com.Polarice3.Goety.common.blocks.entities.BrewCauldronBlockEntity", remap = false)
abstract class BrewCauldronOutputMixin {
    @WrapOperation(method = "getBrew()Lnet/minecraft/world/item/ItemStack;", at = @At(value = "INVOKE",
        target = "Lcom/Polarice3/Goety/utils/BrewUtils;setCustomEffects(Lnet/minecraft/world/item/ItemStack;"
            + "Ljava/util/Collection;Ljava/util/Collection;)Lnet/minecraft/world/item/ItemStack;"),
        require = 1, allow = 1)
    private ItemStack atmx$capArcaneBrew(ItemStack brew, Collection<MobEffectInstance> effects,
                                       Collection<BrewEffectInstance> blockEffects, Operation<ItemStack> original) {
        // The pinned method passes a fresh ArrayList and reuses it for the native bottle color.
        ArcaneBrewLimits.clamp((List<MobEffectInstance>) effects);
        return original.call(brew, effects, blockEffects);
    }
}
