import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Random;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.component.DataComponents;
import net.minecraft.network.chat.Component;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.Level;
import net.neoforged.fml.loading.LoadingModList;
import net.neoforged.neoforge.capabilities.BlockCapability;
import net.neoforged.neoforge.items.IItemHandler;

/**
 * Runs the exact original Functional Storage puller/pusher method and the companion override side by side on
 * counting item handlers. The handlers follow the IItemHandler contract: simulated calls never change state.
 */
public final class NativeMoveFixture {
    private static final BlockPos ORIGIN = new BlockPos(10, 64, 10);
    private static final Direction SIDE = Direction.EAST;
    private static final String[] OPERATIONS = {"getSlots", "getStackInSlot", "getSlotLimit",
        "extractSimulated", "extractReal", "insertSimulated", "insertReal"};

    public abstract static class Behavior {
        public boolean drawerIsSource;
        public int itemsPerOperation;

        public boolean drawerIsSource() {
            return drawerIsSource;
        }

        public int itemsPerOperation() {
            return itemsPerOperation;
        }

        public abstract void work(Level level, BlockPos pos, Object drawer, ItemStack upgrade, int slot);
    }

    public static final class Drawer {
        Handler storage;

        public IItemHandler getStorage() {
            return storage;
        }
    }

    private static Handler neighbor;
    private static int lookups;

    public static Direction direction(ItemStack upgrade) {
        return SIDE;
    }

    public static Object capability(Level level, BlockCapability<?, ?> capability, BlockPos pos, Object context) {
        lookups++;
        check(pos.equals(ORIGIN.relative(SIDE)) && context == SIDE.getOpposite(),
            "The neighbor lookup must use the adjacent position and the facing side");
        return neighbor;
    }

    /** Counting handler with the item-handler contract used by Functional Storage drawers and chests. */
    static final class Handler implements IItemHandler {
        final ItemStack[] stacks;
        final int[] limits;
        final Item accepted;
        final long[] counts = new long[OPERATIONS.length];
        final StringBuilder mutations = new StringBuilder();

        Handler(int slots, int limit, Item accepted) {
            stacks = new ItemStack[slots];
            limits = new int[slots];
            java.util.Arrays.fill(stacks, ItemStack.EMPTY);
            java.util.Arrays.fill(limits, limit);
            this.accepted = accepted;
        }

        Handler copy() {
            var clone = new Handler(stacks.length, 0, accepted);
            for (int slot = 0; slot < stacks.length; slot++) {
                clone.stacks[slot] = stacks[slot].copy();
                clone.limits[slot] = limits[slot];
            }
            return clone;
        }

        @Override
        public int getSlots() {
            counts[0]++;
            return stacks.length;
        }

        @Override
        public ItemStack getStackInSlot(int slot) {
            counts[1]++;
            return stacks[slot];
        }

        @Override
        public int getSlotLimit(int slot) {
            counts[2]++;
            return limits[slot];
        }

        @Override
        public boolean isItemValid(int slot, ItemStack stack) {
            return accepted == null || stack.is(accepted);
        }

        @Override
        public ItemStack insertItem(int slot, ItemStack stack, boolean simulate) {
            counts[simulate ? 5 : 6]++;
            if (stack.isEmpty() || !isItemValid(slot, stack)) return stack;
            var existing = stacks[slot];
            if (!existing.isEmpty() && !ItemStack.isSameItemSameComponents(existing, stack)) return stack;
            int space = limits[slot] - existing.getCount();
            if (space <= 0) return stack;
            int moved = Math.min(space, stack.getCount());
            if (!simulate) {
                mutations.append("insert ").append(slot).append(' ').append(describe(stack)).append('\n');
                stacks[slot] = existing.isEmpty() ? stack.copyWithCount(moved)
                    : existing.copyWithCount(existing.getCount() + moved);
            }
            return moved == stack.getCount() ? ItemStack.EMPTY : stack.copyWithCount(stack.getCount() - moved);
        }

