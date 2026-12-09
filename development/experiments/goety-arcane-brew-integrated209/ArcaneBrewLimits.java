package dev.atmx.goetyarcane;

import java.util.List;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffectInstance;

/** Applies the pinned Ars potion strength and duration limits to fresh Goety brews. */
public final class ArcaneBrewLimits {
    private static final ResourceKey<MobEffect> MANA_REGEN = effect("mana_regen");
    private static final ResourceKey<MobEffect> SPELL_DAMAGE = effect("spell_damage");
    private static final int MAX_AMPLIFIER = 1;
    private static final int LONG_TICKS = 9600;
    private static final int STRONG_TICKS = 3600;

    private ArcaneBrewLimits() {}

    private static ResourceKey<MobEffect> effect(String path) {
        return ResourceKey.create(Registries.MOB_EFFECT, ResourceLocation.fromNamespaceAndPath("ars_nouveau", path));
    }

    public static void clamp(List<MobEffectInstance> effects) {
        for (int index = 0; index < effects.size(); index++) {
            MobEffectInstance effect = effects.get(index);
            if (!effect.getEffect().is(MANA_REGEN) && !effect.getEffect().is(SPELL_DAMAGE)) continue;
            int amplifier = Math.min(MAX_AMPLIFIER, effect.getAmplifier());
            int maximum = amplifier == 0 ? LONG_TICKS : STRONG_TICKS;
            int duration = effect.isInfiniteDuration() ? maximum : Math.min(maximum, effect.getDuration());
            if (amplifier != effect.getAmplifier() || duration != effect.getDuration()) {
                // Goety constructs these fresh entries directly, without a hidden fallback effect.
                effects.set(index, new MobEffectInstance(effect.getEffect(), duration, amplifier, effect.isAmbient(),
                    effect.isVisible(), effect.showIcon()));
            }
        }
    }
}
