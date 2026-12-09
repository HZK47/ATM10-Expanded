package dev.atmx.leviathantrial.mixin;

import com.github.L_Ender.cataclysm.entity.AnimationMonster.BossMonsters.The_Leviathan.The_Leviathan_Entity;
import com.github.L_Ender.cataclysm.entity.etc.Animation_Monsters;
import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import dev.atmx.leviathantrial.TrialCompletion;
import net.minecraft.world.damagesource.DamageSource;
import org.spongepowered.asm.mixin.Mixin;

@Mixin(value = Animation_Monsters.class, remap = false)
abstract class TrialCommittedDeathMixin {
    @WrapMethod(method = "die(Lnet/minecraft/world/damagesource/DamageSource;)V", require = 1, allow = 1, remap = false)
    private void atmx$recordAbyssalVictory(DamageSource source, Operation<Void> original) {
        if ((Object) this instanceof The_Leviathan_Entity boss) {
            TrialCompletion.aroundDeath(boss, source, original);
        } else {
            original.call(source);
        }
    }
}
