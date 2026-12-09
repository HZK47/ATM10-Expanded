package dev.atmx.arsaddchunkhold.mixin;

import com.github.jarva.arsadditions.server.storage.ChunkLoadingData;
import dev.atmx.arsaddchunkhold.RitualChunkHold;
import java.util.UUID;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.ChunkPos;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.Redirect;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Ars Additions 1.21.1-21.3.0 ChunkLoadingData is the only owner of controller ars_additions:chunk_loading.
 * It adds tickets in three places: static updateChunk (ritual tick and status), loadChunks (owner login replay)
 * and the version-0 migration inside validateTickets. All three adds are refused; every release passes through.
 */
@Mixin(value = ChunkLoadingData.class, remap = false)
abstract class ChunkLoadingDataMixin {
    // (a) No ledger entry and no ticket on add; release (add=false) runs the native removal.
    @Inject(method = "updateChunk(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;"
        + "Lnet/minecraft/world/level/ChunkPos;Z)Z",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private static void atmx$refuseAdd(ServerLevel level, UUID owner, ChunkPos chunk, boolean add,
                                       CallbackInfoReturnable<Boolean> callback) {
        if (RitualChunkHold.refusesAdd(add)) {
            callback.setReturnValue(false);
        }
    }

    // (b) Owner login replay (load=true) is skipped; logout (load=false) still releases.
    @Inject(method = "loadChunks(Lnet/minecraft/server/MinecraftServer;Ljava/util/UUID;Z)V",
        at = @At("HEAD"), cancellable = true, require = 1, allow = 1, remap = false)
    private static void atmx$refuseLoginReplay(MinecraftServer server, UUID owner, boolean load, CallbackInfo callback) {
        if (RitualChunkHold.refusesAdd(load)) {
            callback.cancel();
        }
    }

    // (c) The single forceChunk in validateTickets is the version-0 migration add. It is not called; the
    // native vanilla setChunkForced(false) release before it still runs.
    @Redirect(method = "validateTickets(Lnet/minecraft/server/level/ServerLevel;"
        + "Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V",
        at = @At(value = "INVOKE", target = "Lnet/neoforged/neoforge/common/world/chunk/TicketController;"
            + "forceChunk(Lnet/minecraft/server/level/ServerLevel;Ljava/util/UUID;IIZZ)Z"),
        require = 1, allow = 1, remap = false)
    private static boolean atmx$dropMigrationAdd(TicketController controller, ServerLevel level, UUID owner,
                                                 int chunkX, int chunkZ, boolean add, boolean forceTicks) {
        return false;
    }

    // (d) Native validation keeps owners still listed in the ledger. Retire the whole remaining partition
    // (entity and block) before NeoForge reinstates saved tickets.
    @Inject(method = "validateTickets(Lnet/minecraft/server/level/ServerLevel;"
        + "Lnet/neoforged/neoforge/common/world/chunk/TicketHelper;)V",
        at = @At("RETURN"), require = 1, allow = 1, remap = false)
    private static void atmx$retireSaved(ServerLevel level, TicketHelper tickets, CallbackInfo callback) {
        RitualChunkHold.retire(tickets);
    }
}
