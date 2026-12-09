package dev.atmx.leviathantrial;

import com.github.L_Ender.cataclysm.blockentities.AltarOfAbyss_Block_Entity;
import com.github.L_Ender.cataclysm.entity.AnimationMonster.BossMonsters.The_Leviathan.The_Leviathan_Entity;
import com.github.L_Ender.cataclysm.init.ModEntities;
import com.github.L_Ender.cataclysm.init.ModItems;
import com.mojang.logging.LogUtils;
import dev.atmx.leviathan.LeviathanPersonalVictory;
import dev.atmx.starfabrication.FirstStarFabrication;
import dev.ftb.mods.ftbteams.api.FTBTeamsAPI;
import java.io.IOException;
import java.util.ArrayList;
import java.util.UUID;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.commands.arguments.coordinates.BlockPosArgument;
import net.minecraft.core.BlockPos;
import net.minecraft.core.GlobalPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.damagesource.DamageTypes;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.entity.projectile.AbstractArrow;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.entity.EntityTypeTest;
import net.minecraft.world.phys.AABB;
import net.neoforged.api.distmarker.Dist;
import net.neoforged.bus.api.EventPriority;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.common.util.FakePlayer;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.entity.EntityJoinLevelEvent;
import net.neoforged.neoforge.event.entity.living.LivingDamageEvent;
import net.neoforged.neoforge.event.entity.living.LivingDropsEvent;
import org.slf4j.Logger;

/**
 * Optional paid post-Star Leviathan trial with a durable per-encounter project payout gate.
 * The native boss, its health, damage, attacks, altar cost and base loot table are unchanged.
 */
@Mod(value = "atmxleviathantrial", dist = Dist.DEDICATED_SERVER)
public final class AbyssalTrial {
    private static final Logger LOGGER = LogUtils.getLogger();
    private static final String PAID_ORIGIN = "atmxleviathan_paid_encounter_v1";
    private static final double ALTAR_RANGE = 6;
    private static final double BOSS_RANGE = 12;

    public AbyssalTrial() {
        NeoForge.EVENT_BUS.addListener(this::register);
        NeoForge.EVENT_BUS.addListener(this::join);
        NeoForge.EVENT_BUS.addListener(this::contribute);
        NeoForge.EVENT_BUS.addListener(EventPriority.LOWEST, this::reward);
    }

