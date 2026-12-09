package dev.atmx.groundmace;

import com.mojang.logging.LogUtils;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageTypes;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.Mob;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.MaceItem;
import net.minecraft.world.level.GameType;
import net.neoforged.neoforge.common.util.FakePlayer;
import org.slf4j.Logger;

/** Observes the original direct primary hit and the native item's accepted post-hit action. */
public final class MaceControl {
    static final String CRITERION = "witnessed";
    private static final Logger LOGGER = LogUtils.getLogger();

    enum Mode {
        GROUNDED("mace_control_grounded"),
        AERIAL("mace_control_aerial");

        final ResourceLocation id;

        Mode(String id) {
            this.id = ResourceLocation.fromNamespaceAndPath("atmxgroundmace", id);
        }
    }

    public static final class Contact {
        private final Mode mode;
        private final ServerPlayer player;
        private final Mob target;
        private final ItemStack item;
        private final float health;

        private Contact(Mode mode, ServerPlayer player, Mob target, ItemStack item) {
            this.mode = mode;
            this.player = player;
            this.target = target;
            this.item = item;
            this.health = target.getHealth();
        }
    }

    private MaceControl() {}

    public static Contact capture(Player attacker, Entity target, DamageSource source, ItemStack item, float charge,
                                  float originalDamage, float adjustedDamage) {
        if (!item.is(Items.MACE) || !(attacker instanceof ServerPlayer player) || !authorized(player)
                || !(target instanceof Mob mob) || !(mob instanceof Enemy) || !mob.isAlive()
                || mob.level() != player.serverLevel() || player.getMainHandItem() != item
                || source.getEntity() != player || source.getDirectEntity() != player
                || !source.is(DamageTypes.PLAYER_ATTACK)) return null;
        var mode = select(player.onGround(), player.isPassenger(), player.isFallFlying(), MaceItem.canSmashAttack(player),
            charge, originalDamage, adjustedDamage);
        return mode == null ? null : new Contact(mode, player, mob, item);
    }

    static Mode select(boolean grounded, boolean riding, boolean gliding, boolean nativeSmash,
                       float charge, float originalDamage, float adjustedDamage) {
        if (riding || gliding || !Float.isFinite(originalDamage) || originalDamage <= 0
                || !Float.isFinite(adjustedDamage) || adjustedDamage <= 0) return null;
        if (nativeSmash) return Mode.AERIAL;
        return grounded && Float.isFinite(charge) && charge >= 1.0F && adjustedDamage > originalDamage ? Mode.GROUNDED : null;
    }

    static boolean healthDebited(boolean accepted, float before, float after) {
        return accepted && Float.isFinite(before) && Float.isFinite(after) && after >= 0 && after < before;
    }

    public static Contact afterPrimary(Contact contact, boolean accepted) {
        if (contact == null || !healthDebited(accepted, contact.health, contact.target.getHealth())) return null;
        if (contact.mode == Mode.AERIAL) return contact;
        recognize(contact.player, Mode.GROUNDED);
        return null;
    }

    public static boolean isNativeSmash(Contact contact, ItemStack item, LivingEntity target, Player player) {
        return contact != null && contact.mode == Mode.AERIAL && contact.target == target
            && contact.player == player && contact.item == item && item.is(Items.MACE) && MaceItem.canSmashAttack(player);
    }

    public static void completeSmash(Contact contact) {
        if (contact != null && contact.mode == Mode.AERIAL) recognize(contact.player, Mode.AERIAL);
    }

    private static void recognize(ServerPlayer player, Mode mode) {
        if (!authorized(player)) return;
        try {
            var advancement = player.serverLevel().getServer().getAdvancements().get(mode.id);
            if (advancement != null) player.getAdvancements().award(advancement, CRITERION);
        } catch (RuntimeException failure) {
            LOGGER.warn("Could not acknowledge a completed native mace action for {}", mode.id, failure);
        }
    }

    private static boolean authorized(ServerPlayer player) {
        var server = player.serverLevel().getServer();
        return server.isSameThread() && (!server.isDedicatedServer() || server.usesAuthentication())
            && player.isAlive() && !(player instanceof FakePlayer) && !player.hasDisconnected()
            && player.connection != null && player.connection.isAcceptingMessages()
            && player.gameMode.getGameModeForPlayer() == GameType.SURVIVAL
            && server.getPlayerList().getPlayer(player.getUUID()) == player;
    }
}
