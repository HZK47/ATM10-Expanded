package dev.atmx.shockresidual;

import dev.atmx.sinkingguard.SinkingResistance;
import net.minecraft.tags.DamageTypeTags;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.projectile.Projectile;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;

/** Identifies a real attacker or projectile at the Shock Pendant's native lightning immunity site. */
public final class ShockResidualHook {
    private ShockResidualHook() {}

    public static boolean attributed(LivingIncomingDamageEvent event) {
        Entity wearer = event.getEntity();
        DamageSource source = event.getSource();
        Entity cause = source.getEntity();
        return ShockAttribution.attributed(wearer.level().isClientSide(), event.isCanceled(), event.getAmount(),
            cause != null, cause == wearer, source.getDirectEntity() instanceof Projectile,
            source.is(DamageTypeTags.IS_PROJECTILE));
    }

    /** The shared Reliquified family floor (Charm of Sinking 0.1.1): at most the current amount, at least a tenth. */
    public static float residual(LivingIncomingDamageEvent event) {
        return (float) SinkingResistance.representable(0.0, event.getAmount(), event.getOriginalAmount());
    }
}
