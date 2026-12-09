package dev.atmx.relicfloorb;

import net.minecraft.tags.DamageTypeTags;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageTypes;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.projectile.Projectile;
import net.neoforged.neoforge.event.entity.living.LivingIncomingDamageEvent;

/**
 * Same qualifying rule as the Reliquified Attributed Residual hook: a causing entity other than the wearer, or,
 * without one, a direct projectile whose damage type is in the projectile tag. Falling and environmental fire or
 * Wither keep the native reduction. Client-side and cancelled events are left alone.
 */
public final class RelicFloorHook {
    private RelicFloorHook() {}

    public static boolean attributed(LivingIncomingDamageEvent event) {
        LivingEntity wearer = event.getEntity();
        if (wearer == null || wearer.level().isClientSide() || event.isCanceled()) return false;
        DamageSource source = event.getSource();
        if (source == null || source.is(DamageTypeTags.IS_FALL) || source.is(DamageTypes.WITHER)
                || source.is(DamageTypes.IN_FIRE) || source.is(DamageTypes.ON_FIRE)
                || source.is(DamageTypes.LAVA) || source.is(DamageTypes.HOT_FLOOR) || source.is(DamageTypes.CAMPFIRE)) {
            return false;
        }
        Entity cause = source.getEntity();
        if (cause != null) return cause != wearer;
        return source.getDirectEntity() instanceof Projectile && source.is(DamageTypeTags.IS_PROJECTILE);
    }

    public static float bounded(LivingIncomingDamageEvent event, float proposed) {
        if (!attributed(event)) return proposed;
        return RelicFloor.residual(proposed, event.getAmount(), event.getOriginalAmount());
    }
}
