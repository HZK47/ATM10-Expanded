package atm10expanded.activity;

import java.util.Collection;
import java.util.HashSet;
import java.util.Set;
import java.util.concurrent.atomic.AtomicLong;

import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.TicketType;
import net.minecraft.world.level.ChunkPos;

/** A short-lived native ticket reservation on the server thread. */
public final class NativeRegionLease implements AutoCloseable {
    private static final int TIMEOUT_TICKS = 40;
    private static final TicketType<Long> TICKET =
            TicketType.create("atm10expanded_activity", Long::compare, TIMEOUT_TICKS);
    private static final AtomicLong NEXT_OWNER = new AtomicLong();

    private final ServerLevel level;
    private final int radius;
    private final boolean forceTicks;
    private final long owner = NEXT_OWNER.incrementAndGet();
    private final Set<ChunkPos> selected = new HashSet<>();
    private boolean closed;

    public NativeRegionLease(ServerLevel level, int radius) {
        this(level, radius, false);
    }

    public NativeRegionLease(ServerLevel level, int radius, boolean forceTicks) {
        if (radius < 0 || radius > 2) {
            throw new IllegalArgumentException("Expected a region ticket radius between 0 and 2");
        }
        this.level = level;
        this.radius = radius;
        this.forceTicks = forceTicks;
        requireServerThread();
    }

    public void renew(Collection<ChunkPos> chunks) {
        requireServerThread();
        if (closed || level.getServer().getLevel(level.dimension()) != level) {
            throw new IllegalStateException("The region lease is closed or its dimension is unloaded");
        }

        Set<ChunkPos> desired = Set.copyOf(chunks);
        if (desired.size() > 25) {
            throw new IllegalArgumentException("A lease can request at most 25 chunks");
        }
        var source = level.getChunkSource();
        // Track every accepted native call so close can clean up after a partial update.
        for (ChunkPos chunk : desired) {
            source.addRegionTicket(TICKET, chunk, radius, owner, forceTicks);
            selected.add(chunk);
        }
        selected.removeIf(chunk -> {
            if (desired.contains(chunk)) {
                return false;
            }
            source.removeRegionTicket(TICKET, chunk, radius, owner, forceTicks);
            return true;
        });
    }

    @Override
    public void close() {
        requireServerThread();
        if (closed) {
            return;
        }
        var source = level.getChunkSource();
        selected.removeIf(chunk -> {
            source.removeRegionTicket(TICKET, chunk, radius, owner, forceTicks);
            return true;
        });
        closed = true;
    }

    private void requireServerThread() {
        if (!level.getServer().isSameThread()) {
            throw new IllegalStateException("Region leases must run on the Minecraft server thread");
        }
    }
}
