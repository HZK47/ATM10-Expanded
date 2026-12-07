package org.atm10expanded.anvils.mixin;

import dev.shadowsoffire.apothic_enchanting.ApothicEnchanting;
import java.util.ArrayList;
import net.minecraft.core.Holder;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.inventory.AnvilMenu;
import net.minecraft.world.inventory.ContainerLevelAccess;
import net.minecraft.world.inventory.DataSlot;
import net.minecraft.world.inventory.ItemCombinerMenu;
import net.minecraft.world.inventory.MenuType;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.enchantment.Enchantment;
import net.minecraft.world.item.enchantment.EnchantmentHelper;
import net.minecraft.world.level.block.AnvilBlock;
import net.minecraft.world.level.block.state.BlockState;
import org.atm10expanded.anvils.AnvilTier;
import org.atm10expanded.anvils.ProgressiveAnvils;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(value = AnvilMenu.class, remap = false)
abstract class AnvilMenuMixin extends ItemCombinerMenu {
    @Shadow @Final private DataSlot cost;

    protected AnvilMenuMixin(MenuType<?> type, int id, Inventory inventory, ContainerLevelAccess access) {
        super(type, id, inventory, access);
    }

    @Unique
    private AnvilTier atm10anvils$tier() {
        return access.evaluate((level, pos) -> {
            var block = level.getBlockState(pos).getBlock();
            return block instanceof ProgressiveAnvils.TieredAnvil tiered ? tiered.tier() : AnvilTier.IRON;
        }, AnvilTier.IRON);
    }

    @Redirect(method = "createResult", at = @At(value = "INVOKE",
        target = "Lnet/minecraft/world/item/enchantment/Enchantment;areCompatible(Lnet/minecraft/core/Holder;Lnet/minecraft/core/Holder;)Z"))
    private boolean atm10anvils$compatible(Holder<Enchantment> first, Holder<Enchantment> second) {
        return atm10anvils$tier().permitsPair(
            Enchantment.areCompatible(first, second), ProgressiveAnvils.permitsExceptionalPair(first, second));
    }

    @Redirect(method = "lambda$onTake$2", at = @At(value = "INVOKE",
        target = "Lnet/minecraft/world/level/block/AnvilBlock;damage(Lnet/minecraft/world/level/block/state/BlockState;)Lnet/minecraft/world/level/block/state/BlockState;"))
    private static BlockState atm10anvils$wear(BlockState state) {
        return state.getBlock() instanceof ProgressiveAnvils.TieredAnvil ? state : AnvilBlock.damage(state);
    }

    @Inject(method = "createResult", at = @At("RETURN"))
    private void atm10anvils$verifyResult(CallbackInfo ci) {
        if (player.level().isClientSide()) {
            return;
        }
        var result = resultSlots.getItem(0);
        if (result.isEmpty()) {
            return;
        }
        var left = EnchantmentHelper.getEnchantmentsForCrafting(inputSlots.getItem(0));
        var right = EnchantmentHelper.getEnchantmentsForCrafting(inputSlots.getItem(1));
        var output = EnchantmentHelper.getEnchantmentsForCrafting(result);
        var tier = atm10anvils$tier();

        for (var enchantment : left.keySet()) {
            if (output.getLevel(enchantment) < left.getLevel(enchantment)) {
                atm10anvils$reject("message.atm10anvils.preserve");
                return;
            }
        }
        for (var enchantment : right.keySet()) {
            int offered = right.getLevel(enchantment);
            int original = ProgressiveAnvils.originalMaximum(enchantment);
            int expanded = ApothicEnchanting.getEnchInfo(enchantment).getMaxLevel();
            if (offered > left.getLevel(enchantment) && offered > tier.maximumApplication(original, expanded)) {
                atm10anvils$reject("message.atm10anvils.locked");
                return;
            }
        }
        if (tier != AnvilTier.TRANSCENDENT) {
            var applied = new ArrayList<>(output.keySet());
            for (int first = 0; first < applied.size(); first++) {
                for (int second = first + 1; second < applied.size(); second++) {
                    var a = applied.get(first);
                    var b = applied.get(second);
                    if (ProgressiveAnvils.permitsExceptionalPair(a, b) && (left.getLevel(a) == 0 || left.getLevel(b) == 0)) {
                        atm10anvils$reject("message.atm10anvils.locked");
                        return;
                    }
                }
            }
        }
        long extra = 0;
        for (var enchantment : output.keySet()) {
            int applied = output.getLevel(enchantment);
            int previous = left.getLevel(enchantment);
            if (applied == previous) {
                continue;
            }
            int original = ProgressiveAnvils.originalMaximum(enchantment);
            int expanded = ApothicEnchanting.getEnchInfo(enchantment).getMaxLevel();
            if (!tier.allowsChange(previous, right.getLevel(enchantment), applied, original, expanded)) {
                atm10anvils$reject("message.atm10anvils.locked");
                return;
            }
            extra += AnvilTier.extraPoints(previous, applied, original);
        }
        int checkedCost = AnvilTier.levelCost(cost.get(), extra);
        if (checkedCost == 0) {
            atm10anvils$reject("message.atm10anvils.cost");
        } else if (checkedCost != cost.get()) {
            cost.set(checkedCost);
            broadcastChanges();
        }
    }

    @Unique
    private void atm10anvils$reject(String key) {
        resultSlots.setItem(0, ItemStack.EMPTY);
        cost.set(0);
        player.displayClientMessage(Component.translatable(key), true);
        broadcastChanges();
    }
}