        @Override
        public ItemStack extractItem(int slot, int amount, boolean simulate) {
            counts[simulate ? 3 : 4]++;
            var existing = stacks[slot];
            if (existing.isEmpty() || amount <= 0) return ItemStack.EMPTY;
            int moved = Math.min(amount, existing.getCount());
            var result = existing.copyWithCount(moved);
            if (!simulate) {
                mutations.append("extract ").append(slot).append(' ').append(describe(result)).append('\n');
                stacks[slot] = moved == existing.getCount() ? ItemStack.EMPTY
                    : existing.copyWithCount(existing.getCount() - moved);
            }
            return result;
        }

        String state() {
            var text = new StringBuilder();
            for (var stack : stacks) text.append(describe(stack)).append(';');
            return text.toString();
        }
    }

    private static String describe(ItemStack stack) {
        return stack.isEmpty() ? "-" : stack.getItem() + "x" + stack.getCount() + stack.getComponentsPatch();
    }

    /** One scripted world: a drawer, its neighbor and the upgrade mode, cloneable for each implementation. */
    record Scenario(String name, boolean pusher, int perOperation, Handler drawer, Handler neighbor) {
    }

    private static Behavior load(String name, Scenario scenario) throws Exception {
        var behavior = (Behavior) Class.forName(name).getConstructor().newInstance();
        behavior.drawerIsSource = scenario.pusher();
        behavior.itemsPerOperation = scenario.perOperation();
        return behavior;
    }

    private static long[] invoke(Behavior behavior, Handler drawerHandler, Handler neighborHandler) {
        var drawer = new Drawer();
        drawer.storage = drawerHandler;
        neighbor = neighborHandler;
        lookups = 0;
        long[] before = totals(drawerHandler, neighborHandler);
        behavior.work(null, ORIGIN, drawer, ItemStack.EMPTY, 0);
        long[] after = totals(drawerHandler, neighborHandler);
        for (int index = 0; index < after.length; index++) after[index] -= before[index];
        after[after.length - 1] = lookups;
        return after;
    }

    private static long[] totals(Handler a, Handler b) {
        long[] sum = new long[OPERATIONS.length + 1];
        for (int index = 0; index < OPERATIONS.length; index++) {
            sum[index] = a.counts[index] + (b == null ? 0 : b.counts[index]);
        }
        return sum;
    }

    private static String format(long[] counts) {
        var text = new StringBuilder();
        for (int index = 0; index < OPERATIONS.length; index++) {
            text.append(OPERATIONS[index]).append('=').append(counts[index]).append(' ');
        }
        return text.append("neighborLookup=").append(counts[OPERATIONS.length]).toString();
    }

    private static long reads(long[] counts) {
        long sum = 0;
        for (int index = 0; index < OPERATIONS.length; index++) sum += counts[index];
        return sum;
    }

    /** Runs the scenario through both probes for the requested number of work calls and compares them. */
    private static long[][] compare(Scenario scenario, int calls, boolean verbose) throws Exception {
        var stock = load("DetachedMoveProbeStock", scenario);
        var patched = load("DetachedMoveProbePatched", scenario);
        var stockDrawer = scenario.drawer().copy();
        var stockNeighbor = scenario.neighbor() == null ? null : scenario.neighbor().copy();
        var patchedDrawer = scenario.drawer().copy();
        var patchedNeighbor = scenario.neighbor() == null ? null : scenario.neighbor().copy();
        long[] stockSum = new long[OPERATIONS.length + 1];
        long[] patchedSum = new long[OPERATIONS.length + 1];
        for (int call = 0; call < calls; call++) {
            long[] original = invoke(stock, stockDrawer, stockNeighbor);
            long[] changed = invoke(patched, patchedDrawer, patchedNeighbor);
            for (int index = 0; index < original.length; index++) {
                check(changed[index] <= original[index], scenario.name() + ": operation #" + index
                    + " must never exceed the original (" + changed[index] + " > " + original[index] + ")");
                stockSum[index] += original[index];
                patchedSum[index] += changed[index];
            }
            check(original[OPERATIONS.length] == 1 && changed[OPERATIONS.length] == 1,
                scenario.name() + ": exactly one neighbor lookup per call in both versions");
            check(changed[4] == original[4] && changed[6] == original[6],
                scenario.name() + ": real extract and insert counts must be identical");
            check(stockDrawer.state().equals(patchedDrawer.state())
                    && (stockNeighbor == null || stockNeighbor.state().equals(patchedNeighbor.state()))
                    && stockDrawer.mutations.toString().equals(patchedDrawer.mutations.toString())
                    && (stockNeighbor == null || stockNeighbor.mutations.toString().equals(patchedNeighbor.mutations.toString())),
                scenario.name() + ": inventory states and the mutating call transcript must be identical");
        }
        if (verbose) {
            System.out.println("OPS " + scenario.name() + " calls=" + calls);
            System.out.println("OPS   original " + format(stockSum) + " total=" + reads(stockSum));
            System.out.println("OPS   override " + format(patchedSum) + " total=" + reads(patchedSum));
        }
        return new long[][] {stockSum, patchedSum};
    }

