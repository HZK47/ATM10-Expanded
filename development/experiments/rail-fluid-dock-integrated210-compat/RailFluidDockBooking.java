package dev.atmx.railfluidcustody;

import com.simibubi.create.AllBlocks;
import com.simibubi.create.Create;
import com.simibubi.create.content.contraptions.actors.psi.PortableFluidInterfaceBlockEntity;
import com.simibubi.create.content.trains.entity.CarriageContraptionEntity;
import com.simibubi.create.content.trains.entity.Train;
import com.simibubi.create.content.trains.station.StationBlock;
import com.simibubi.create.content.trains.station.StationBlockEntity;
import dev.ftb.mods.ftbchunks.api.ClaimedChunk;
import dev.ftb.mods.ftbchunks.api.FTBChunksAPI;
import dev.ftb.mods.ftbchunks.api.FTBChunksProperties;
import dev.ftb.mods.ftbchunks.api.Protection;
import dev.ftb.mods.ftblibrary.math.ChunkDimPos;
import java.util.IdentityHashMap;
import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.chunk.LevelChunk;
import net.neoforged.neoforge.common.util.FakePlayer;

/**
 * Owner booking for a stationary Create Portable Fluid Interface inside an FTB claim.
 *
 * The rules match the packaged item dock booking (rail-claimed-item-booking 0.1.1):
 * - An unclaimed fluid dock keeps its native physical connection for any live train.
 * - A claimed fluid dock opens only for one exact live train that is stopped at a named Train
 *   Station. The Station must be in the same chunk as the dock and less than 9 blocks from it.
 *   The train owner must be an authenticated connected Survival player in reach of both blocks,
 *   with edit rights in the claim, and the claim team must not change.
 * - Bookings live in server memory only. There are at most 32. Each lasts 1,200 server ticks and
 *   is cleared at server stop.
 * Every fluid handler call and every movement tick rechecks these conditions. This class never
 * writes to the world and adds no chunk tickets.
 */
public final class RailFluidDockBooking {
    private static final int MAX_BOOKINGS = 32;
    private static final int BOOKING_TICKS = 1_200;
    private static final double MAX_STATION_DISTANCE = 9D;
    private static final Map<PortableFluidInterfaceBlockEntity, Booking> BOOKINGS = new IdentityHashMap<>();

    private record Booking(ServerPlayer owner, StationBlockEntity station, Train train, UUID team, long expires) {}

    private RailFluidDockBooking() {}

    /** The stationary fluid interface at a loaded ordinary position, or null. Never loads a chunk. */
    public static PortableFluidInterfaceBlockEntity ordinaryPort(ServerLevel level, BlockPos position) {
        var chunk = ordinaryChunk(level, position);
        if (chunk == null || !(chunk.getBlockEntities().get(position) instanceof PortableFluidInterfaceBlockEntity port)
            || port.getLevel() != level || port.isRemoved()
            || !AllBlocks.PORTABLE_FLUID_INTERFACE.has(chunk.getBlockState(position))) {
            return null;
        }
        return port;
    }

    static StationBlockEntity ordinaryStation(ServerLevel level, BlockPos position) {
        var chunk = ordinaryChunk(level, position);
        if (chunk == null || !(chunk.getBlockEntities().get(position) instanceof StationBlockEntity station)
            || station.getLevel() != level || station.isRemoved()
            || !(chunk.getBlockState(position).getBlock() instanceof StationBlock)) {
            return null;
        }
        return station;
    }

    private static LevelChunk ordinaryChunk(ServerLevel level, BlockPos position) {
        if (!level.getServer().isSameThread() || level.isOutsideBuildHeight(position)
            || !level.getWorldBorder().isWithinBounds(position)) {
            return null;
        }
        return level.getChunkSource().chunkMap.getChunkToSend(ChunkPos.asLong(position));
    }

    static boolean book(ServerPlayer owner, StationBlockEntity station, PortableFluidInterfaceBlockEntity port) {
        if (!(port.getLevel() instanceof ServerLevel level) || !FTBChunksAPI.api().isManagerLoaded()) {
            return false;
        }
        var claim = FTBChunksAPI.api().getManager().getChunk(new ChunkDimPos(level, port.getBlockPos()));
        if (!eligible(owner, station, port, level, claim)) {
            return false;
        }
        var train = parkedTrain(owner, station);
        if (train == null) {
            return false;
        }

        BOOKINGS.entrySet().removeIf(entry -> entry.getKey().isRemoved()
            || !(entry.getKey().getLevel() instanceof ServerLevel home) || home.getGameTime() >= entry.getValue().expires());
        if (!BOOKINGS.containsKey(port) && BOOKINGS.size() >= MAX_BOOKINGS) {
            return false;
        }
        BOOKINGS.put(port, new Booking(owner, station, train, claim.getTeamData().getTeam().getTeamId(),
                                      level.getGameTime() + BOOKING_TICKS));
        return true;
    }

