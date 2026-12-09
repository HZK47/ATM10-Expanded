package dev.atmx.disenchantguard.mixin;

import dev.atmx.disenchantguard.DisenchantingRankGuard;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Dis-Enchanting Table 5.0.2 ships as a Forgix merged JAR. Its NeoForge classes are
 * relocated under the "neoforge." package prefix, so the target is named as a string and
 * the companion has no compile dependency on that JAR.
 *
 * <p>Every disenchanting path asks this one static method first: the manual
 * DisenchantingMenu.createResult (it resets the result slot when this returns false), both
 * input slots' mayPlace, DisenchantingTableMenu.canMoveIntoInputSlots and the optional
 * hopper-driven DisenchantingTableBlockEntity.tickServer. A refusal leaves the donor
 * untouched in the player's inventory or the input slot. No result is produced, so no book
 * or XP changes hands.
 */
@Mixin(targets = "neoforge.com.cursee.disenchanting_table.core.util.DisenchantmentHelper", remap = false)
abstract class DisenchantmentHelperMixin {
    @Inject(method = "canDisenchant(Lnet/minecraft/world/item/ItemStack;)Z", at = @At("HEAD"),
        cancellable = true, require = 1, allow = 1)
    private static void atmx$holdRestrictedDonor(ItemStack donor, CallbackInfoReturnable<Boolean> callback) {
        if (DisenchantingRankGuard.holdsDonor(donor)) {
            callback.setReturnValue(false);
        }
    }
}