    private static ItemStack named(Item item, int count, String name) {
        var stack = new ItemStack(item, count);
        stack.set(DataComponents.CUSTOM_NAME, Component.literal(name));
        return stack;
    }

    private static Handler fill(Handler handler, Item item, boolean full) {
        for (int slot = 0; slot < handler.stacks.length; slot++) {
            handler.stacks[slot] = new ItemStack(item, full ? handler.limits[slot] : Math.max(1, handler.limits[slot] / 2));
        }
        return handler;
    }

    private static void headline() throws Exception {
        var pool = new Item[] {Items.COBBLESTONE, Items.IRON_INGOT, Items.GOLD_INGOT, Items.REDSTONE};
        // 1. Puller: the drawer is full, so the neighboring 27-slot chest can never deliver anything.
        var fullDrawer = fill(new Handler(1, 2048, null), Items.COBBLESTONE, true);
        var chest = new Handler(27, 64, null);
        for (int slot = 0; slot < 27; slot++) chest.stacks[slot] = new ItemStack(pool[slot % 4], 64);
        compare(new Scenario("puller-full-drawer-full-chest27", false, 4, fullDrawer, chest), 1, true);
        // 2. Same puller, but the chest is full of the item the drawer still accepts: real work continues.
        var drawerWithRoom = fill(new Handler(1, 2048, null), Items.COBBLESTONE, false);
        var cobbleChest = new Handler(27, 64, null);
        for (int slot = 0; slot < 27; slot++) cobbleChest.stacks[slot] = new ItemStack(Items.COBBLESTONE, 64);
        compare(new Scenario("puller-active-drawer-has-room", false, 4, drawerWithRoom, cobbleChest), 1, true);
        // 3. Puller from an empty chest: nothing to skip because every source slot is empty.
        compare(new Scenario("puller-full-drawer-empty-chest27", false, 4, fullDrawer.copy(), new Handler(27, 64, null)), 1, true);
        // 4. Pusher: a three-slot compacting drawer onto a full 54-slot container.
        var compacting = new Handler(3, 4096, null);
        compacting.stacks[0] = new ItemStack(Items.IRON_INGOT, 900);
        compacting.stacks[1] = new ItemStack(Items.GOLD_INGOT, 900);
        compacting.stacks[2] = new ItemStack(Items.REDSTONE, 900);
        var fullBig = new Handler(54, 64, null);
        for (int slot = 0; slot < 54; slot++) fullBig.stacks[slot] = new ItemStack(pool[slot % 4], 64);
        compare(new Scenario("pusher-3-slot-drawer-full-chest54", true, 4, compacting, fullBig), 1, true);
        // 5. Pusher into a container that is not full but only accepts a different item: must keep scanning.
        var picky = new Handler(54, 64, Items.DIAMOND);
        compare(new Scenario("pusher-target-has-room-but-rejects-item", true, 4, compacting.copy(), picky), 1, true);
        // 6. One idle second at the default four-tick schedule (5 calls) for the headline puller.
        compare(new Scenario("puller-full-drawer-full-chest27-5calls", false, 4, fullDrawer.copy(), chest.copy()), 5, true);
    }

