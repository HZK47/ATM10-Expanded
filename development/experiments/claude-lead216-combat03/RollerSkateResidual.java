package dev.atmx.skateresidual;

import net.minecraft.tags.DamageTypeTags;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageTypes;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.projectile.Projectile;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;

/**
 * Applies the residual at the Roller Skate's single damage write. The hit qualifies with the same rule as the
 * Reliquified Attributed Residual hook: a causing entity other than the wearer, or, without one, a direct
 * projectile whose damage type is in the projectile tag. Falling and environmental fire or Wither keep native.
 */
public final class RollerSkateResidual {
    private RollerSkateResidual() {}

    public static boolean attributed(LivingEntity wearer, DamageSource source) {
        if (wearer == null || source == null || wearer.level().isClientSide()) return false;
        if (source.is(DamageTypeTags.IS_FALL) || source.is(DamageTypes.WITHER)
                || source.is(DamageTypes.IN_FIRE) || source.is(DamageTypes.ON_FIRE)
                || source.is(DamageTypes.LAVA) || source.is(DamageTypes.HOT_FLOOR) || source.is(DamageTypes.CAMPFIRE)) {
            return false;
        }
        Entity cause = source.getEntity();
        if (cause != null) return cause != wearer;
        return source.getDirectEntity() instanceof Projectile && source.is(DamageTypeTags.IS_PROJECTILE);
    }

    public static float bounded(LivingDamageEvent.Pre event, float proposed) {
        if (!attributed(event.getEntity(), event.getSource())) return proposed;
        return RollerSkateFloor.residual(proposed, event.getNewDamage(), event.getOriginalDamage());
    }
}
