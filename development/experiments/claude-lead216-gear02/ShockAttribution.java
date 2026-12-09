package dev.atmx.shockresidual;

/** Pure attribution rule for the Shock Pendant lightning immunity; no Minecraft types, so a plain JVM can test it. */
public final class ShockAttribution {
    private ShockAttribution() {}

    /**
     * A lightning hit is a real attack when its causing entity exists and is not the wearer, or when it has no
     * causing entity but its direct entity is a projectile and the damage type is in the projectile tag. Weather and
     * Channeling bolts use the vanilla unattributed lightning source and keep the native immunity.
     */
    public static boolean attributed(boolean clientSide, boolean canceled, float amount, boolean hasCause,
                                     boolean causeIsWearer, boolean directProjectile, boolean projectileTag) {
        if (clientSide || canceled || !Float.isFinite(amount) || amount <= 0.0F) return false;
        if (hasCause) return !causeIsWearer;
        return directProjectile && projectileTag;
    }
}
