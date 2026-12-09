package dev.atmx.arspermhold.mixin;

import dev.atmx.arspermhold.SavedTickets;
import java.util.UUID;
import net.minecraft.server.level.ServerLevel;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.ModifyVariable;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * Ars Additions 1.21.1-21.3.0 ChunkLoadingData owns controller ars_additions:chunk_loading. It adds tickets in
 * three places: updateChunk (ritual tick/status), loadChunks (owner login) and the version-0 migration inside
 * validateTickets. The first two take an add flag; forcing it false keeps the ritual's saved ledger and the
 * tickets consistent, because the native false branch removes both. The migration add is dropped outright.
 */
@Mixin(targets = "com.github.jarva.arsadditions.server.storage.ChunkLoadingData", remap = false)
abstract class ChunkLoadingDataHold {
    @ModifyVariable(method = "updateChunk(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;"
        + "Lnet/minecraft/world/level/ChunkPos;Z)Z",
        at = @At("HEAD"), argsOnly = true, ordinal = 0, require = 1, allow = 1, remap = false)
    private static boolean atmx$releaseOnlyUpdate(boolean add) {
        return false;
    }

    @ModifyVariable(method = "loadChunks(Lnet/minecraft/server/MinecraftServer;Ljava/util/UUID;Z)V",
        at = @At("HEAD"), argsOnly = true, ordinal = 0, require = 1, allow = 1, remap = false)
    private static boolean atmx$releaseOnlyLogin(boolean load) {
        return false;
    }

    // The only forceChunk call in validateTickets is the version-0 migration add (add=true, forceTicks=true).
    @Redirect(method = "validateTickets(Lnet/minecraft/server/level/ServerLevel;"
        + "Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V",
        at = @At(value = "INVOKE", target = "Lnet/neoforged/neoforge/common/world/chunk/TicketController;"
            + "forceChunk(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;IIZZ)Z"),
        require = 1, allow = 1, remap = false)
    private static boolean atmx$dropMigrationAdd(TicketController controller, ServerLevel level, UUID owner,
                                                 int chunkX, int chunkZ, boolean add, boolean forceTicks) {
        return false;
    }

    // Native validation keeps owners still listed in the ledger; retire the rest of the partition afterwards so
    // no saved ritual ticket is reattached. The native vanilla force-load migration release still runs first.
    @Inject(method = "validateTickets(Lnet/minecraft/server/level/ServerLevel;"
        + "Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V",
        at = @At("RETURN"), require = 1, allow = 1, remap = false)
    private static void atmx$retireSavedRituals(ServerLevel level, TicketHelper tickets, CallbackInfo callback) {
        SavedTickets.retire(tickets);
    }
}
