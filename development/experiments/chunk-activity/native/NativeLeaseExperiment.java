package atm10expanded.activity;

import java.util.Collections;
import java.util.EnumMap;
import java.util.IdentityHashMap;
import java.util.Map;
import java.util.Set;

import com.mojang.logging.LogUtils;
import mekanism.api.energy.IEnergyConversionHelper;
import mekanism.common.config.MekanismConfig;
import mekanism.common.tile.machine.TileEntityDimensionalStabilizer;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.phys.BlockHitResult;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.level.LevelEvent;
import net.neoforged.neoforge.event.server.ServerStoppingEvent;
import net.neoforged.neoforge.event.tick.ServerTickEvent;
import org.slf4j.Logger;

@Mod("atmxactivitylease")
public final class NativeLeaseExperiment {
    private static final Logger LOGGER = LogUtils.getLogger();
    private static final AdmissionPlanner.Limits LIMITS = new AdmissionPlanner.Limits(25, 9, 4, 0, 3, 10);
    private static final Map<MinecraftServer, Session> SESSIONS = new IdentityHashMap<>();
    private static final Set<MinecraftServer> FAILED = Collections.newSetFromMap(new IdentityHashMap<>());

    private static final class Session {
        final PoweredResidency coordinator;
        PoweredResidency.Tick report;

        Session(MinecraftServer server) {
            coordinator = new PoweredResidency(server, LIMITS);
        }
    }

    public NativeLeaseExperiment() {
        NeoForge.EVENT_BUS.addListener(NativeLeaseExperiment::registerCommands);
        NeoForge.EVENT_BUS.addListener(NativeLeaseExperiment::reconcile);
        NeoForge.EVENT_BUS.addListener(NativeLeaseExperiment::unload);
        NeoForge.EVENT_BUS.addListener(NativeLeaseExperiment::stop);
    }

    // Called from the existing server-side tile tick. A loaded anchor is the only bootstrap.
    public static void observe(TileEntityDimensionalStabilizer tile) {
        if (!StabilizerMode.controls(tile) || !(tile.getLevel() instanceof ServerLevel level)) return;
        var server = level.getServer();
        if (FAILED.contains(server)) return;
        var session = SESSIONS.get(server);
        if (session != null && session.coordinator.contains(tile)) return;
        var team = LiveResidencyPolicy.ownerTeam(tile);
        if (team.isEmpty() || !StabilizerMode.permits(tile, LiveResidencyPolicy.ownerId(tile),
                team.get().getTeamId().toString())) return;
        try {
            SESSIONS.computeIfAbsent(server, Session::new).coordinator.registerOwned(tile);
        } catch (RuntimeException error) {
            suspend(server, error);
        }
    }

    public static boolean suppressesLegacy(TileEntityDimensionalStabilizer tile) {
        return StabilizerMode.controls(tile) || PoweredResidency.manages(tile);
    }

    public static String status(TileEntityDimensionalStabilizer tile) {
        var mode = StabilizerMode.mode(tile);
        if ("vanilla".equals(mode)) return "Native stabilizer mode.";
        if (StabilizerMode.DISABLED.equals(mode)) return "Artificial chunk activity is disabled.";
        var profile = switch (mode) {
            case StabilizerMode.MACHINERY -> "Compatible machinery and data";
            case StabilizerMode.ENTITIES -> "Compatible entities and data";
            default -> "Data residency";
        };
        if (!MekanismConfig.general.allowChunkloading.get()) {
            return profile + " is suspended by the server chunk-loading setting.";
        }
        var team = LiveResidencyPolicy.ownerTeam(tile);
        if (team.isEmpty() || !StabilizerMode.permits(tile, LiveResidencyPolicy.ownerId(tile),
                team.get().getTeamId().toString())) {
            return profile + " is suspended until the current owner and FTB team authorize it.";
        }
        var level = (ServerLevel) tile.getLevel();
        var server = level.getServer();
        if (FAILED.contains(server)) return profile + " is suspended after a server reconciliation error.";
        var session = SESSIONS.get(server);
        if (session == null || session.report == null) return profile + " is waiting for its loaded controller.";
        var report = session.report;
        var source = PoweredResidency.sourceKey(tile, level);
        var amounts = new EnumMap<AdmissionPlanner.Outcome, Integer>(AdmissionPlanner.Outcome.class);
        int loading = 0, unavailable = 0;
        for (var decision : report.plan().decisions()) {
            if (!source.equals(decision.request().source())) continue;
            if (report.loading().contains(decision.request().center())) loading++;
            else if (report.unavailable().contains(decision.request().center())) unavailable++;
            else amounts.merge(decision.outcome(), 1, Integer::sum);
        }
        long joules = report.chargedJoules().getOrDefault(source, 0L)
                + ScopedMachineTicks.chargedTo(level, tile) + ScopedEntityTicks.chargedTo(level, tile);
        long fe = IEnergyConversionHelper.INSTANCE.feConversion().convertTo(joules);
        return profile + ", " + tile.getChunkSet().size() + " selected, " + fe + " FE last tick, "
                + loading + " loading, " + unavailable + " unavailable. Last admission results " + amounts + ".";
    }

