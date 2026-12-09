package dev.atmx.stellarsectors;

import dev.atmx.stellar.accounting.StellarBatchLedger.Identity;
import dev.ftb.mods.ftbchunks.api.FTBChunksAPI;
import dev.ftb.mods.ftbchunks.api.Protection;
import dev.ftb.mods.ftblibrary.math.ChunkDimPos;
import es.degrassi.mmreborn.api.Structure;
import es.degrassi.mmreborn.common.entity.MachineControllerEntity;
import es.degrassi.mmreborn.common.machine.DynamicMachine;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.BitSet;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.storage.LevelResource;
import net.minecraft.world.phys.Vec3;
import net.neoforged.neoforge.common.util.FakePlayer;

/**
 * Verifies the loaded Stellar controller, its loaded coolant port sector, and an adjacent loaded donor chunk
 * against persisted sector snapshots and FTB Chunks claims without force-loading passive casing chunks.
 */
public final class StellarLoadedCoolantSite {
    private static final ResourceLocation RING = ResourceLocation.fromNamespaceAndPath("atm10expanded", "stellar_ring_81");
    private static final String MARKER = "atmx_stellar_sector_site";

    public record View(
        Identity identity,
        UUID owner,
        UUID team,
        Direction facing,
        Path ledgerPath,
        MachineControllerEntity controller,
        LevelChunk controllerChunk,
        LevelChunk hatchChunk,
        LevelChunk donorChunk
    ) {}

    private StellarLoadedCoolantSite() {}

