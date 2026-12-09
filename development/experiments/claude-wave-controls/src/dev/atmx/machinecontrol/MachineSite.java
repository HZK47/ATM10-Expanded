package dev.atmx.machinecontrol;

import dan200.computercraft.shared.computer.blocks.ComputerBlockEntity;
import dan200.computercraft.shared.computer.core.ServerComputer;
import dev.ftb.mods.ftbchunks.api.ClaimedChunkManager;
import dev.ftb.mods.ftbchunks.api.FTBChunksAPI;
import dev.ftb.mods.ftbchunks.api.FTBChunksProperties;
import dev.ftb.mods.ftbchunks.api.Protection;
import dev.ftb.mods.ftblibrary.math.ChunkDimPos;
import dev.ftb.mods.ftbteams.api.FTBTeamsAPI;
import java.util.UUID;
import mekanism.api.security.IBlockSecurityUtils;
import mekanism.common.tile.base.TileEntityMekanism;
import mekanism.common.tile.factory.TileEntityFactory;
import mekanism.common.tile.prefab.TileEntityRecipeMachine;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.phys.Vec3;

/**
 * One authorized computer/machine pair. A site is found only when every check that direct GUI use of the
 * machine would need also passes for the arming player, so a computer never extends anyone's reach.
 * Records compare their block entities by identity: a replaced, broken or reloaded block yields a new
 * object, so a stored site never equals a fresh lookup and the grant closes (stale handle).
 */
record MachineSite(ComputerBlockEntity computer, ServerComputer host, UUID instanceId, BlockPos machinePos,
                   TileEntityMekanism machine, String blockId, UUID team, long computerClaimedAt,
                   long machineClaimedAt) {
    /** Same six-block radius as the packaged Electric Pump park and Matrix observer. */
    private static final double RANGE_SQUARED = 36;
    private static final String PROVIDER_NAMESPACE = "mekanism";

    /** Returns the site behind this computer, or null when any availability or permission check fails. */
    static MachineSite find(ServerPlayer player, BlockPos computerPos) {
        var level = player.serverLevel();
        if (!inside(level, computerPos)) return null;
        var computerChunk = loaded(level, computerPos);
        if (computerChunk == null
                || !(computerChunk.getBlockEntities().get(computerPos) instanceof ComputerBlockEntity computer)
                || computer.getClass() != ComputerBlockEntity.class || computer.isRemoved() || computer.isAdminOnly()
                || computer.getLevel() != level || !computer.isUsable(player)) return null;

        // The machine sits against the computer's back face, so the screen stays free for the player.
        var machinePos = computerPos.relative(computer.getDirection().getOpposite());
        if (!inside(level, machinePos)
                || player.distanceToSqr(Vec3.atCenterOf(computerPos)) > RANGE_SQUARED
                || player.distanceToSqr(Vec3.atCenterOf(machinePos)) > RANGE_SQUARED) return null;
        var machineChunk = loaded(level, machinePos);
        if (machineChunk == null || !(machineChunk.getBlockEntities().get(machinePos) instanceof TileEntityMekanism machine)
                || machine.isRemoved() || machine.getLevel() != level || !supported(machine)
                || machine.getBlockState() != machineChunk.getBlockState(machinePos)) return null;
        var blockKey = BuiltInRegistries.BLOCK.getKey(machine.getBlockState().getBlock());
        if (!PROVIDER_NAMESPACE.equals(blockKey.getNamespace())) return null;

        var host = computer.getServerComputer();
        if (host == null || !host.isOn() || host.getLevel() != level || !host.getPosition().equals(computerPos)) return null;

        // Native Mekanism security: the same check the machine block runs before it opens its GUI.
        if (!IBlockSecurityUtils.INSTANCE.canAccess(player, level, machinePos, machine.getBlockState(), machine)) return null;

        var teams = FTBTeamsAPI.api();
        var chunks = FTBChunksAPI.api();
        if (!teams.isManagerLoaded() || !chunks.isManagerLoaded() || teams.getManager().getServer() != level.getServer())
            return null;
        var team = teams.getManager().getTeamForPlayer(player).orElse(null);
        if (team == null || !team.isValid()) return null;
        var manager = chunks.getManager();
        if (!mayEdit(player, manager, computerPos) || !mayEdit(player, manager, machinePos)) return null;
        var computerClaim = claimedAt(player, manager, team.getTeamId(), computerChunk);
        var machineClaim = claimedAt(player, manager, team.getTeamId(), machineChunk);
        if (computerClaim == null || machineClaim == null) return null;
        return new MachineSite(computer, host, host.getInstanceUUID(), machinePos.immutable(), machine,
            blockKey.toString(), team.getTeamId(), computerClaim, machineClaim);
    }

    /**
     * Processing machines and factories only. Chunk loaders, teleporters, miners, storage, QIO and
     * multiblocks are excluded so a computer cannot toggle chunk activity, movement or bulk extraction.
     */
    static boolean supported(TileEntityMekanism machine) {
        return (machine instanceof TileEntityRecipeMachine<?> || machine instanceof TileEntityFactory<?>)
            && machine.supportsRedstone();
    }

    /** Claim time at this chunk when it belongs to the player's team and grants block edit; otherwise null. */
    private static Long claimedAt(ServerPlayer player, ClaimedChunkManager manager, UUID team, LevelChunk chunk) {
        var claim = manager.getChunk(new ChunkDimPos(player.serverLevel().dimension(), chunk.getPos()));
        if (claim == null || !team.equals(claim.getTeamData().getTeam().getTeamId())
                || !claim.getTeamData().canPlayerUse(player, FTBChunksProperties.BLOCK_EDIT_MODE)) return null;
        return claim.getTimeClaimed();
    }

    /** Physically resident chunk or null. Never requests a load or adds a ticket. */
    private static LevelChunk loaded(ServerLevel level, BlockPos pos) {
        return level.getChunkSource().chunkMap.getChunkToSend(ChunkPos.asLong(pos));
    }

    private static boolean inside(ServerLevel level, BlockPos pos) {
        return !level.isOutsideBuildHeight(pos) && level.getWorldBorder().isWithinBounds(pos);
    }

    private static boolean mayEdit(ServerPlayer player, ClaimedChunkManager claims, BlockPos pos) {
        return player.mayInteract(player.serverLevel(), pos)
            && !claims.shouldPreventInteraction(player, InteractionHand.MAIN_HAND, pos, Protection.EDIT_AND_INTERACT_BLOCK, null);
    }
}
