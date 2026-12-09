package dev.atmx.ignisadvanced;

import com.github.L_Ender.cataclysm.entity.AnimationMonster.BossMonsters.Ignis_Entity;
import com.mojang.brigadier.context.CommandContext;
import com.mojang.logging.LogUtils;
import dev.atmx.creaturemastery.IgnisMastery;
import dev.atmx.starfabrication.FirstStarFabrication;
import java.util.Comparator;
import java.util.UUID;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.Level;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.common.util.FakePlayer;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.tick.EntityTickEvent;
import org.slf4j.Logger;

/**
 * Optional advanced variant of the existing paid Ignis rematch (atmxignisrematch). The payer of a live paid rematch
 * Ignis may arm it before the fight starts, once they hold their own first Burning Arena Mastery and the world has
 * fabricated its first paid ATM Star. An armed boss plays Cataclysm's own third-phase transition at one half of
 * maximum health instead of one third. Health, damage, attacks, loot and the paid summon are unchanged.
 */
@Mod(IgnisCrucible.ID)
public final class IgnisCrucible {
    public static final String ID = "atmxignisadvanced";
    /** Written by atmxignisrematch 0.1.3.1 on the boss it published from a paid altar. Read only. */
    static final String ORIGIN = "atmx_paid_ignis_rematch_origin_v1";
    /** Our own key on the boss. */
    static final String ARMED = "atmx_ignis_advanced_rematch_v1";
    private static final Logger LOGGER = LogUtils.getLogger();

    public IgnisCrucible() {
        NeoForge.EVENT_BUS.addListener(IgnisCrucible::onCommands);
        NeoForge.EVENT_BUS.addListener(IgnisCrucible::onEntityTick);
    }

    private static void onCommands(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("atmxignisadvanced")
            .then(Commands.literal("status").executes(IgnisCrucible::status))
            .then(Commands.literal("arm").executes(IgnisCrucible::arm)));
    }

    static boolean realSurvival(ServerPlayer player) {
        return !(player instanceof FakePlayer) && player.gameMode.getGameModeForPlayer() == GameType.SURVIVAL
            && player.isAlive();
    }

    /** True only for the paid rematch boss's own origin marker and its owner. */
    static UUID paidOwner(Ignis_Entity boss) {
        CompoundTag data = boss.getPersistentData();
        if (!data.contains(ORIGIN, Tag.TAG_COMPOUND)) return null;
        CompoundTag origin = data.getCompound(ORIGIN);
        if (origin.getInt("version") != 1 || !origin.hasUUID("owner") || !origin.hasUUID("attempt")
                || !origin.getUUID("attempt").equals(boss.getUUID())
                || !"minecraft:the_nether".equals(origin.getString("dimension"))
                || boss.level().dimension() != Level.NETHER) {
            return null;
        }
        return origin.getUUID("owner");
    }

    static boolean armed(Ignis_Entity boss) {
        CompoundTag data = boss.getPersistentData();
        if (!data.contains(ARMED, Tag.TAG_COMPOUND)) return false;
        CompoundTag tag = data.getCompound(ARMED);
        UUID owner = paidOwner(boss);
        return owner != null && tag.getInt("version") == 1 && tag.hasUUID("attempt") && tag.hasUUID("owner")
            && tag.getUUID("attempt").equals(boss.getUUID()) && tag.getUUID("owner").equals(owner);
    }

    private static Ignis_Entity nearestPaidBoss(ServerPlayer player) {
        double range = CrucibleRule.ARM_RANGE;
        return player.serverLevel().getEntitiesOfClass(Ignis_Entity.class, player.getBoundingBox().inflate(range),
                boss -> boss.isAlive() && player.getUUID().equals(paidOwner(boss))).stream()
            .min(Comparator.comparingDouble(player::distanceToSqr)).orElse(null);
    }

    private static int status(CommandContext<CommandSourceStack> context) {
        ServerPlayer player = context.getSource().getPlayer();
        if (player == null) return fail(context.getSource(), "Run this as a player.");
        boolean mastery = IgnisMastery.hasPersonalIgnisMastery(player);
        boolean star = FirstStarFabrication.hasFabricated(player.serverLevel());
        Ignis_Entity boss = nearestPaidBoss(player);
        String fight = boss == null ? "no live paid rematch Ignis of yours within " + CrucibleRule.ARM_RANGE + " blocks"
            : armed(boss) ? "your paid rematch Ignis is armed as the Advanced Crucible"
            : "your paid rematch Ignis is the standard rematch";
        context.getSource().sendSuccess(() -> Component.literal("Burning Arena Mastery: " + (mastery ? "yes" : "no")
            + ". World's first paid ATM Star: " + (star ? "yes" : "no") + ". " + fight + "."), false);
        return 1;
    }

    private static int arm(CommandContext<CommandSourceStack> context) {
        ServerPlayer player = context.getSource().getPlayer();
        if (player == null) return fail(context.getSource(), "Run this as a player.");
        ServerLevel level = player.serverLevel();
        if (!realSurvival(player)) return fail(context.getSource(), "Only a Survival player can arm the Crucible.");
        if (!IgnisMastery.hasPersonalIgnisMastery(player) || !FirstStarFabrication.hasFabricated(level))
            return fail(context.getSource(),
                "The Advanced Crucible needs your own Burning Arena Mastery and the world's first paid ATM Star.");
        Ignis_Entity boss = nearestPaidBoss(player);
        if (boss == null)
            return fail(context.getSource(), "Stand within " + CrucibleRule.ARM_RANGE
                + " blocks of the Ignis from your own paid rematch.");
        if (armed(boss)) return fail(context.getSource(), "This Ignis is already armed.");
        if (!CrucibleRule.untouched(boss.getHealth(), boss.getMaxHealth(), boss.getBossPhase(), boss.isAlive()))
            return fail(context.getSource(), "Arm the Crucible before this Ignis takes damage or changes phase.");
        CompoundTag tag = new CompoundTag();
        tag.putInt("version", 1);
        tag.putUUID("attempt", boss.getUUID());
        tag.putUUID("owner", player.getUUID());
        tag.putFloat("third_phase", CrucibleRule.ADVANCED_THIRD_PHASE);
        tag.putLong("armed_game_time", level.getGameTime());
        boss.getPersistentData().put(ARMED, tag);
        LOGGER.info("Advanced Ignis Crucible armed: boss {} payer {}", boss.getUUID(), player.getUUID());
        context.getSource().sendSuccess(() -> Component.literal(
            "Advanced Crucible armed. Ignis enters its enhanced third phase at half health."), false);
        return 1;
    }

    private static void onEntityTick(EntityTickEvent.Pre event) {
        if (!(event.getEntity() instanceof Ignis_Entity boss) || boss.level().isClientSide()
                || !boss.getPersistentData().contains(ARMED, Tag.TAG_COMPOUND) || !armed(boss)) {
            return;
        }
        boolean shieldBreakPending = boss.getShieldDurability() > 2 && !boss.getIsShieldBreak();
        if (boss.isAlive() && CrucibleRule.startThirdPhase(boss.isNoAi(),
                boss.getAnimation() == Ignis_Entity.NO_ANIMATION, shieldBreakPending, boss.getBossPhase(),
                boss.getHealth(), boss.getMaxHealth())) {
            boss.setAnimation(Ignis_Entity.PHASE_3);
        }
    }

    private static int fail(CommandSourceStack source, String text) {
        source.sendFailure(Component.literal(text));
        return 0;
    }
}