    private static void registerCommands(RegisterCommandsEvent event) {
        event.getDispatcher().register(Commands.literal("atmxchunk")
                .then(Commands.literal("status").executes(context -> control(context.getSource(), "status")))
                .then(Commands.literal("data").executes(context -> control(context.getSource(), StabilizerMode.DATA)))
                .then(Commands.literal("machinery").executes(context -> control(context.getSource(), StabilizerMode.MACHINERY)))
                .then(Commands.literal("entities").executes(context -> control(context.getSource(), StabilizerMode.ENTITIES)))
                .then(Commands.literal("disabled").executes(context -> control(context.getSource(), StabilizerMode.DISABLED))));
    }

    private static int control(CommandSourceStack source, String action) {
        if (!(source.getEntity() instanceof ServerPlayer player) || !LiveResidencyPolicy.connected(player)) {
            return fail(source, "Only a connected player can control a stabilizer.");
        }
        if (!(player.pick(player.blockInteractionRange(), 0, false) instanceof BlockHitResult hit)) {
            return fail(source, "Look at your Dimensional Stabilizer within interaction range.");
        }
        var level = player.serverLevel();
        var pos = hit.getBlockPos();
        if (hit.getType() != net.minecraft.world.phys.HitResult.Type.BLOCK
                || level.getChunkSource().getChunkNow(pos.getX() >> 4, pos.getZ() >> 4) == null
                || !(level.getBlockEntity(pos) instanceof TileEntityDimensionalStabilizer tile)) {
            return fail(source, "Look at your Dimensional Stabilizer within interaction range.");
        }
        var owner = LiveResidencyPolicy.ownerId(tile);
        if (!player.getUUID().equals(owner)) {
            return fail(source, "Only this stabilizer's Mekanism owner can view or change its activity mode.");
        }
        if ("status".equals(action)) {
            source.sendSuccess(() -> Component.literal(status(tile)), false);
            return 1;
        }
        var team = LiveResidencyPolicy.ownerTeam(tile);
        if (!StabilizerMode.DISABLED.equals(action)) {
            if (team.isEmpty() || !LiveResidencyPolicy.allowedSelection(level, team.get(),
                    Set.of(new ChunkPos(pos))).contains(new ChunkPos(pos))) {
                return fail(source, "Powered activity requires the owner's current FTB team to have access at this location.");
            }
        }
        if (StabilizerMode.ENTITIES.equals(action)
                && tile.getEnergyContainer().getMaxEnergy() < StabilizerPayments.joulesFor(ScopedEntityTicks.ENTITY_FE)) {
            return fail(source, "Entity activity needs stabilizer storage of at least " + ScopedEntityTicks.ENTITY_FE + " FE.");
        }
        var session = SESSIONS.get(level.getServer());
        if (session != null) session.coordinator.unregister(tile);
        StabilizerMode.set(tile, action, owner, team.map(value -> value.getTeamId()).orElse(null));
        observe(tile);
        source.sendSuccess(() -> Component.literal(status(tile)), false);
        return 1;
    }

    private static int fail(CommandSourceStack source, String message) {
        source.sendFailure(Component.literal(message));
        return 0;
    }

    private static void reconcile(ServerTickEvent.Post event) {
        var server = event.getServer();
        var session = SESSIONS.get(server);
        if (session == null) return;
        try {
            session.report = session.coordinator.tickOwned();
            if (session.coordinator.isEmpty()) {
                session.coordinator.close();
                SESSIONS.remove(server);
            }
        } catch (RuntimeException error) {
            suspend(server, error);
        }
    }

    private static void unload(LevelEvent.Unload event) {
        if (!(event.getLevel() instanceof ServerLevel level)) return;
        DimensionWakeGate.release(level);
        var server = level.getServer();
        var session = SESSIONS.get(server);
        if (session == null) return;
        try {
            session.coordinator.releaseLevel(level);
            session.report = null;
        } catch (RuntimeException error) {
            suspend(server, error);
        }
    }

    private static void stop(ServerStoppingEvent event) {
        var server = event.getServer();
        DimensionWakeGate.stop(server);
        var session = SESSIONS.remove(server);
        FAILED.remove(server);
        if (session != null) session.coordinator.close();
    }

    private static void suspend(MinecraftServer server, RuntimeException failure) {
        FAILED.add(server);
        var session = SESSIONS.remove(server);
        if (session != null) {
            try {
                session.coordinator.close();
            } catch (RuntimeException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
        }
        LOGGER.error("Suspended ATM10 Expanded data residency for this server session", failure);
    }
}
