package dev.atmx.railspikehold;

import java.util.Map;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.ForcedChunksSavedData;
import net.neoforged.neoforge.common.world.chunk.ForcedChunkManager;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;

public final class WorldSpikeTicketFixture {
    private static final ResourceLocation RAILCRAFT = ResourceLocation.parse("railcraft:ticket_controller");
    private static final ResourceLocation OTHER = ResourceLocation.parse("mekanism:chunk_loader");
    private static final BlockPos SPIKE = new BlockPos(-17, 64, 48);
    private static final UUID CART = UUID.fromString("8c7034cb-fa18-407a-81b0-d76d0214d8f9");
    private static final long FIRST = ChunkPos.asLong(-2, 3);
    private static final long OLD = ChunkPos.asLong(-5, 7);

    public static void main(String[] args) throws Exception {
        var controller = new TicketController(RAILCRAFT, (level, tickets) -> RailcraftSavedTickets.retire(tickets));
        var controllers = ForcedChunkManager.class.getDeclaredField("controllers");
        controllers.setAccessible(true);
        controllers.set(null, Map.of(RAILCRAFT, controller, OTHER, new TicketController(OTHER)));

        var nativeSave = new ForcedChunksSavedData();
        add(nativeSave.getBlockForcedChunks(), RAILCRAFT, SPIKE, FIRST, false);
        add(nativeSave.getBlockForcedChunks(), RAILCRAFT, SPIKE, OLD, true);
        add(nativeSave.getEntityForcedChunks(), RAILCRAFT, CART, FIRST, false);
        add(nativeSave.getEntityForcedChunks(), RAILCRAFT, CART, OLD, true);
        var pending = roundTrip(nativeSave);
        // A surviving ticket would dereference the absent level in NeoForge's real attach path.
        ForcedChunkManager.reinstatePersistentChunks(null, pending);
        check(pending.getBlockForcedChunks().isEmpty() && pending.getEntityForcedChunks().isEmpty(),
            "A saved World Spike ticket reached restoration");
        check(pending.isDirty(), "The saved retirement was not marked for serialization");
        var restarted = roundTrip(pending);
        ForcedChunkManager.reinstatePersistentChunks(null, restarted);
        check(!restarted.isDirty() && restarted.getBlockForcedChunks().isEmpty()
                && restarted.getEntityForcedChunks().isEmpty(), "Retired tickets returned after a second save");

        nativeSave.getChunks().add(FIRST);
        add(nativeSave.getBlockForcedChunks(), OTHER, SPIKE, FIRST, false);
        add(nativeSave.getEntityForcedChunks(), OTHER, CART, OLD, true);
        var separateDimension = roundTrip(nativeSave);
        var mixed = roundTrip(nativeSave);
        controller.callback().validateTickets(null, helper(mixed, RAILCRAFT));
        mixed = roundTrip(mixed);
        var foreign = helper(mixed, OTHER);
        check(foreign.getBlockTickets().get(SPIKE).nonTicking().contains(FIRST), "Foreign block tickets changed");
        check(foreign.getEntityTickets().get(CART).ticking().contains(OLD), "Foreign cart tickets changed");
        check(mixed.getChunks().contains(FIRST), "Vanilla force-loads changed");
        check(helper(separateDimension, RAILCRAFT).getEntityTickets().containsKey(CART),
            "Another dimension changed");
        System.out.println("PASS native Railcraft block and UUID retirement, repeat restart and owner isolation");
    }

    private static ForcedChunksSavedData roundTrip(ForcedChunksSavedData data) {
        return ForcedChunksSavedData.load(data.save(new CompoundTag(), null), null);
    }

    private static void add(ForcedChunkManager.TicketTracker<?> tracker, ResourceLocation controller,
                            Comparable<?> owner, long chunk, boolean ticking) throws Exception {
        Class<?> ownerClass = Class.forName("net.neoforged.neoforge.common.world.chunk.ForcedChunkManager$TicketOwner");
        var constructor = ownerClass.getDeclaredConstructor(ResourceLocation.class, Comparable.class);
        var insert = tracker.getClass().getDeclaredMethod("add", ownerClass, long.class, boolean.class);
        constructor.setAccessible(true);
        insert.setAccessible(true);
        check(Boolean.TRUE.equals(insert.invoke(tracker, constructor.newInstance(controller, owner), chunk, ticking)),
            "Duplicate test seed");
    }

    private static TicketHelper helper(ForcedChunksSavedData data, ResourceLocation controller) throws Exception {
        var group = ForcedChunkManager.class.getDeclaredMethod("gatherTicketsById", ForcedChunkManager.TicketTracker.class);
        var constructor = TicketHelper.class.getDeclaredConstructor(ForcedChunksSavedData.class, ResourceLocation.class,
            Map.class, Map.class);
        group.setAccessible(true);
        constructor.setAccessible(true);
        var blockOwners = (Map<?, ?>) group.invoke(null, data.getBlockForcedChunks());
        var entityOwners = (Map<?, ?>) group.invoke(null, data.getEntityForcedChunks());
        return constructor.newInstance(data, controller, blockOwners.get(controller), entityOwners.get(controller));
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
