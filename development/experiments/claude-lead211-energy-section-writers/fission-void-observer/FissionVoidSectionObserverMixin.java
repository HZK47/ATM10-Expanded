package dev.atmx.ncvoidobserver.mixin;

import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.chunk.LevelChunkSection;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/**
 * ENERGY-03 compatibility: NuclearCraft 1.3.14 PrimedFissionBombEntity.voidSection(level, chunkX, sectionY, chunkZ)
 * replaces an unprotected loaded section wholesale with `new LevelChunkSection(biomes)` stored straight into
 * LevelChunk.getSections(). That array store bypasses every block-state observer (LevelChunk.setBlockState and the
 * PalettedContainer indexed writers), so a surveyed Stellar sector inside the crater would stay "valid" while loaded.
 *
 * Immediately before that replacement this clears each non-air cell of the section being discarded through the
 * native LevelChunkSection.setBlockState(x, y, z, AIR, false) path (getAndSetUnchecked -> getAndSet(int, T)),
 * which any bound palette observer already sees. The old section object is dropped by NuclearCraft right after,
 * so the visible result is unchanged: the same all-air section, the same block-entity and light handling.
 * No dependency on the Stellar console: if no observer is bound, these writes only touch the discarded object.
 */
@Mixin(targets = "igentuman.nc.entity.PrimedFissionBombEntity", remap = false)
abstract class FissionVoidSectionObserverMixin {
    @Inject(method = "voidSection(Lnet/minecraft/server/level/ServerLevel;III)V",
        at = @At(value = "NEW", target = "net/minecraft/world/level/chunk/LevelChunkSection"),
        require = 1, allow = 1, remap = false)
    private void atmx$clearThroughObservedSetter(ServerLevel level, int chunkX, int sectionY, int chunkZ,
                                                 CallbackInfo callback) {
        LevelChunk chunk = level.getChunkSource().getChunkNow(chunkX, chunkZ);
        if (chunk == null) return;
        int index = chunk.getSectionIndexFromSectionY(sectionY);
        if (index < 0 || index >= chunk.getSectionsCount()) return;
        LevelChunkSection discarded = chunk.getSection(index);
        if (discarded.hasOnlyAir()) return;
        BlockState air = Blocks.AIR.defaultBlockState();
        for (int y = 0; y < 16; y++) {
            for (int z = 0; z < 16; z++) {
                for (int x = 0; x < 16; x++) {
                    if (!discarded.getBlockState(x, y, z).isAir()) {
                        discarded.setBlockState(x, y, z, air, false);
                    }
                }
            }
        }
    }
}
