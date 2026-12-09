package dev.atmx.seekerplague;

import atm10expanded.combat.PlagueHitEligibility;
import java.lang.ref.WeakReference;
import java.util.List;
import java.util.function.Supplier;
import net.minecraft.core.component.DataComponents;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageTypes;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.projectile.Projectile;
import net.minecraft.world.item.BowItem;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.enchantment.Enchantment;
import net.minecraft.world.item.enchantment.EnchantmentHelper;
import net.minecraft.world.level.GameType;
import net.neoforged.neoforge.common.util.FakePlayer;
import twilightforest.entity.projectile.SeekerArrow;
import twilightforest.init.TFEntities;
import twilightforest.init.TFItems;
import twilightforest.item.SeekerBowItem;

public final class SeekerDelivery {
    private static final ThreadLocal<Release> ACTIVE = new ThreadLocal<>();
    private static final ResourceKey<Enchantment> PLAGUE = ResourceKey.create(Registries.ENCHANTMENT,
            ResourceLocation.fromNamespaceAndPath("tombstone", "plague_bringer"));

    private SeekerDelivery() {}

    public interface Carrier {
        void atmx$markSeekerShot(Shot shot);
        Shot atmx$takeSeekerShot();
    }

    public record Shot(WeakReference<ServerPlayer> shooter, int rank) {}

    public static void manualRelease(ServerPlayer player, Runnable nativeRelease) {
        var previous = ACTIVE.get();
        ACTIVE.remove();
        try {
            if (previous == null && playingSurvival(player) && player.isUsingItem()
                    && player.getUsedItemHand() == InteractionHand.MAIN_HAND) {
                var bow = player.getUseItem();
                if (bow == player.getMainHandItem() && seekerBow(bow)) {
                    int rank = plagueRank(player.serverLevel(), bow);
                    int duration = bow.getItem().getUseDuration(bow, player);
                    if (rank > 0 && fullyDrawn(duration, player.getUseItemRemainingTicks())) {
                        ACTIVE.set(new Release(player, bow, rank));
                    }
                }
            }
            nativeRelease.run();
        } finally {
            if (previous == null) ACTIVE.remove();
            else ACTIVE.set(previous);
        }
    }

    public static List<ItemStack> draw(ItemStack bow, ItemStack stock, LivingEntity actor,
                                       Supplier<List<ItemStack>> nativeDraw) {
        var release = ACTIVE.get();
        if (release == null || !release.matches(actor, bow) || release.sawDraw) return nativeDraw.get();
        release.sawDraw = true;
        int before = ordinaryArrow(stock) ? stock.getCount() : 0;
        var projectiles = nativeDraw.get();
        release.paid = paidArrow(before, stock.getCount(), projectiles);
        return projectiles;
    }

    public static void spawned(ServerLevel level, Entity entity, LivingEntity actor, ItemStack bow,
                               List<ItemStack> ammo, int index, boolean fullDraw, boolean added) {
        var release = ACTIVE.get();
        if (release == null || !release.matches(actor, bow) || !(entity instanceof SeekerArrow arrow)
                || !(entity instanceof Carrier carrier) || entity.getType() != TFEntities.SEEKER_ARROW.get()
                || arrow.getClass() != SeekerArrow.class || release.player.serverLevel() != level
                || arrow.getOwner() != release.player) return;
        var paid = release.paid;
        release.paid = null;
        var fired = arrow.getWeaponItem();
        if (paid == null || !added || !fullDraw || index != 0 || ammo.size() != 1 || ammo.getFirst() != paid
                || !ItemStack.matches(paid, arrow.getPickupItemStackOrigin())
                || !seekerBow(fired) || plagueRank(level, fired) != release.rank) return;
        carrier.atmx$markSeekerShot(new Shot(new WeakReference<>(release.player), release.rank));
    }

    public static boolean approve(Projectile projectile, DamageSource source, Entity victim, ItemStack fired,
                                  boolean acceptedDamage, Runnable nativeEffects) {
        if (!(projectile instanceof SeekerArrow arrow) || arrow.getClass() != SeekerArrow.class
                || arrow.getType() != TFEntities.SEEKER_ARROW.get() || !(arrow instanceof Carrier carrier)) return false;
        var shot = carrier.atmx$takeSeekerShot();
        if (shot == null || !acceptedDamage || !source.is(DamageTypes.ARROW) || source.getDirectEntity() != arrow
                || !(arrow.getOwner() instanceof ServerPlayer player) || source.getEntity() != player
                || shot.shooter().get() != player || arrow.level() != player.serverLevel()
                || !playingSurvival(player) || !seekerBow(fired) || arrow.getWeaponItem() != fired
                || plagueRank(player.serverLevel(), fired) != shot.rank()) return false;
        PlagueHitEligibility.duringAttack(source, victim, true, nativeEffects);
        return true;
    }

    static boolean fullyDrawn(int duration, int remaining) {
        return remaining >= 0 && remaining <= duration && BowItem.getPowerForTime(duration - remaining) == 1.0F;
    }

    static ItemStack paidArrow(int before, int after, List<ItemStack> projectiles) {
        if (before <= 0 || after != before - 1 || projectiles.size() != 1) return null;
        var arrow = projectiles.getFirst();
        return arrow.getCount() == 1 && ordinaryArrow(arrow) ? arrow : null;
    }

    private static boolean ordinaryArrow(ItemStack stack) {
        return stack.is(Items.ARROW) && !stack.has(DataComponents.INTANGIBLE_PROJECTILE);
    }

    private static boolean seekerBow(ItemStack stack) {
        return stack != null && stack.getCount() == 1 && stack.is(TFItems.SEEKER_BOW.get())
                && stack.getItem().getClass() == SeekerBowItem.class;
    }

    private static int plagueRank(ServerLevel level, ItemStack stack) {
        var enchantment = level.registryAccess().registryOrThrow(Registries.ENCHANTMENT).getHolder(PLAGUE).orElse(null);
        return enchantment == null ? 0 : EnchantmentHelper.getItemEnchantmentLevel(enchantment, stack);
    }

    private static boolean playingSurvival(ServerPlayer player) {
        var server = player.serverLevel().getServer();
        return !(player instanceof FakePlayer) && player.isAlive() && server.isSameThread()
                && player.gameMode.getGameModeForPlayer() == GameType.SURVIVAL
                && (!server.isDedicatedServer() || server.usesAuthentication())
                && !player.hasDisconnected() && player.connection != null && player.connection.isAcceptingMessages()
                && server.getPlayerList().getPlayer(player.getUUID()) == player;
    }

    private static final class Release {
        final ServerPlayer player;
        final ItemStack bow;
        final int rank;
        boolean sawDraw;
        ItemStack paid;

        Release(ServerPlayer player, ItemStack bow, int rank) {
            this.player = player;
            this.bow = bow;
            this.rank = rank;
        }

        boolean matches(LivingEntity actor, ItemStack item) {
            return actor == player && item == bow && player.getMainHandItem() == bow && player.getUseItem() == bow
                    && player.isUsingItem() && player.getUsedItemHand() == InteractionHand.MAIN_HAND;
        }
    }
}
