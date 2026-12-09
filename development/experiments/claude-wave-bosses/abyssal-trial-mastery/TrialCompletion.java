package dev.atmx.leviathantrial;

import com.github.L_Ender.cataclysm.entity.AnimationMonster.BossMonsters.The_Leviathan.The_Leviathan_Entity;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.mojang.logging.LogUtils;
import dev.atmx.progression.DiscoveryRecords;
import dev.atmx.progression.DiscoveryRecords.Origin;
import dev.atmx.progression.DiscoveryRecords.Subject;
import java.util.List;
import java.util.UUID;
import java.util.function.Predicate;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Pose;
import org.slf4j.Logger;

/**
 * Personal trial records from a committed native trial death. The payout path in {@link AbyssalTrial#reward} owns the
 * items; this class only records who earned a personal step, after Cataclysm's own death and drop path returned.
 *
 * <p>Ladder: Abyssal Victory (first completion, unchanged from 0.1.1) → Return to the Abyss (second) → Abyssal Mastery
 * (third, unlocks the Deep Trial). A Deep Trial completion by a player who already held Abyssal Mastery records Deep
 * Victory. Each committed fight advances each credited player by at most one ladder step.
 */
public final class TrialCompletion {
    static final ResourceLocation MILESTONE = id("abyssal_victory");
    static final ResourceLocation RETURN = id("abyssal_return");
    static final ResourceLocation MASTERY = id("abyssal_mastery");
    static final ResourceLocation DEEP_VICTORY = id("deep_victory");
    static final List<ResourceLocation> LADDER = List.of(MILESTONE, RETURN, MASTERY);
    static final ResourceLocation WITNESS = id("committed_native_trial");
    static final String CRITERION = "witnessed";
    private static final Logger LOGGER = LogUtils.getLogger();

    private TrialCompletion() {}

    private static ResourceLocation id(String path) {
        return ResourceLocation.fromNamespaceAndPath("atmxleviathantrial", path);
    }

    public static void aroundDeath(The_Leviathan_Entity boss, DamageSource source, Operation<Void> nativeDeath) {
        boolean live = boss.level() instanceof ServerLevel level && level.getServer().isSameThread() && boss.getPose() != Pose.DYING;
        var before = live ? TrialState.read(boss.getPersistentData(), boss.getUUID()) : null;
        // Damage events run before die(), so the party already holds the final hit's contribution here.
        var party = live ? TrialParty.read(boss.getPersistentData(), boss.getUUID()) : null;
        nativeDeath.call(source);
        if (before == null || before.stage() != TrialState.Stage.PHASE_STARTED || boss.getPose() != Pose.DYING
                || !(boss.level() instanceof ServerLevel level)) return;
        var after = TrialState.read(boss.getPersistentData(), boss.getUUID());
        if (!confirmed(before, after, boss.isDeadOrDying())) return;

        // SPENT is written only by the payout path after it accepted this exact direct final hit.
        var finisher = source.getEntity() instanceof ServerPlayer player ? player.getUUID() : null;
        var fought = party != null ? party : TrialParty.fresh(boss.getUUID(), TrialPhase.Variant.STANDARD);
        for (UUID credited : fought.credited(boss.getMaxHealth(), finisher)) {
            var player = level.getServer().getPlayerList().getPlayer(credited);
            try {
                if (AbyssalTrial.creditable(player, boss, before)) credit(player, fought.variant());
            } catch (RuntimeException failure) {
                LOGGER.warn("The native Abyssal Trial finished, but recording a personal step failed.", failure);
            }
        }
    }

    static boolean confirmed(TrialState before, TrialState after, boolean nativeDeathCommitted) {
        return nativeDeathCommitted && before != null && before.stage() == TrialState.Stage.PHASE_STARTED
            && before.advance(TrialState.Stage.SPENT).equals(after);
    }

    /** The first ladder step not yet recorded, or null when the ladder is complete. */
    static ResourceLocation nextStep(Predicate<ResourceLocation> recorded) {
        for (var step : LADDER) {
            if (!recorded.test(step)) return step;
        }
        return null;
    }

    /** Deep Victory needs mastery held before this fight, so one fight never yields both. */
    static boolean earnsDeepVictory(TrialPhase.Variant variant, boolean masteredBefore) {
        return variant == TrialPhase.Variant.DEEP && masteredBefore;
    }

    private static void credit(ServerPlayer player, TrialPhase.Variant variant) {
        var level = player.serverLevel();
        boolean masteredBefore = recorded(level, player, MASTERY);
        var step = nextStep(milestone -> recorded(level, player, milestone));
        if (step != null) record(player, step);
        if (earnsDeepVictory(variant, masteredBefore)) record(player, DEEP_VICTORY);
        refresh(player);
    }

    private static void record(ServerPlayer player, ResourceLocation milestone) {
        var result = DiscoveryRecords.recordPlayerWitness(player, Subject.player(player), milestone, Origin.PERSONAL_VICTORY, WITNESS);
        if (result == DiscoveryRecords.Result.STORE_UNAVAILABLE || result == DiscoveryRecords.Result.DENIED) {
            LOGGER.warn("The native Abyssal Trial finished, but the personal record {} was {}.", milestone, result);
        }
    }

    static boolean recorded(ServerLevel level, ServerPlayer player, ResourceLocation milestone) {
        return DiscoveryRecords.find(level, Subject.player(player), milestone, Origin.PERSONAL_VICTORY)
            .filter(record -> WITNESS.equals(record.witness()) && record.actor().filter(player.getUUID()::equals).isPresent())
            .isPresent();
    }

    static int completedSteps(ServerPlayer player) {
        var level = player.serverLevel();
        int steps = 0;
        for (var step : LADDER) {
            if (recorded(level, player, step)) steps++;
        }
        return steps;
    }

    /** Restores every recorded milestone's advancement. Returns whether the first victory is recorded. */
    static boolean refresh(ServerPlayer player) {
        var level = player.serverLevel();
        var advancements = level.getServer().getAdvancements();
        boolean first = false;
        for (var milestone : List.of(MILESTONE, RETURN, MASTERY, DEEP_VICTORY)) {
            if (!recorded(level, player, milestone)) continue;
            first |= milestone.equals(MILESTONE);
            var advancement = advancements.get(milestone);
            if (advancement != null) player.getAdvancements().award(advancement, CRITERION);
        }
        return first;
    }
}
