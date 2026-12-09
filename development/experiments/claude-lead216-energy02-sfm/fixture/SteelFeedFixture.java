import ca.teamdman.langs.SFMLLexer;
import ca.teamdman.langs.SFMLParser;
import ca.teamdman.sfm.common.block_network.CableNetwork;
import ca.teamdman.sfm.common.blockentity.ManagerBlockEntity;
import ca.teamdman.sfm.common.label.LabelPositionHolder;
import ca.teamdman.sfm.common.logging.TranslatableLogger;
import ca.teamdman.sfm.common.program.ExecuteProgramBehaviour;
import ca.teamdman.sfm.common.program.ProgramBehaviour;
import ca.teamdman.sfm.common.program.ProgramContext;
import ca.teamdman.sfm.common.resourcetype.ItemResourceType;
import ca.teamdman.sfml.ast.ASTBuilder;
import ca.teamdman.sfml.ast.Block;
import ca.teamdman.sfml.ast.BoolHas;
import ca.teamdman.sfml.ast.IfStatement;
import ca.teamdman.sfml.ast.InputStatement;
import ca.teamdman.sfml.ast.OutputStatement;
import ca.teamdman.sfml.ast.ResourceIdSet;
import ca.teamdman.sfml.ast.ResourceLimits;
import ca.teamdman.sfml.ast.Program;
import ca.teamdman.sfml.ast.ResourceIdentifier;
import ca.teamdman.sfml.ast.SideQualifier;
import java.lang.reflect.Constructor;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Map;
import java.util.function.BiConsumer;
import net.minecraft.SharedConstants;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.neoforged.fml.ModList;
import net.neoforged.fml.loading.LoadingModList;
import org.antlr.v4.runtime.CharStreams;
import org.antlr.v4.runtime.CommonTokenStream;

import ca.teamdman.sfml.ast.BoolConjunction;
import ca.teamdman.sfml.ast.BoolDisjunction;
import ca.teamdman.sfml.ast.BoolExpr;
import ca.teamdman.sfml.ast.BoolNegation;
import ca.teamdman.sfml.ast.BoolParen;
import java.util.Set;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.neoforged.neoforge.items.IItemHandler;
import net.neoforged.neoforge.items.ItemStackHandler;

public final class SteelFeedFixture {
    private static final BlockPos SUPPLY = new BlockPos(1, 80, 1);
    private static final BlockPos IN = new BlockPos(2, 80, 1);
    private static final BlockPos OUT = new BlockPos(3, 80, 1);
    private static final BlockPos VAULT = new BlockPos(4, 80, 1);
    // Detached stand-ins: the pinned parser reads the real program text, and only the registry key and tag lookups of the
    // fake endpoint type map vanilla items onto the Modern Industrialization ids and the iron dust tag.
    private static Item CARBON;
    private static Item IRON_DUST;
    private static Item STEEL;

    public static void main(String[] args) throws Exception {
        LoadingModList.of(List.of(), List.of(), List.of(), List.of(), Map.of());
        var list = ModList.of(List.of(), List.of());
        var setMods = ModList.class.getDeclaredMethod("setLoadedMods", List.class);
        require(setMods.trySetAccessible(), "Detached empty native mod list must be accessible");
        setMods.invoke(list, List.of());
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        CARBON = Items.CHARCOAL;
        IRON_DUST = Items.GUNPOWDER;
        STEEL = Items.COPPER_INGOT;
        var program = Path.of(args[0]);

        var fresh = new Rig(10, 40, 0, 0);
        fresh.pulse(program);
        require(fresh.in.count(CARBON) == 1 && fresh.in.count(IRON_DUST) == 4, "A clean hatch receives exactly one 1 + 4 batch");
        require(fresh.supply.count(CARBON) == 9 && fresh.supply.count(IRON_DUST) == 36, "Only the batch leaves the supply chest");
        fresh.pulse(program);
        fresh.pulse(program);
        require(fresh.in.count(CARBON) == 1 && fresh.in.count(IRON_DUST) == 4, "Repeated pulses stage no second batch while one is staged");

        var partial = new Rig(10, 40, 0, 0);
        partial.in.insert(IRON_DUST, 2);
        partial.pulse(program);
        require(partial.in.count(CARBON) == 0 && partial.in.count(IRON_DUST) == 2, "A hatch holding any leftover iron dust is not topped up");
        var leftover = new Rig(10, 40, 0, 0);
        leftover.in.insert(CARBON, 1);
        leftover.pulse(program);
        require(leftover.in.count(CARBON) == 1 && leftover.in.count(IRON_DUST) == 0, "A hatch holding leftover carbon is not topped up");

        var noCarbon = new Rig(0, 40, 0, 0);
        noCarbon.pulse(program);
        require(noCarbon.in.count(IRON_DUST) == 0 && noCarbon.supply.count(IRON_DUST) == 40, "No carbon in supply means no iron is staged");
        var shortIron = new Rig(10, 3, 0, 0);
        shortIron.pulse(program);
        require(shortIron.in.count(CARBON) == 0 && shortIron.supply.count(CARBON) == 10 && shortIron.supply.count(IRON_DUST) == 3,
            "Under 4 iron dust stages nothing");

        var drain = new Rig(10, 40, 5, 0);
        drain.pulse(program);
        require(drain.out.count(STEEL) == 0 && drain.vault.count(STEEL) == 5, "Finished steel is drained to the vault");
        require(drain.in.count(CARBON) == 1 && drain.in.count(IRON_DUST) == 4, "The same pulse stages the next batch");
        var other = new Rig(10, 40, 0, 0);
        other.out.insert(Items.DIAMOND, 3);
        other.pulse(program);
        require(other.out.count(Items.DIAMOND) == 3 && other.vault.count(Items.DIAMOND) == 0, "Only steel is drained");
        System.out.println("PASS parsed SFM steel batch feed: exact 1 carbon plus 4 iron dust, no overfeed on leftovers or short supply, steel drain");
    }

