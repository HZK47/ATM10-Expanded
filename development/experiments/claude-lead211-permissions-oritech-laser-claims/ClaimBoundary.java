package dev.atmx.oritechlaserclaims;

import dev.ftb.mods.ftbchunks.FTBChunksWorldConfig;
import dev.ftb.mods.ftbchunks.api.ClaimedChunk;
import dev.ftb.mods.ftbchunks.api.FTBChunksAPI;
import dev.ftb.mods.ftbchunks.api.FTBChunksProperties;
import dev.ftb.mods.ftblibrary.math.ChunkDimPos;
import dev.ftb.mods.ftbteams.api.property.PrivacyMode;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;

/**
 * Server-side claim check for the Oritech 1.2.13 Enderic Laser (Laser Arm).
 *
 * <p>The laser acts on blocks up to its configured range away. Its default behaviour calls
 * {@code Level.destroyBlock} directly, and none of its block behaviours post {@code BlockEvent.BreakEvent}
 * or call Oritech's own {@code OritechPlatform.canPlayerBreakBlock}, so FTB Chunks never sees the change.
 * This class applies the FTB Chunks piston rule ({@link ClaimRule}) between the laser's own position and
 * the targeted block. It reads loaded claim data only, and never loads chunks or writes blocks.
 *
 * <p>Administrator settings: the check is active only while FTB Chunks {@code piston_protection} is true
 * and {@code disable_protection} is false, the same switches FTB uses for vanilla pistons. A team that
 * wants other teams' lasers to work in its land sets block edits to public.
 */
public final class ClaimBoundary {
    private ClaimBoundary() {}

    public static boolean denies(Level level, BlockPos source, BlockPos target) {
        if (!(level instanceof ServerLevel) || source == null || target == null || sameChunk(source, target) || !active()) {
            return false;
        }
        var manager = FTBChunksAPI.api().getManager();
        ClaimedChunk targetChunk = manager.getChunk(new ChunkDimPos(level, target));
        if (targetChunk == null) {
            return false;
        }
        ClaimedChunk sourceChunk = manager.getChunk(new ChunkDimPos(level, source));
        if (sourceChunk == targetChunk) {
            return false;
        }
        var targetTeam = targetChunk.getTeamData().getTeam();
        UUID sourceTeam = sourceChunk == null ? null : sourceChunk.getTeamData().getTeam().getTeamId();
        boolean targetEditPublic = targetTeam.getProperty(FTBChunksProperties.BLOCK_EDIT_MODE) == PrivacyMode.PUBLIC;
        return ClaimRule.prevents(sourceTeam, targetTeam.getTeamId(), targetEditPublic);
    }

    private static boolean sameChunk(BlockPos source, BlockPos target) {
        return (source.getX() >> 4) == (target.getX() >> 4) && (source.getZ() >> 4) == (target.getZ() >> 4);
    }

    private static boolean active() {
        return FTBChunksAPI.api().isManagerLoaded()
            && FTBChunksWorldConfig.PISTON_PROTECTION.get()
            && !FTBChunksWorldConfig.DISABLE_PROTECTION.get();
    }
}