    static boolean revoke(ServerPlayer owner, PortableFluidInterfaceBlockEntity port) {
        if (!(port.getLevel() instanceof ServerLevel level) || !authenticated(owner, level)
            || ordinaryPort(level, port.getBlockPos()) != port || !owner.canInteractWithBlock(port.getBlockPos(), 0D)) {
            return false;
        }
        var booking = BOOKINGS.get(port);
        return booking != null && booking.owner() == owner && BOOKINGS.remove(port, booking);
    }

    static void clear() {
        BOOKINGS.clear();
    }

    /** True when this exact live train may use this stationary fluid dock now. */
    public static boolean permits(PortableFluidInterfaceBlockEntity port, CarriageContraptionEntity carrier) {
        if (!(port.getLevel() instanceof ServerLevel level) || carrier.level() != level || !carrier.isAlive()
            || !level.getServer().isSameThread() || level.getEntity(carrier.getId()) != carrier
            || ordinaryPort(level, port.getBlockPos()) != port || !FTBChunksAPI.api().isManagerLoaded()) {
            return false;
        }
        var carriage = carrier.getCarriage();
        var train = carriage == null ? null : carriage.train;
        if (train == null || train.id == null || train.invalid || !train.id.equals(carrier.trainId)
            || Create.RAILWAYS.trains.get(train.id) != train) {
            return false;
        }

        var claim = FTBChunksAPI.api().getManager().getChunk(new ChunkDimPos(level, port.getBlockPos()));
        if (claim == null) {
            return true;
        }

        var booking = BOOKINGS.get(port);
        return booking != null && booking.train() == train && level.getGameTime() < booking.expires()
            && booking.team().equals(claim.getTeamData().getTeam().getTeamId())
            && eligible(booking.owner(), booking.station(), port, level, claim)
            && parkedTrain(booking.owner(), booking.station()) == train;
    }

    private static boolean eligible(ServerPlayer owner, StationBlockEntity station, PortableFluidInterfaceBlockEntity port,
                                    ServerLevel level, ClaimedChunk claim) {
        if (claim == null || !authenticated(owner, level) || ordinaryStation(level, station.getBlockPos()) != station
            || ordinaryPort(level, port.getBlockPos()) != port) {
            return false;
        }
        var source = station.getBlockPos();
        var endpoint = port.getBlockPos();
        var team = claim.getTeamData();
        if (ChunkPos.asLong(source) != ChunkPos.asLong(endpoint) || !source.closerThan(endpoint, MAX_STATION_DISTANCE)
            || !team.getTeam().isValid() || !team.canPlayerUse(owner, FTBChunksProperties.BLOCK_EDIT_MODE)) {
            return false;
        }
        return edits(owner, level, source) && edits(owner, level, endpoint);
    }

    private static boolean edits(ServerPlayer owner, ServerLevel level, BlockPos position) {
        return owner.canInteractWithBlock(position, 0D) && owner.mayInteract(level, position)
            && !FTBChunksAPI.api().getManager().shouldPreventInteraction(
                owner, InteractionHand.MAIN_HAND, position, Protection.EDIT_AND_INTERACT_BLOCK, null);
    }

    /** Online-mode dedicated server, real connected player, not a fake player or spectator. */
    private static boolean authenticated(ServerPlayer owner, ServerLevel level) {
        var server = level.getServer();
        return owner.serverLevel() == level && server.isSameThread() && server.isDedicatedServer()
            && server.usesAuthentication() && server.getPlayerList().getPlayer(owner.getUUID()) == owner
            && !(owner instanceof FakePlayer) && owner.isAlive()
            && validBookingMode(owner.gameMode.getGameModeForPlayer())
            && !owner.hasDisconnected() && owner.connection != null && owner.connection.isAcceptingMessages();
    }

    static boolean validBookingMode(GameType mode) {
        return mode == GameType.SURVIVAL;
    }

    /** The owner's own train, stopped and not derailed, at this exact Station. */
    private static Train parkedTrain(ServerPlayer owner, StationBlockEntity station) {
        var point = station.getStation();
        var train = point == null ? null : point.getPresentTrain();
        if (train == null || train.id == null || train.invalid || train.derailed || train.speed != 0D
            || train.getCurrentStation() != point || Create.RAILWAYS.trains.get(train.id) != train
            || !owner.getUUID().equals(train.owner) || !station.getBlockPos().equals(point.getBlockEntityPos())
            || !owner.serverLevel().dimension().equals(point.getBlockEntityDimension())) {
            return null;
        }
        return train;
    }
}