    private static final class Rig {
        final Stock supply = new Stock(), in = new Stock(), out = new Stock(), vault = new Stock();

        Rig(int carbon, int iron, int steel, int unused) {
            supply.insert(CARBON, carbon);
            supply.insert(IRON_DUST, iron);
            out.insert(STEEL, steel);
        }

        void pulse(Path source) throws Exception {
            var parser = new SFMLParser(new CommonTokenStream(new SFMLLexer(CharStreams.fromString(Files.readString(source)))));
            var ast = new ASTBuilder().visitProgram(parser.program());
            require(parser.getNumberOfSyntaxErrors() == 0 && ast.triggers().size() == 1,
                "Pinned native grammar decodes the actual operator program");
            var endpoints = new FakeEndpoints(Map.of(SUPPLY, supply, IN, in, OUT, out, VAULT, vault));
            wire(ast.triggers().getFirst().getBlock(), endpoints);
            var labels = LabelPositionHolder.empty()
                .add("supply_chest", SUPPLY).add("blast_input", IN).add("blast_output", OUT).add("steel_vault", VAULT);
            ast.triggers().getFirst().tick(context(ast, labels));
        }
    }

    private static final class Stock extends ItemStackHandler {
        Stock() { super(9); }

        int count(Item item) {
            int total = 0;
            for (int slot = 0; slot < getSlots(); slot++) {
                if (getStackInSlot(slot).is(item)) total += getStackInSlot(slot).getCount();
            }
            return total;
        }

        void insert(Item item, int amount) {
            for (int slot = 0; slot < getSlots() && amount > 0; slot++) {
                var rest = insertItem(slot, new ItemStack(item, amount), false);
                amount = rest.getCount();
            }
            require(amount == 0, "Test rig has room");
        }
    }

    private static void wire(Block block, FakeEndpoints endpoints) {
        if (block == null) return;
        for (var statement : block.statements()) {
            switch (statement) {
                case InputStatement input -> wire(input.resourceLimits(), endpoints);
                case OutputStatement output -> wire(output.resourceLimits(), endpoints);
                case IfStatement conditional -> {
                    wire(conditional.condition(), endpoints);
                    wire(conditional.trueBlock(), endpoints);
                    wire(conditional.falseBlock(), endpoints);
                }
                default -> { }
            }
        }
    }

    private static void wire(BoolExpr expr, FakeEndpoints endpoints) {
        switch (expr) {
            case BoolHas has -> { wire(has.resourceIdSet(), endpoints); wire(has.except(), endpoints); }
            case BoolConjunction and -> { wire(and.left(), endpoints); wire(and.right(), endpoints); }
            case BoolDisjunction or -> { wire(or.left(), endpoints); wire(or.right(), endpoints); }
            case BoolNegation not -> wire(not.inner(), endpoints);
            case BoolParen paren -> wire(paren.inner(), endpoints);
            default -> { }
        }
    }

    private static void wire(ResourceLimits limits, FakeEndpoints endpoints) {
        for (var limit : limits.resourceLimitList()) wire(limit.resourceIds(), endpoints);
        wire(limits.exclusions(), endpoints);
    }

    @SuppressWarnings("unchecked")
    private static void wire(ResourceIdSet ids, FakeEndpoints endpoints) {
        ids.stream().forEach(resource -> ((ResourceIdentifier<ItemStack, Item, IItemHandler>) resource)
            .setResourceTypeCache(endpoints));
    }

    private static ProgramContext context(Program program, LabelPositionHolder labels) throws Exception {
        Constructor<ProgramContext> ctor = ProgramContext.class.getDeclaredConstructor(Program.class, ManagerBlockEntity.class,
            CableNetwork.class, Level.class, int.class, ProgramBehaviour.class, LabelPositionHolder.class, TranslatableLogger.class);
        require(ctor.trySetAccessible(), "Detached context constructor must remain available");
        return ctor.newInstance(program, null, null, null, 1, new ExecuteProgramBehaviour(), labels, new TranslatableLogger("steel-feed-fixture"));
    }

    private static final class FakeEndpoints extends ItemResourceType {
        private final Map<BlockPos, ItemStackHandler> handlers;

        FakeEndpoints(Map<BlockPos, ItemStackHandler> handlers) { this.handlers = handlers; }

        @Override
        public ResourceLocation getRegistryKeyForItem(Item item) {
            if (item == CARBON) return ResourceLocation.parse("modern_industrialization:carbon_dust");
            if (item == STEEL) return ResourceLocation.parse("modern_industrialization:steel_ingot");
            return BuiltInRegistries.ITEM.getKey(item);
        }

        @Override
        public java.util.stream.Stream<ResourceLocation> getTagsForStack(ItemStack stack) {
            return stack.is(IRON_DUST) ? java.util.stream.Stream.of(ResourceLocation.parse("c:dusts/iron")) : java.util.stream.Stream.empty();
        }

        @Override
        public void forEachDirectionalCapability(ProgramContext context, SideQualifier sides, BlockPos position,
                                                 BiConsumer<Direction, IItemHandler> consumer) {
            var handler = handlers.get(position);
            if (handler == null) return;
            if (sides.resolve(Blocks.STONE.defaultBlockState()).contains(Direction.UP)) consumer.accept(Direction.UP, handler);
        }
    }

    private static void require(boolean condition, String detail) {
        if (!condition) throw new AssertionError(detail);
    }
}