    private void register(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("atmxleviathanchallenge")
            .requires(source -> direct(source) != null)
            .then(Commands.literal("status").executes(context -> status(context.getSource())))
            .then(Commands.literal("arm").then(Commands.argument("altar", BlockPosArgument.blockPos()).executes(context ->
                arm(context.getSource(), BlockPosArgument.getBlockPos(context, "altar"), TrialPhase.Variant.STANDARD))))
            .then(Commands.literal("deep").then(Commands.argument("altar", BlockPosArgument.blockPos()).executes(context ->
                arm(context.getSource(), BlockPosArgument.getBlockPos(context, "altar"), TrialPhase.Variant.DEEP)))));
    }

    private static int status(CommandSourceStack source) {
        var player = direct(source);
        if (player == null) return fail(source, "Only a connected Survival player can check a personal trial.");
        TrialCompletion.refresh(player);
        int steps = TrialCompletion.completedSteps(player);
        boolean deep = TrialCompletion.recorded(player.serverLevel(), player, TrialCompletion.DEEP_VICTORY);
        source.sendSuccess(() -> Component.literal(steps == 0
            ? "Your personal Abyssal Trial victory has not been recorded."
            : "Abyssal Trial record: " + steps + " of " + TrialCompletion.LADDER.size() + " steps. "
                + (steps < TrialCompletion.LADDER.size() ? "Abyssal Mastery unlocks the Deep Trial."
                    : deep ? "Deep Trial victory recorded." : "Deep Trial unlocked: /atmxleviathanchallenge deep <altar>.")), false);
        return 1;
    }

    private static int arm(CommandSourceStack source, BlockPos requestedAltar, TrialPhase.Variant variant) {
        var player = direct(source);
        if (player == null) return fail(source, "Only a connected Survival player can arm the trial.");
        var level = player.serverLevel();
        if (!LeviathanPersonalVictory.hasPersonalVictory(player) || !FirstStarFabrication.hasFabricated(level))
            return fail(source, "The trial needs your personal Sunken City Leviathan victory and the world's first paid ATM Star.");
        if (variant == TrialPhase.Variant.DEEP && !TrialCompletion.recorded(level, player, TrialCompletion.MASTERY))
            return fail(source, "The Deep Trial needs your personal Abyssal Mastery: three completed Abyssal Trials.");
        if (!requestedAltar.closerToCenterThan(player.position(), ALTAR_RANGE) || !hasAltar(level, requestedAltar))
            return fail(source, "Stand beside the original loaded Altar of Abyss.");
        var found = new ArrayList<The_Leviathan_Entity>(2);
        level.getEntities(EntityTypeTest.forClass(The_Leviathan_Entity.class), new AABB(requestedAltar).inflate(BOSS_RANGE),
            boss -> matchingPaidOrigin(boss, player, requestedAltar) != null, found, 2);
        if (found.size() != 1) return fail(source, "Summon exactly one of your own native Leviathans here before arming.");
        var boss = found.getFirst();
        var city = matchingPaidOrigin(boss, player, requestedAltar);
        if (city == null || TrialState.isPresent(boss.getPersistentData()) || boss.isNoAi() || !boss.isAlive()
                || boss.getMeltDown() || !(boss.getMaxHealth() > 0) || boss.getHealth() != boss.getMaxHealth())
            return fail(source, "The trial starts before this Leviathan takes damage or changes phase.");
        var site = TrialArena.inspect(player, requestedAltar, boss.blockPosition(), city);
        if (site == null) return fail(source, "Keep the altar, you, and the boss in your team's loaded editable Sunken City.");
        new TrialState(boss.getUUID(), player.getUUID(), site.team(), requestedAltar.immutable(), city, site.claimedAt(),
            TrialState.Stage.ARMED).write(boss.getPersistentData());
        TrialParty.fresh(boss.getUUID(), variant).write(boss.getPersistentData());
        source.sendSuccess(() -> Component.literal(variant == TrialPhase.Variant.DEEP
            ? "Deep Trial armed. Ease the Leviathan through 75%. You or a teammate who fought its enhanced phase may deliver the final hit."
            : "Abyssal Trial armed. Ease the Leviathan through 60%. You or a teammate who fought its enhanced phase may deliver the final hit."),
            false);
        return 1;
    }

    public static float threshold(The_Leviathan_Entity boss, float original) {
        if (!(boss.level() instanceof ServerLevel level) || !level.getServer().isSameThread()) return original;
        var trial = TrialState.read(boss.getPersistentData(), boss.getUUID());
        if (trial == null || trial.stage() == TrialState.Stage.SPENT || !matchesHome(boss, level, trial.altar())) return original;
        var variant = TrialParty.variantOf(boss.getPersistentData(), boss.getUUID());
        if (variant == null) return original;
        if (trial.stage() == TrialState.Stage.PHASE_STARTED && boss.getMeltDown()) return TrialPhase.divisor(original, true, variant);
        var owner = trialOwner(level, trial);
        return TrialPhase.divisor(original, owner != null && eligibleSite(owner, boss, trial), variant);
    }

    public static void recordPhaseStart(The_Leviathan_Entity boss) {
        if (!(boss.level() instanceof ServerLevel level) || !level.getServer().isSameThread()
                || boss.getAnimation() != The_Leviathan_Entity.LEVIATHAN_PHASE2) return;
        var variant = TrialParty.variantOf(boss.getPersistentData(), boss.getUUID());
        if (variant == null || !TrialPhase.earlyTransition(boss.getHealth(), boss.getMaxHealth(), variant)) return;
        var trial = TrialState.read(boss.getPersistentData(), boss.getUUID());
        if (trial == null || trial.stage() != TrialState.Stage.ARMED || !matchesHome(boss, level, trial.altar())) return;
        var owner = trialOwner(level, trial);
        if (owner != null && eligibleSite(owner, boss, trial)) {
            trial.advance(TrialState.Stage.PHASE_STARTED).write(boss.getPersistentData());
        }
    }

    /** Counts direct damage from the trial team's real Survival players during the enhanced trial phase only. */
    private void contribute(LivingDamageEvent.Post event) {
        if (!(event.getEntity() instanceof The_Leviathan_Entity boss) || !(boss.level() instanceof ServerLevel level)
                || !level.getServer().isSameThread() || !acceptedContribution(boss.getHealth(), event.getNewDamage())
                || !(event.getSource().getEntity() instanceof ServerPlayer player)) return;
        var trial = TrialState.read(boss.getPersistentData(), boss.getUUID());
        if (trial == null || trial.stage() != TrialState.Stage.PHASE_STARTED || !matchesHome(boss, level, trial.altar())
                || !realSurvival(player, level) || !directCombat(event.getSource(), player) || !eligibleSite(player, boss, trial)) return;
        var party = TrialParty.read(boss.getPersistentData(), boss.getUUID());
        if (party == null) {
            if (TrialParty.isPresent(boss.getPersistentData())) return;
            party = TrialParty.fresh(boss.getUUID(), TrialPhase.Variant.STANDARD); // armed by 0.1.1
        }
        party.add(player.getUUID(), Math.min(event.getNewDamage(), boss.getMaxHealth())).write(boss.getPersistentData());
    }

    // NeoForge fires Post after native health changes and before the death path.
    static boolean acceptedContribution(float remainingHealth, float dealt) {
        return Float.isFinite(remainingHealth) && remainingHealth > 0 && Float.isFinite(dealt) && dealt > 0;
    }

    private void reward(LivingDropsEvent event) {
        if (!(event.getEntity() instanceof The_Leviathan_Entity boss) || !(boss.level() instanceof ServerLevel level)
                || !level.getServer().isSameThread() || event.isCanceled() || !boss.isDeadOrDying() || !boss.getMeltDown()) return;
        var trial = TrialState.read(boss.getPersistentData(), boss.getUUID());
        if (trial == null || trial.stage() != TrialState.Stage.PHASE_STARTED || !matchesHome(boss, level, trial.altar())) return;
        var owner = trialOwner(level, trial);
        var party = TrialParty.read(boss.getPersistentData(), boss.getUUID());
        if (party == null && TrialParty.isPresent(boss.getPersistentData())) return;
        var finisher = event.getSource().getEntity() instanceof ServerPlayer player ? player : null;
        if (owner == null || finisher == null || !directCombat(event.getSource(), finisher)
                || !qualifiedFinisher(finisher, owner, party, boss, trial)
                || !trial.city().equals(matchingPaidOrigin(boss, owner, trial.altar())) || !eligibleSite(owner, boss, trial)
                || event.getDrops().stream().noneMatch(drop -> drop.getItem().is(ModItems.TIDAL_CLAWS.get()))) return;

        var variant = party == null ? TrialPhase.Variant.STANDARD : party.variant();
        var dataDirectory = level.getServer().getWorldPath(LevelResource.ROOT).resolve("data");
        var receipt = new TrialEncounterJournal(dataDirectory, trial, finisher.getUUID(), variant);
        try {
            if (!receipt.acquire()) return;
        } catch (IOException failure) {
            LOGGER.warn("Abyssal Trial project payout is on hold for encounter {}.", boss.getUUID(), failure);
            return;
        }

        // Only this native death can publish the project's payout and carry SPENT into the ladder callback.
        trial.advance(TrialState.Stage.SPENT).write(boss.getPersistentData());
        event.getDrops().add(trialDrop(level, boss, new ItemStack(Items.HEART_OF_THE_SEA)));
        if (variant == TrialPhase.Variant.DEEP) {
            try {
                for (var stack : DeepTrialLoot.roll(level, boss, event.getSource(), finisher)) {
                    event.getDrops().add(trialDrop(level, boss, stack));
                }
            } catch (RuntimeException failure) {
                LOGGER.warn("Deep Trial extra loot could not be generated for encounter {}.", boss.getUUID(), failure);
            }
        }
    }

    /** The payer, or a teammate on the claimed site who already dealt direct damage in the enhanced phase. */
    private static boolean qualifiedFinisher(ServerPlayer finisher, ServerPlayer owner, TrialParty party,
                                             The_Leviathan_Entity boss, TrialState trial) {
        if (finisher == owner) return true;
        return party != null && party.contributed(finisher.getUUID()) && realSurvival(finisher, finisher.serverLevel())
            && sameTeam(finisher, trial.team()) && eligibleSite(finisher, boss, trial);
    }

    private static ItemEntity trialDrop(ServerLevel level, The_Leviathan_Entity boss, ItemStack stack) {
        var drop = new ItemEntity(level, boss.getX(), boss.getY(), boss.getZ(), stack);
        drop.setDefaultPickUpDelay();
        return drop;
    }

    /** Whether a credited player may receive a personal step: real, same team, on the claimed site, base victory held. */
    static boolean creditable(ServerPlayer player, The_Leviathan_Entity boss, TrialState trial) {
        return player != null && boss.level() instanceof ServerLevel level && realSurvival(player, level)
            && sameTeam(player, trial.team()) && eligibleSite(player, boss, trial)
            && LeviathanPersonalVictory.hasPersonalVictory(player);
    }

    private void join(EntityJoinLevelEvent event) {
        if (!(event.getLevel() instanceof ServerLevel level) || !(event.getEntity() instanceof The_Leviathan_Entity boss)
                || !TrialState.isPresent(boss.getPersistentData())) return;
        var trial = TrialState.read(boss.getPersistentData(), boss.getUUID());
        if (!event.loadedFromDisk() || trial == null || !matchesHome(boss, level, trial.altar())) {
            TrialState.clear(boss.getPersistentData());
            TrialParty.clear(boss.getPersistentData());
        }
    }

    private static ChunkPos matchingPaidOrigin(The_Leviathan_Entity boss, ServerPlayer player, BlockPos altar) {
        if (boss.getType() != ModEntities.THE_LEVIATHAN.get() || !matchesHome(boss, player.serverLevel(), altar)
                || player.serverLevel().getEntity(boss.getUUID()) != boss) return null;
        if (!(boss.getPersistentData().get(PAID_ORIGIN) instanceof CompoundTag origin)
                || !origin.hasUUID("boss") || !boss.getUUID().equals(origin.getUUID("boss"))
                || !origin.hasUUID("payer") || !player.getUUID().equals(origin.getUUID("payer"))
                || !origin.contains("altar", Tag.TAG_LONG) || origin.getLong("altar") != altar.asLong()
                || !origin.contains("city", Tag.TAG_LONG)) return null;
        return new ChunkPos(origin.getLong("city"));
    }

    /** The given player stands in the same loaded, claimed Sunken City as the armed trial, under the same claim. */
    private static boolean eligibleSite(ServerPlayer player, The_Leviathan_Entity boss, TrialState trial) {
        var level = player.serverLevel();
        if (!hasAltar(level, trial.altar()) || level.getEntity(boss.getUUID()) != boss) return false;
        var current = TrialArena.inspect(player, trial.altar(), boss.blockPosition(), trial.city());
        return current != null && current.team().equals(trial.team()) && current.claimedAt() == trial.claimedAt();
    }

    private static boolean sameTeam(ServerPlayer player, UUID team) {
        var teams = FTBTeamsAPI.api();
        return teams.isManagerLoaded() && teams.getManager().getTeamForPlayer(player)
            .filter(current -> current.isValid() && current.getTeamId().equals(team)
                && current.getMembers().contains(player.getUUID()))
            .isPresent();
    }

    private static boolean hasAltar(ServerLevel level, BlockPos pos) {
        var chunk = TrialArena.loaded(level, pos);
        return chunk != null && chunk.getBlockEntities().get(pos) instanceof AltarOfAbyss_Block_Entity altar
            && !altar.isRemoved() && altar.getLevel() == level;
    }

    private static boolean matchesHome(The_Leviathan_Entity boss, ServerLevel level, BlockPos altar) {
        return level.dimension().equals(Level.OVERWORLD) && GlobalPos.of(level.dimension(), altar).equals(boss.getHomePos());
    }

    private static boolean directCombat(DamageSource source, ServerPlayer player) {
        if (source.getEntity() != player) return false;
        var direct = source.getDirectEntity();
        return source.is(DamageTypes.PLAYER_ATTACK) && direct == player
            || (source.is(DamageTypes.ARROW) || source.is(DamageTypes.TRIDENT))
                && direct instanceof AbstractArrow arrow && arrow.getOwner() == player;
    }

    private static ServerPlayer trialOwner(ServerLevel level, TrialState trial) {
        var owner = level.getServer().getPlayerList().getPlayer(trial.payer());
        return realSurvival(owner, level) ? owner : null;
    }

    private static ServerPlayer direct(CommandSourceStack source) {
        return source.getEntity() instanceof ServerPlayer player && source.source == player
            && realSurvival(player, source.getLevel()) ? player : null;
    }

    private static boolean realSurvival(ServerPlayer player, ServerLevel level) {
        var server = level.getServer();
        return player != null && level.dimension().equals(Level.OVERWORLD) && server.isDedicatedServer()
            && server.usesAuthentication() && server.isSameThread() && player.serverLevel() == level
            && player.isAlive() && !(player instanceof FakePlayer) && !player.hasDisconnected()
            && player.connection != null && player.connection.isAcceptingMessages()
            && player.gameMode.getGameModeForPlayer() == GameType.SURVIVAL
            && server.getPlayerList().getPlayer(player.getUUID()) == player;
    }

    private static int fail(CommandSourceStack source, String message) {
        source.sendFailure(Component.literal(message));
        return 0;
    }
}
