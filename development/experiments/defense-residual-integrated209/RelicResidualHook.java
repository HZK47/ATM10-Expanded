package dev.atmx.relicresidual;

import dev.atmx.sinkingguard.SinkingResistance;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageTypes;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.projectile.Projectile;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;

/** Identifies the real attack at the three native Reliquified relic sites. */
public final class RelicResidualHook {
    private RelicResidualHook() {}

    public static boolean attributed(LivingIncomingDamageEvent event) {
        Entity wearer = event.getEntity();
        float amount = event.getAmount();
        if (wearer.level().isClientSide() || event.isCanceled() || !Float.isFinite(amount) || amount <= 0.0F) {
            return false;
        }

        DamageSource source = event.getSource();
        if (source.is(DamageTypeTags.IS_FALL) || source.is(DamageTypes.WITHER)
                || source.is(DamageTypes.IN_FIRE) || source.is(DamageTypes.ON_FIRE)
                || source.is(DamageTypes.LAVA) || source.is(DamageTypes.HOT_FLOOR) || source.is(DamageTypes.CAMPFIRE)) {
            return false;
        }
        Entity cause = source.getEntity();
        if (cause != null) return cause != wearer;
        return source.getDirectEntity() instanceof Projectile && source.is(DamageTypeTags.IS_PROJECTILE);
    }

    public static float residual(LivingIncomingDamageEvent event) {
        return (float) SinkingResistance.representable(0.0, event.getAmount(), event.getOriginalAmount());
    }
}
