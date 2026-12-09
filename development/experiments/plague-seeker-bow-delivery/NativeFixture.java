package dev.atmx.seekerplague;

import atm10expanded.combat.PlagueHitEligibility;
import java.util.List;
import java.util.Map;
import net.minecraft.SharedConstants;
import net.minecraft.core.Holder;
import net.minecraft.core.component.DataComponents;
import net.minecraft.server.Bootstrap;
import net.minecraft.util.Unit;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageType;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.neoforged.fml.loading.LoadingModList;

public final class NativeFixture {
    public static void main(String[] args) {
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();

        check(SeekerDelivery.fullyDrawn(72000, 71980) && SeekerDelivery.fullyDrawn(72000, 71978), "native full threshold");
        check(!SeekerDelivery.fullyDrawn(72000, 71981) && !SeekerDelivery.fullyDrawn(72000, 72001)
                && !SeekerDelivery.fullyDrawn(72000, -1), "undercharge and malformed elapsed count");
        var arrows = new ItemStack(Items.ARROW, 5);
        var one = arrows.split(1);
        check(arrows.getCount() == 4 && SeekerDelivery.paidArrow(5, arrows.getCount(), List.of(one)) == one,
                "real native ItemStack debit and exact output object");
        var last = new ItemStack(Items.ARROW);
        var exhausted = last.split(1);
        check(last.isEmpty() && SeekerDelivery.paidArrow(1, last.getCount(), List.of(exhausted)) == exhausted,
                "last ordinary arrow stays eligible");
        var free = one.copy();
        free.set(DataComponents.INTANGIBLE_PROJECTILE, Unit.INSTANCE);
        check(SeekerDelivery.paidArrow(5, 5, List.of(one)) == null
                && SeekerDelivery.paidArrow(5, 4, List.of(free)) == null
                && SeekerDelivery.paidArrow(5, 3, List.of(one)) == null
                && SeekerDelivery.paidArrow(0, 0, List.of(one)) == null
                && SeekerDelivery.paidArrow(5, 4, List.of()) == null
                && SeekerDelivery.paidArrow(5, 4, List.of(one, one.copy())) == null
                && SeekerDelivery.paidArrow(5, 4, List.of(one.copyWithCount(2))) == null
                && SeekerDelivery.paidArrow(5, 4, List.of(new ItemStack(Items.SPECTRAL_ARROW))) == null
                && SeekerDelivery.paidArrow(5, 4, List.of(new ItemStack(Items.TIPPED_ARROW))) == null,
                "unchanged, free, excessive, empty, split and other ammunition remain outside the gate");

        var effect = new DamageSource(Holder.direct(new DamageType("atmx.seeker.fixture", 0)));
        var other = new DamageSource(Holder.direct(new DamageType("atmx.seeker.other", 0)));
        PlagueHitEligibility.duringAttack(effect, null, true, () -> {
            check(!PlagueHitEligibility.permits(other, null, true), "wrong native DamageSource instance");
            check(PlagueHitEligibility.permits(effect, null, true), "first native effect opportunity");
            check(!PlagueHitEligibility.permits(effect, null, true), "duplicate native effect denied");
        });
        check(!PlagueHitEligibility.permits(effect, null, true), "no capability outside the recorded delivery");
        System.out.println("PASS native draw, exact one-arrow debit, nine ammunition refusals and one-use Plague scope");
    }

    private static void check(boolean present, String message) {
        if (!present) throw new AssertionError(message);
    }
}
