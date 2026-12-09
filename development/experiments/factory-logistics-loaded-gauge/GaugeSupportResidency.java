package dev.atmx.loadedgauge;

import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;

/** A support read may use the current chunk or an out-of-height result with no chunk. */
public final class GaugeSupportResidency {
    private GaugeSupportResidency() {}

    public static boolean canRead(Level level, BlockPos position) {
        if (!(level instanceof ServerLevel server) || level.isOutsideBuildHeight(position)) {
            return true;
        }
        return server.getChunkSource().getChunkNow(
            SectionPos.blockToSectionCoord(position.getX()),
            SectionPos.blockToSectionCoord(position.getZ())) != null;
    }
}
