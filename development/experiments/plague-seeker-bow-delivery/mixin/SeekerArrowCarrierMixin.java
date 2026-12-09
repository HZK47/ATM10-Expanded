package dev.atmx.seekerplague.mixin;

import dev.atmx.seekerplague.SeekerDelivery;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import twilightforest.entity.projectile.SeekerArrow;

@Mixin(value = SeekerArrow.class, remap = false)
abstract class SeekerArrowCarrierMixin implements SeekerDelivery.Carrier {
    @Unique private SeekerDelivery.Shot atmx$seekerPlague;

    @Override
    public void atmx$markSeekerShot(SeekerDelivery.Shot shot) {
        if (atmx$seekerPlague == null) atmx$seekerPlague = shot;
    }

    @Override
    public SeekerDelivery.Shot atmx$takeSeekerShot() {
        var shot = atmx$seekerPlague;
        atmx$seekerPlague = null;
        return shot;
    }
}
