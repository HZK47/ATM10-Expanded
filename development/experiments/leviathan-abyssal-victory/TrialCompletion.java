package dev.atmx.leviathantrial;

import com.github.L_Ender.cataclysm.entity.AnimationMonster.BossMonsters.The_Leviathan.The_Leviathan_Entity;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.mojang.logging.LogUtils;
import dev.atmx.progression.DiscoveryRecords;
import dev.atmx.progression.DiscoveryRecords.Origin;
import dev.atmx.progression.DiscoveryRecords.Subject;
import java.util.UUID;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.damagesource.DamageSource;
import net.minecraft.world.entity.Pose;
import org.slf4j.Logger;

/** Personal first completion from a fresh native trial finish. The repeat loot path still owns its payout. */
public final class TrialCompletion {
    static final ResourceLocation MILESTONE = ResourceLocation.fromNamespaceAndPath("atmxleviathantrial", "abyssal_victory");
    static final ResourceLocation WITNESS = ResourceLocation.fromNamespaceAndPath("atmxleviathantrial", "committed_native_trial");
    static final String CRITERION = "witnessed";
    private static final Logger LOGGER = LogUtils.getLogger();

    private TrialCompletion() {}

    public static void aroundDeath(The_Leviathan_Entity boss, DamageSource source, Operation<Void> nativeDeath) {
        var before = boss.level() instanceof ServerLevel level && level.getServer().isSameThread()
            && boss.getPose() != Pose.DYING ? TrialState.read(boss.getPersistentData(), boss.getUUID()) : null;
        nativeDeath.call(source);
        if (before == null || before.stage() != TrialState.Stage.PHASE_STARTED || boss.getPose() != Pose.DYING
                || !(source.getEntity() instanceof ServerPlayer player)) return;
        var after = TrialState.read(boss.getPersistentData(), boss.getUUID());
        if (!confirmed(before, after, player.getUUID(), boss.isDeadOrDying())) return;

        // The existing LOWEST drop path produced the fresh SPENT record with exact native source and arena checks.
        // Record the completed combat event after the original native death and its drop path have returned.
        try {
            var result = DiscoveryRecords.recordPlayerWitness(player, Subject.player(player), MILESTONE, Origin.PERSONAL_VICTORY, WITNESS);
            if (result == DiscoveryRecords.Result.RECORDED || result == DiscoveryRecords.Result.ALREADY_RECORDED) {
                refresh(player);
            } else if (result == DiscoveryRecords.Result.STORE_UNAVAILABLE) {
                LOGGER.warn("The native Abyssal Trial finished, but the personal victory store could not record it.");
            }
        } catch (RuntimeException failure) {
            LOGGER.warn("The native Abyssal Trial finished, but displaying the personal victory failed.", failure);
        }
    }

    static boolean confirmed(TrialState before, TrialState after, UUID finisher, boolean nativeDeathCommitted) {
        return nativeDeathCommitted && before != null && before.stage() == TrialState.Stage.PHASE_STARTED
            && before.payer().equals(finisher) && before.advance(TrialState.Stage.SPENT).equals(after);
    }

    static boolean refresh(ServerPlayer player) {
        var level = player.serverLevel();
        var receipt = DiscoveryRecords.find(level, Subject.player(player), MILESTONE, Origin.PERSONAL_VICTORY)
            .filter(record -> WITNESS.equals(record.witness()) && record.actor().filter(player.getUUID()::equals).isPresent());
        if (receipt.isEmpty()) return false;
        var advancement = level.getServer().getAdvancements().get(MILESTONE);
        if (advancement != null) {
            player.getAdvancements().award(advancement, CRITERION);
        }
        return true;
    }
}
