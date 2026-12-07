package atm10expanded.activity;

import java.util.HashSet;
import java.util.Optional;
import java.util.Set;
import java.util.UUID;

import dev.ftb.mods.ftbchunks.api.FTBChunksAPI;
import dev.ftb.mods.ftblibrary.math.ChunkDimPos;
import dev.ftb.mods.ftbteams.api.FTBTeamsAPI;
import dev.ftb.mods.ftbteams.api.Team;
import mekanism.common.tile.machine.TileEntityDimensionalStabilizer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.ChunkPos;
import net.neoforged.neoforge.common.util.FakePlayer;

/** Reads the current installed ownership, claims, and player tracking authorities on the server thread. */
public final class LiveResidencyPolicy {
    private LiveResidencyPolicy() {}

    public static Optional<Team> ownerTeam(TileEntityDimensionalStabilizer tile) {
        if (!FTBTeamsAPI.api().isManagerLoaded()) return Optional.empty();
        var owner = ownerId(tile);
        if (owner == null) return Optional.empty();
        return FTBTeamsAPI.api().getManager().getTeamForPlayerID(owner).filter(team -> team.getMembers().contains(owner));
    }

    static UUID ownerId(TileEntityDimensionalStabilizer tile) {
        return tile.getSecurity() == null ? null : tile.getSecurity().getOwnerUUID();
    }

    public static Set<ChunkPos> allowedSelection(ServerLevel level, Team team, Set<ChunkPos> selection) {
        if (!FTBChunksAPI.api().isManagerLoaded()) return Set.of();
        var manager = FTBChunksAPI.api().getManager();
        var allowed = new HashSet<ChunkPos>();
        for (var position : selection) {
            var claim = manager.getChunk(new ChunkDimPos(level.dimension(), position));
            if (claim == null || claim.getTeamData().getTeam().getTeamId().equals(team.getTeamId())) {
                allowed.add(position);
            }
        }
        return Set.copyOf(allowed);
    }

    static boolean hasConnectedMember(Team team) {
        return team.getOnlineMembers().stream().anyMatch(LiveResidencyPolicy::connected);
    }

    public static boolean isNaturallyTracked(ServerLevel level, ChunkPos position) {
        return level.players().stream().filter(LiveResidencyPolicy::connected)
                .anyMatch(player -> player.getChunkTrackingView().contains(position));
    }

    static boolean connected(ServerPlayer player) {
        return !(player instanceof FakePlayer) && player.connection != null && !player.hasDisconnected()
                && player.connection.isAcceptingMessages();
    }
}