    public static View resolve(ServerPlayer owner, BlockPos controllerPos, BlockPos hatchPos, BlockPos donorPos)
            throws IOException {
        if (owner == null) {
            throw new IOException("Authenticated Survival owner is required");
        }
        var level = owner.serverLevel();
        var server = level.getServer();
        if (!server.isSameThread() || !server.usesAuthentication() || owner instanceof FakePlayer
                || owner.gameMode.getGameModeForPlayer() != GameType.SURVIVAL
                || owner.hasDisconnected() || server.getPlayerList().getPlayer(owner.getUUID()) != owner) {
            throw new IOException("Use the direct authenticated Survival owner on the server thread");
        }
        double reachSq = Math.pow(owner.blockInteractionRange(), 2);
        if (owner.distanceToSqr(Vec3.atCenterOf(controllerPos)) > reachSq
                && owner.distanceToSqr(Vec3.atCenterOf(hatchPos)) > reachSq
                && owner.distanceToSqr(Vec3.atCenterOf(donorPos)) > reachSq) {
            throw new IOException("Stay within interaction reach of the loaded controller or coolant transfer pair");
        }

        // Loaded-only chunk lookups: never invoke Level.getChunk or Level.getBlockEntity on unloaded coordinates.
        var controllerChunk = loadedOnly(level, controllerPos, "controller");
        var hatchChunk = loadedOnly(level, hatchPos, "coolant hatch");
        var donorChunk = loadedOnly(level, donorPos, "adjacent donor inventory");

        if (!(controllerChunk.getBlockEntities().get(controllerPos) instanceof MachineControllerEntity controller)
                || controller.getClass() != MachineControllerEntity.class
                || controller.isRemoved() || controller.getLevel() != level
                || !controller.isFormed() || !RING.equals(controller.getId())
                || !controller.getPersistentData().hasUUID(MARKER)) {
            throw new IOException("The loaded surveyed 81-block Stellar controller is unavailable");
        }
        var facingProperty = BlockStateProperties.HORIZONTAL_FACING;
        var controllerState = controllerChunk.getBlockState(controllerPos);
        Direction facing = controller.getFacing();
        DynamicMachine machine = controller.getFoundMachine();
        if (facing == null || !facing.getAxis().isHorizontal()
                || !controllerState.hasProperty(facingProperty) || controllerState.getValue(facingProperty) != facing
                || machine == null || machine == DynamicMachine.DUMMY || !RING.equals(machine.getRegistryName())
                || machine.getPattern() == null || machine.getPattern() == Structure.EMPTY
                || controller.getProcessor().cores().stream().anyMatch(core -> core.hasActiveRecipe() || core.getCurrentRecipe() != null)) {
            throw new IOException("The loaded Stellar controller state or idle processor check failed");
        }

        Path savedSurvey = server.getWorldPath(LevelResource.ROOT).resolve("data").resolve("atmx_stellar_sectors.dat");
        if (!Files.isRegularFile(savedSurvey, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("The persisted Stellar sector survey is unavailable");
        }
        SectorSnapshots store = SectorSnapshots.initialize(server);
        UUID siteId = controller.getPersistentData().getUUID(MARKER);
        SectorSnapshots.Site site = store.get(siteId);
        if (site == null || !site.invalidated().isEmpty()
                || !site.key().dimension().equals(level.dimension().location())
                || !site.key().controller().equals(controllerPos)
                || !site.key().machine().equals(RING)
                || site.key().facing() != facing
                || !site.key().owner().equals(owner.getUUID())) {
            throw new IOException("The recorded Stellar sector ownership or invalidation state rejected this operation");
        }

        var blocks = machine.getPattern().getBlocks(facing);
        if (!blocks.containsKey(hatchPos.subtract(controllerPos))
                || blocks.containsKey(donorPos.subtract(controllerPos))) {
            throw new IOException("The coolant hatch must belong to the surveyed ring and the adjacent donor must sit outside it");
        }

        var positions = footprint(controllerPos, machine.getPattern(), facing);
        if (!site.sectors().keySet().equals(positions.keySet())) {
            throw new IOException("Surveyed Stellar sector keys no longer match the machine footprint");
        }

        var api = FTBChunksAPI.api();
        if (!api.isManagerLoaded()) {
            throw new IOException("FTB Chunks claim manager is unavailable");
        }
        var manager = api.getManager();
        for (var entry : site.sectors().entrySet()) {
            long chunkKey = entry.getKey();
            var recorded = entry.getValue();
            var sample = positions.get(chunkKey).getFirst();
            var claim = manager.getChunk(new ChunkDimPos(level, sample));
            if (claim == null || claim.getTimeClaimed() != recorded.claimedAt()
                    || !site.key().team().equals(claim.getTeamData().getTeam().getTeamId())
                    || !site.key().owner().equals(claim.getTeamData().getTeam().getOwner())) {
                throw new IOException("A surveyed Stellar sector lost its original FTB Chunks claim authority");
            }
            var resident = level.getChunkSource().getChunkNow(ChunkPos.getX(chunkKey), ChunkPos.getZ(chunkKey));
            if (resident != null && !matchesSector(controllerPos, positions.get(chunkKey), resident, recorded)) {
                throw new IOException("A currently loaded Stellar sector no longer matches its surveyed block fingerprint");
            }
        }

        var donorClaim = manager.getChunk(new ChunkDimPos(level, donorPos));
        if (donorClaim == null
                || !site.key().team().equals(donorClaim.getTeamData().getTeam().getTeamId())
                || !site.key().owner().equals(donorClaim.getTeamData().getTeam().getOwner())) {
            throw new IOException("The adjacent donor inventory must reside in an FTB Chunks claim owned by the same Stellar owner and team");
        }
        for (BlockPos checked : List.of(controllerPos, hatchPos, donorPos)) {
            if (!owner.mayInteract(level, checked)
                    || manager.shouldPreventInteraction(owner, InteractionHand.MAIN_HAND, checked, Protection.EDIT_BLOCK, null)) {
                throw new IOException("FTB Chunks edit permission denied at " + checked.toShortString());
            }
        }

        var identity = new Identity(site.id(), level.dimension().location().toString(),
            controllerPos.asLong(), EstablishedRing81.formationFingerprint(site));
        Path ledgerPath = server.getWorldPath(LevelResource.ROOT).resolve("data")
            .resolve("atmx_stellar_accounting").resolve(identity.incarnation() + ".bin");
        return new View(identity, site.key().owner(), site.key().team(), facing, ledgerPath,
            controller, controllerChunk, hatchChunk, donorChunk);
    }

    private static LevelChunk loadedOnly(ServerLevel level, BlockPos pos, String role) throws IOException {
        if (level.isOutsideBuildHeight(pos) || !level.getWorldBorder().isWithinBounds(pos)) {
            throw new IOException("Out-of-bounds Stellar " + role + " position");
        }
        var chunk = level.getChunkSource().getChunkNow(pos.getX() >> 4, pos.getZ() >> 4);
        if (chunk == null) {
            throw new IOException("The Stellar " + role + " chunk is unloaded; suspending without forced chunk loading");
        }
        return chunk;
    }

    private static boolean matchesSector(BlockPos controllerPos, List<BlockPos> cells, LevelChunk chunk,
                                         SectorSnapshots.Sector recorded) {
        var mask = new BitSet(SectorSnapshots.MASK_BYTES * 8);
        MessageDigest digest = sha256();
        for (BlockPos cell : cells) {
            mask.set(SectorSnapshots.cell(cell.getY() - controllerPos.getY() + 1, cell));
            String state = cell.asLong() + " " + chunk.getBlockState(cell) + "\n";
            digest.update(state.getBytes(StandardCharsets.UTF_8));
        }
        return mask.equals(recorded.cells()) && recorded.fingerprint().equals(HexFormat.of().formatHex(digest.digest()));
    }

    private static Map<Long, List<BlockPos>> footprint(BlockPos origin, Structure structure, Direction facing)
            throws IOException {
        var blocks = structure.getBlocks(facing);
        if (blocks.isEmpty() || blocks.size() > 20_000) {
            throw new IOException("Unexpected Stellar footprint size");
        }
        Map<Long, List<BlockPos>> cells = new HashMap<>();
        int minX = Integer.MAX_VALUE;
        int maxX = Integer.MIN_VALUE;
        int minZ = Integer.MAX_VALUE;
        int maxZ = Integer.MIN_VALUE;
        for (BlockPos offset : blocks.keySet()) {
            if (Math.abs((long) offset.getX()) > 81 || Math.abs((long) offset.getZ()) > 81
                    || offset.getY() < -1 || offset.getY() > 1) {
                throw new IOException("Unexpected Stellar pattern offsets");
            }
            minX = Math.min(minX, offset.getX());
            maxX = Math.max(maxX, offset.getX());
            minZ = Math.min(minZ, offset.getZ());
            maxZ = Math.max(maxZ, offset.getZ());
            BlockPos pos = origin.offset(offset);
            cells.computeIfAbsent(ChunkPos.asLong(pos), ignored -> new ArrayList<>()).add(pos);
        }
        if (maxX - minX != 80 || maxZ - minZ != 80) {
            throw new IOException("Expected a native 81 by 81 Stellar footprint");
        }
        var originSector = cells.computeIfAbsent(ChunkPos.asLong(origin), ignored -> new ArrayList<>());
        if (!originSector.contains(origin)) {
            originSector.add(origin);
        }
        if (cells.size() > SectorSnapshots.MAX_SECTORS) {
            throw new IOException("Unexpected Stellar sector count");
        }
        cells.replaceAll((unused, positions) -> positions.stream().sorted().toList());
        return Map.copyOf(cells);
    }

    private static MessageDigest sha256() {
        try {
            return MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException impossible) {
            throw new AssertionError("Java must support SHA-256", impossible);
        }
    }
}