    private static Item item(Random random) {
        return switch (random.nextInt(5)) {
            case 0 -> Items.COBBLESTONE;
            case 1 -> Items.IRON_INGOT;
            case 2 -> Items.GOLD_INGOT;
            case 3 -> Items.REDSTONE;
            default -> Items.DIAMOND;
        };
    }

    private static Handler randomHandler(Random random, int slots, boolean drawerLike) {
        int limit = drawerLike ? 1 + random.nextInt(2048) : 1 + random.nextInt(64);
        var handler = new Handler(slots, limit, random.nextInt(4) == 0 ? item(random) : null);
        for (int slot = 0; slot < slots; slot++) {
            handler.limits[slot] = drawerLike ? limit : (random.nextInt(8) == 0 ? 1 + random.nextInt(64) : limit);
            switch (random.nextInt(4)) {
                case 0 -> { }
                case 1 -> handler.stacks[slot] = new ItemStack(item(random), 1 + random.nextInt(handler.limits[slot]));
                case 2 -> handler.stacks[slot] = new ItemStack(item(random), handler.limits[slot]);
                default -> handler.stacks[slot] = random.nextInt(6) == 0
                    ? named(item(random), 1 + random.nextInt(handler.limits[slot]), "Graded lot")
                    : new ItemStack(item(random), 1 + random.nextInt(handler.limits[slot]));
            }
        }
        return handler;
    }

    private static void randomized(int cases) throws Exception {
        var random = new Random(0x5F5A11L);
        var transcript = MessageDigest.getInstance("SHA-256");
        int[] sizes = {0, 1, 3, 6, 9, 27, 54};
        long[] stockTotals = new long[OPERATIONS.length + 1];
        long[] patchedTotals = new long[OPERATIONS.length + 1];
        int cheaper = 0, equal = 0, fullyBlocked = 0, absent = 0;
        for (int index = 0; index < cases; index++) {
            boolean pusher = random.nextBoolean();
            int perOperation = new int[] {1, 2, 4, 8, 64}[random.nextInt(5)];
            var drawer = randomHandler(random, new int[] {1, 1, 2, 3, 6}[random.nextInt(5)], true);
            boolean missing = random.nextInt(25) == 0;
            var other = missing ? null : randomHandler(random, sizes[random.nextInt(sizes.length)], false);
            absent += missing ? 1 : 0;
            var result = compare(new Scenario("random-" + index, pusher, perOperation, drawer, other),
                1 + random.nextInt(6), false);
            for (int slot = 0; slot < stockTotals.length; slot++) {
                stockTotals[slot] += result[0][slot];
                patchedTotals[slot] += result[1][slot];
            }
            long original = reads(result[0]), changed = reads(result[1]);
            if (changed < original) cheaper++;
            else equal++;
            if (changed < original && result[0][4] == 0 && result[0][6] == 0) fullyBlocked++;
            transcript.update((index + ":" + format(result[0]) + "|" + format(result[1])).getBytes(StandardCharsets.UTF_8));
        }
        System.out.println("RANDOM cases=" + cases + " identicalOutcomes=" + cases + " missingNeighbor=" + absent
            + " cheaper=" + cheaper + " equalCost=" + equal + " cheaperWithNoTransfer=" + fullyBlocked);
        System.out.println("RANDOM original " + format(stockTotals) + " total=" + reads(stockTotals));
        System.out.println("RANDOM override " + format(patchedTotals) + " total=" + reads(patchedTotals));
        System.out.println("RANDOM transcript=" + HexFormat.of().formatHex(transcript.digest()));
    }

    public static void main(String[] args) throws Exception {
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        headline();
        randomized(Integer.parseInt(args[0]));
        System.out.println("PASS identical inventories and mutating-call transcripts; override never exceeds original per call kind");
    }

    private static void check(boolean result, String detail) {
        if (!result) throw new AssertionError(detail);
    }
}
