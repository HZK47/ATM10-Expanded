package dev.atmx.kineticplague.mixin;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import com.llamalad7.mixinextras.sugar.Local;
import com.notunanancyowen.spears.components.PiercingWeapon;
import com.notunanancyowen.spears.neoforge.SpearsNeoForge;
import com.notunanancyowen.spears.packets.PlayerStabC2SPacket;
import dev.atmx.kineticplague.KineticPlague;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.level.Level;
import net.neoforged.neoforge.network.handling.IPayloadContext;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;

@Mixin(value = SpearsNeoForge.class, remap = false)
abstract class SpearJabAuthorityMixin {
    private static final String HANDLER = "lambda$registerPayloads$14("
        + "Lcom/notunanancyowen/spears/packets/PlayerStabC2SPacket;"
        + "Lnet/neoforged/neoforge/network/handling/IPayloadContext;)V";

    @WrapOperation(method = HANDLER, at = @At(value = "INVOKE", target =
        "Lcom/notunanancyowen/spears/packets/PlayerStabC2SPacket;"
        + "getEntity(Lnet/minecraft/world/level/Level;)Lnet/minecraft/world/entity/Entity;"),
        require = 1, allow = 1)
    private static Entity atmx$bindActionToSender(PlayerStabC2SPacket packet, Level level, Operation<Entity> original,
                                                  @Local(argsOnly = true, index = 1) IPayloadContext context) {
        Entity resolved = original.call(packet, level);
        return context.player() instanceof ServerPlayer sender && sender == resolved ? sender : null;
    }

    @WrapOperation(method = HANDLER, at = @At(value = "INVOKE", target =
        "Lcom/notunanancyowen/spears/components/PiercingWeapon;"
        + "stab(Lnet/minecraft/world/entity/LivingEntity;Lnet/minecraft/world/entity/EquipmentSlot;)Z"),
        require = 1, allow = 1)
    private static boolean atmx$observeChargedJab(PiercingWeapon component, LivingEntity actor, EquipmentSlot slot,
                                                  Operation<Boolean> original,
                                                  @Local(argsOnly = true, index = 1) IPayloadContext context) {
        return KineticPlague.duringJab(component, actor, slot, context.player(), original);
    }
}
