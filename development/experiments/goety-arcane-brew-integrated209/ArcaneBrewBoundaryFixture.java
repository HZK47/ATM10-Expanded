import com.Polarice3.Goety.utils.BrewUtils;
import com.Polarice3.Goety.utils.ModPotionUtil;
import dev.atmx.goetyarcane.ArcaneBrewLimits;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.effect.MobEffect;
import net.minecraft.world.effect.MobEffectInstance;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;

/** Exercise the actual output helper, native brew item serialization, and original recipe codec. */
final class ArcaneBrewBoundaryFixture {
    private static int checks;

    private static Holder<MobEffect> get(String id) {
        var registry = BuiltInRegistries.MOB_EFFECT;
        return registry.wrapAsHolder(registry.get(ResourceLocation.parse(id)));
    }

    private static void check(boolean valid, String message) {
        if (!valid) throw new AssertionError(message);
        checks++;
    }

    private static void same(MobEffectInstance effect, MobEffectInstance original, int amp, int ticks) {
        check(effect.getEffect() == original.getEffect() && effect.getAmplifier() == amp && effect.getDuration() == ticks,
            "effect identity, potency and duration");
        check(effect.isAmbient() == original.isAmbient() && effect.isVisible() == original.isVisible()
            && effect.showIcon() == original.showIcon(), "ambient, particles and icon");
    }

    public static void main(String[] args) throws Exception {
        GoetyArcaneBrewFixture.main(args);
        Holder<MobEffect> mana = get("ars_nouveau:mana_regen");
        Holder<MobEffect> spell = get("ars_nouveau:spell_damage");
        var plainMana = new MobEffectInstance(mana, 3600);
        var plainSpell = new MobEffectInstance(spell, 1800);
        var longSpell = new MobEffectInstance(spell, 7200, 0, false, false, true);
        var longMana = new MobEffectInstance(mana, 14400, 0, true, true, false);
        var strongestMana = new MobEffectInstance(mana, 14400, 3, true, false, false);
        var strongestSpell = new MobEffectInstance(spell, 7200, 3, false, true, false);
        var shorterStrongSpell = new MobEffectInstance(spell, 1800, 1, false, false, false);
        var infinite = new MobEffectInstance(mana, -1, 1, false, false, false);
        var otherBrew = new MobEffectInstance(MobEffects.MOVEMENT_SPEED, 24_000, 3, true, true, false);
        var otherUtility = new MobEffectInstance(MobEffects.NIGHT_VISION, -1, 0, false, true, true);
        var otherProvider = new MobEffectInstance(get("irons_spellbooks:instant_mana"), 1, 3, false, true, true);
        var original = List.of(plainMana, plainSpell, longSpell, longMana, strongestMana, strongestSpell,
            shorterStrongSpell, infinite, otherBrew, otherUtility, otherProvider);
        var effects = new ArrayList<>(original);
        ArcaneBrewLimits.clamp(effects);
        var expectedAmplifiers = new int[]{0, 0, 0, 0, 1, 1, 1, 1, 3, 0, 3};
        var expectedDurations = new int[]{3600, 1800, 7200, 9600, 3600, 3600, 1800, 3600, 24_000, -1, 1};
        check(effects.size() == original.size(), "exactly the original effects");
        for (int index = 0; index < effects.size(); index++) {
            same(effects.get(index), original.get(index), expectedAmplifiers[index], expectedDurations[index]);
            if (index < 3 || index == 6 || index >= 8) {
                check(effects.get(index) == original.get(index), "every unaffected instance retains identity");
            }
        }
        var beforeRepeat = List.copyOf(effects);
        ArcaneBrewLimits.clamp(effects);
        for (int i = 0; i < effects.size(); i++) {
            check(effects.get(i) == beforeRepeat.get(i), "native output rule is idempotent");
        }

        var bottle = new ItemStack(Items.GLASS_BOTTLE);
        check(BrewUtils.setCustomEffects(bottle, effects, List.of()) == bottle, "native bottle identity");
        var encoded = ModPotionUtil.getMobEffects(bottle);
        check(encoded.size() == original.size(), "native item component retains order and each effect");
        for (int index = 0; index < encoded.size(); index++) {
            same(encoded.get(index), original.get(index), expectedAmplifiers[index], expectedDurations[index]);
        }
        check(BrewUtils.getColor(bottle) == BrewUtils.getColor(effects, List.of()),
            "native display color uses the same capped effects that the drink contains");
        check(original.get(4).getAmplifier() == 3 && original.get(4).getDuration() == 14400,
            "the original other caller's effect object was not modified");
        System.out.println("PASS " + checks + " native Goety output controls " + args[3]);
    }
}
