package dev.atmx.rftoolsbossguard;

import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.EntityType;
import net.neoforged.neoforge.common.Tags;

/** Reads the live {@code #c:bosses} entity type tag; reads only, never changes the world. */
public final class BossGuard {
    private BossGuard() {
    }

    private static boolean tagged(EntityType<?> type) {
        return type.is(Tags.EntityTypes.BOSSES);
    }

    public static boolean isBoss(EntityType<?> type) {
        return BossRule.refuses(type, BossGuard::tagged);
    }

    public static boolean isBoss(ResourceLocation id) {
        return BossRule.refuses(id, key -> EntityType.byString(key.toString()).orElse(null), BossGuard::tagged);
    }
}
