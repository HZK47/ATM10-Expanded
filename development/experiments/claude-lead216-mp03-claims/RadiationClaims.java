package dev.atmx.radiationclaims;

import dev.ftb.mods.ftbchunks.FTBChunksWorldConfig;
import dev.ftb.mods.ftbchunks.api.ClaimedChunk;
import dev.ftb.mods.ftbchunks.api.FTBChunksAPI;
import dev.ftb.mods.ftblibrary.math.ChunkDimPos;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.UUID;
import java.util.function.Supplier;
import mekanism.common.lib.radiation.RadiationSource;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;

/**
 * Server-side claim filter for Mekanism 10.7.19 world radiation readings.
 *
 * <p>{@code RadiationManager} reads the level at a position in exactly two places, {@code getRadiationLevel(Level,
 * BlockPos)} and {@code getRadiationLevelAndMaxMagnitude(Entity)}. Both call {@code RadiationLevelData
 * .getRadiationLevelAndMaxMagnitude(BlockPos)}, which sums {@code magnitude / max(1, distSqr)} over the sources whose
 * tracked cuboid holds the position. The manager mixin records the level for the duration of that call; the data
 * mixin passes the native source iterator through {@link #filter}, which drops sources that {@link ClaimRule}
 * excludes. Sources are never removed, changed or decayed here, and no chunk is loaded or written.
 *
 * <p>Administrator switch: the filter is active only while the FTB Chunks manager is loaded and
 * {@code disable_protection} is false.
 */
public final class RadiationClaims {
    private static final ThreadLocal<ServerLevel> LEVEL = new ThreadLocal<>();

    private RadiationClaims() {}

    public static <T> T within(Level level, Supplier<T> reading) {
        if (!(level instanceof ServerLevel server)) {
            return reading.get();
        }
        ServerLevel previous = LEVEL.get();
        LEVEL.set(server);
        try {
            return reading.get();
        } finally {
            if (previous == null) {
                LEVEL.remove();
            } else {
                LEVEL.set(previous);
            }
        }
    }

    public static Iterator<RadiationSource> filter(Iterator<RadiationSource> sources, BlockPos queried) {
        ServerLevel level = LEVEL.get();
        if (level == null || queried == null || !active()) {
            return sources;
        }
        UUID queriedTeam = team(level, queried);
        if (queriedTeam == null) {
            return sources;
        }
        return new Iterator<>() {
            private RadiationSource next;

            @Override
            public boolean hasNext() {
                while (next == null && sources.hasNext()) {
                    RadiationSource candidate = sources.next();
                    BlockPos origin = candidate.getPosition();
                    if (sameChunk(origin, queried) || !ClaimRule.excludes(team(level, origin), queriedTeam)) {
                        next = candidate;
                    }
                }
                return next != null;
            }

            @Override
            public RadiationSource next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                RadiationSource result = next;
                next = null;
                return result;
            }
        };
    }

    private static UUID team(ServerLevel level, BlockPos position) {
        ClaimedChunk chunk = FTBChunksAPI.api().getManager().getChunk(new ChunkDimPos(level, position));
        return chunk == null ? null : chunk.getTeamData().getTeam().getTeamId();
    }

    private static boolean sameChunk(BlockPos a, BlockPos b) {
        return (a.getX() >> 4) == (b.getX() >> 4) && (a.getZ() >> 4) == (b.getZ() >> 4);
    }

    private static boolean active() {
        return FTBChunksAPI.api().isManagerLoaded() && !FTBChunksWorldConfig.DISABLE_PROTECTION.get();
    }
}
