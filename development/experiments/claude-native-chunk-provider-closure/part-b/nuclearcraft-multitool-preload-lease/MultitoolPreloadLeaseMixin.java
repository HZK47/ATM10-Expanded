package dev.atmx.ncmultitoollease.mixin;

import java.util.Comparator;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.TicketType;
import net.minecraft.world.level.ChunkPos;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

/**
 * NuclearCraft 1.3.14 MultitoolItem.tickTasks() preloads the linked TNT or Pu-239 bomb chunk with a persistent,
 * force-ticking NeoForge ticket on the nuclearcraft:pu_239_bomb controller, which has no validation callback.
 * The multitool never releases it: after TNT detonation, or when the linked block is gone, the ticket stays
 * forever and is reinstated after every restart. This replaces only that single add with a vanilla timed region
 * ticket at the same level (distance 2 -> level 31, entity ticking at the centre chunk). It is never saved and
 * expires after LIFESPAN ticks, long enough for the two scheduler ticks plus the 80-tick TNT fuse.
 * The armed Pu239BombBE still forces and releases its own native ticket; that path is untouched.
 */
@Mixin(targets = "igentuman.nc.item.MultitoolItem", remap = false)
abstract class MultitoolPreloadLeaseMixin {
    @Unique
    private static final int ATMX_LIFESPAN_TICKS = 200;

    @Unique
    private static final TicketType<ChunkPos> ATMX_PRELOAD =
        TicketType.create("atmx_nc_multitool_preload", Comparator.comparingLong(ChunkPos::toLong), ATMX_LIFESPAN_TICKS);

    @Redirect(method = "tickTasks()V",
        at = @At(value = "INVOKE",
            target = "Lnet/neoforged/neoforge/common/world/chunk/TicketController;forceChunk(Lnet/minecraft/server/level/ServerLevel;Lnet/minecraft/core/BlockPos;IIZZ)Z"),
        require = 1, allow = 1, remap = false)
    private static boolean atmx$timedPreload(TicketController controller, ServerLevel level, BlockPos owner,
                                             int chunkX, int chunkZ, boolean add, boolean ticking) {
        ChunkPos chunk = new ChunkPos(chunkX, chunkZ);
        level.getChunkSource().addRegionTicket(ATMX_PRELOAD, chunk, 2, chunk);
        return true;
    }
}
