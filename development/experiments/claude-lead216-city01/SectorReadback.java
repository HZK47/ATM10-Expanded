import com.google.gson.JsonParser;
import com.ldtteam.structurize.api.RotationMirror;
import com.ldtteam.structurize.blueprints.v1.Blueprint;
import com.ldtteam.structurize.blueprints.v1.BlueprintUtil;
import com.ldtteam.structurize.storage.StructurePackMeta;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.SharedConstants;
import net.minecraft.commands.arguments.blocks.BlockStateParser;
import net.minecraft.core.BlockPos;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.Vec3i;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.NbtUtils;
import net.minecraft.nbt.Tag;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.FallingBlock;
import net.minecraft.world.level.block.Rotation;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.BlockStateProperties;
import net.minecraft.world.level.levelgen.structure.templatesystem.StructureTemplate;

/**
 * Detached check of the infrastructure sectors in both native formats.
 * Arguments: pack.json, expected pack name, then (blueprint, Create schematic, expected cell map) triples.
 * Every expected state is parsed by the vanilla command parser and must list every property of its block.
 */
public final class SectorReadback {
    private static final Set<String> BLUEPRINT_ROOT = Set.of("version", "size_x", "size_y", "size_z", "palette",
            "blocks", "tile_entities", "entities", "required_mods", "name", "architects", "mcversion", "optional_data");
    private static final Set<String> CREATE_ROOT = Set.of("DataVersion", "size", "palette", "blocks", "entities");
    /** Structurize's Placeholder Block. It is not registered under a plain vanilla bootstrap, so it is checked raw. */
    private static final String PLACEHOLDER = "structurize:blocksubstitution";

    public static void main(String[] args) throws Exception {
        SharedConstants.tryDetectVersion();
        Bootstrap.bootStrap();
        var access = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
        var metadata = Path.of(args[0]);
        try (var stream = Files.newBufferedReader(metadata)) {
            var pack = new StructurePackMeta(JsonParser.parseReader(stream).getAsJsonObject(), metadata.getParent(), "ATM10 Expanded");
            require(pack.getName().equals(args[1]) && pack.getPackFormat() == 1 && pack.getVersion() == 1.0
                    && pack.getModList().equals(List.of("structurize", "minecolonies"))
                    && pack.getIconPath().equals("icon.png"), "Native pack selector metadata");
        }
        System.out.println("PASS pack metadata " + args[1]);
        require((args.length - 2) % 3 == 0 && args.length > 2, "Blueprint, schematic and map triples");
        for (int offset = 2; offset < args.length; offset += 3) {
            check(Path.of(args[offset]), Path.of(args[offset + 1]), Path.of(args[offset + 2]), access);
        }
    }

    private static void check(Path blueprintFile, Path schematicFile, Path map, RegistryAccess access) throws Exception {
        String id = blueprintFile.getFileName().toString().replace(".blueprint", "");
        var rows = Files.readAllLines(map);
        var dimensions = position(rows.getFirst().split("\t"));
        var expected = new HashMap<BlockPos, BlockState>();
        var placeholders = new HashSet<BlockPos>();
        int stateful = 0;
        for (String row : rows.subList(1, rows.size())) {
            var fields = row.split("\t");
            var cell = position(fields);
            BlockState state;
            if (fields[3].equals(PLACEHOLDER)) {
                placeholders.add(cell);
                state = Blocks.AIR.defaultBlockState();
            } else {
                state = parse(fields[3]);
            }
            if (!state.getProperties().isEmpty()) stateful++;
            require(expected.putIfAbsent(cell, state) == null, "Unique authored cell");
        }
        int volume = dimensions.getX() * dimensions.getY() * dimensions.getZ();
        require(expected.size() == volume, "Expected every cell, including air");

        // Structurize v1 blueprint.
        var data = NbtIo.readCompressed(blueprintFile, NbtAccounter.create(512 * 1024));
        require(data.getAllKeys().equals(BLUEPRINT_ROOT) && data.getByte("version") == 1
                && data.getInt("mcversion") == SharedConstants.getCurrentVersion().getDataVersion().getVersion(), "Exact native v1 format");
        for (String key : List.of("tile_entities", "entities", "required_mods")) {
            require(data.get(key) instanceof ListTag entries && entries.isEmpty(), "No persisted or foreign data in " + key);
        }
        var names = new java.util.ArrayList<String>();
        for (var value : data.getList("palette", Tag.TAG_COMPOUND)) {
            require(value instanceof CompoundTag row && Set.of("Name", "Properties").containsAll(row.getAllKeys()), "Palette fields");
            var row = (CompoundTag) value;
            require(!row.getString("Name").equals(PLACEHOLDER) || row.getAllKeys().equals(Set.of("Name")), "Bare placeholder entry");
            names.add(row.getString("Name"));
        }
        int[] storage = data.getIntArray("blocks");
        require(storage.length == (volume + 1) / 2 && (volume % 2 == 0 || (storage[storage.length - 1] & 0xffff) == 0),
                "Exact packed native volume and padding");
        // Raw decode in Structurize order (Y, then Z, then X; two shorts per int) for the placeholder cells.
        int ordinal = 0;
        for (int y = 0; y < dimensions.getY(); y++) {
            for (int z = 0; z < dimensions.getZ(); z++) {
                for (int x = 0; x < dimensions.getX(); x++, ordinal++) {
                    int word = storage[ordinal / 2];
                    int index = ordinal % 2 == 0 ? word >>> 16 : word & 0xffff;
                    boolean isPlaceholder = names.get(index).equals(PLACEHOLDER);
                    require(isPlaceholder == placeholders.contains(new BlockPos(x, y, z)), "Placeholder cell at " + x + "," + y + "," + z + " in " + id);
                }
            }
        }
        var blueprint = BlueprintUtil.readBlueprintFromNBT(data, access);
        verify(blueprint, expected, dimensions, id);
        verify(BlueprintUtil.readBlueprintFromNBT(BlueprintUtil.writeBlueprintToNBT(blueprint), access), expected, dimensions, id);

        // Every rotation and mirror the Build Tool offers: Structurize must place the vanilla-transformed state.
        int transforms = 0;
        var level = standInLevel(access);
        for (var direction : RotationMirror.values()) {
            var copy = BlueprintUtil.readBlueprintFromNBT(data, access);
            copy.setRotationMirror(direction, level);
            var placed = new HashMap<BlockPos, BlockState>();
            int minX = Integer.MAX_VALUE, minZ = Integer.MAX_VALUE;
            for (var cell : expected.keySet()) {
                var moved = direction.applyToPos(cell);
                minX = Math.min(minX, moved.getX());
                minZ = Math.min(minZ, moved.getZ());
            }
            for (var entry : expected.entrySet()) {
                var moved = direction.applyToPos(entry.getKey()).offset(-minX, 0, -minZ);
                var vanilla = entry.getValue().mirror(direction.mirror()).rotate(direction.rotation());
                require(direction.applyToBlockState(entry.getValue()).equals(vanilla), "Structurize state transform in " + id);
                require(placed.put(moved, vanilla) == null, "Distinct transformed cell");
                require(copy.getBlockState(moved).equals(vanilla), "Rotated blueprint state in " + id + " " + direction + " at " + moved);
            }
            transforms++;
        }

        // Create Schematic Table and Schematicannon read vanilla StructureTemplate NBT.
        var schematic = NbtIo.readCompressed(schematicFile, NbtAccounter.create(512 * 1024));
        require(schematic.getAllKeys().equals(CREATE_ROOT)
                && schematic.getInt("DataVersion") == SharedConstants.getCurrentVersion().getDataVersion().getVersion(), "Create root");
        var solid = new HashMap<BlockPos, BlockState>();
        expected.forEach((cell, state) -> { if (!state.isAir()) solid.put(cell, state); });
        for (var name : schematicNames(schematic)) require(!name.equals(PLACEHOLDER), "Create files never carry placeholders");
        require(templateBlocks(schematic, dimensions).equals(solid), "Create blocks differ from the authored map");
        var template = new StructureTemplate();
        template.load(BuiltInRegistries.BLOCK.asLookup(), schematic);
        require(template.getSize().equals(dimensions)
                && template.getSize(Rotation.CLOCKWISE_90).equals(new Vec3i(dimensions.getZ(), dimensions.getY(), dimensions.getX())),
                "StructureTemplate dimensions");
        require(templateBlocks(template.save(new CompoundTag()), dimensions).equals(solid), "StructureTemplate round trip");

        System.out.printf("PASS sector %s %dx%dx%d, %d blocks, %d stateful cells, %d placeholders, both native formats, round trips, %d transforms%n",
                id, dimensions.getX(), dimensions.getY(), dimensions.getZ(), solid.size(), stateful, placeholders.size(), transforms);
    }

    private static BlockState parse(String text) throws Exception {
        var result = BlockStateParser.parseForBlock(BuiltInRegistries.BLOCK.asLookup(), text, false);
        var state = result.blockState();
        require(result.nbt() == null, "No block data in " + text);
        require(result.properties().size() == state.getProperties().size(), "Every property listed in " + text);
        require(BlockStateParser.serialize(state).equals(text), "Canonical state text " + text);
        if (!state.isAir()) {
            require(!state.hasBlockEntity() && state.getFluidState().isEmpty() && !(state.getBlock() instanceof FallingBlock),
                    "No block entity, fluid or falling block: " + text);
            require(!state.hasProperty(BlockStateProperties.WATERLOGGED) || !state.getValue(BlockStateProperties.WATERLOGGED),
                    "Never waterlogged: " + text);
        } else {
            require(state.is(Blocks.AIR), "Only plain air");
        }
        return state;
    }

    private static List<String> schematicNames(CompoundTag data) {
        var names = new java.util.ArrayList<String>();
        for (var value : data.getList("palette", Tag.TAG_COMPOUND)) names.add(((CompoundTag) value).getString("Name"));
        return names;
    }

    private static Map<BlockPos, BlockState> templateBlocks(CompoundTag data, Vec3i size) throws Exception {
        require(data.get("entities") instanceof ListTag entities && entities.isEmpty(), "Saved entity data");
        var palette = data.getList("palette", Tag.TAG_COMPOUND);
        var states = new BlockState[palette.size()];
        for (int index = 0; index < palette.size(); index++) {
            var row = palette.getCompound(index);
            require(Set.of("Name", "Properties").containsAll(row.getAllKeys()), "Palette fields");
            states[index] = NbtUtils.readBlockState(BuiltInRegistries.BLOCK.asLookup(), row);
            require(!states[index].isAir() && !states[index].hasBlockEntity(), "Unsafe palette state");
        }
        var blocks = new HashMap<BlockPos, BlockState>();
        for (var value : data.getList("blocks", Tag.TAG_COMPOUND)) {
            var entry = (CompoundTag) value;
            require(entry.getAllKeys().equals(Set.of("pos", "state")), "Saved block entity data");
            var pos = entry.getList("pos", Tag.TAG_INT);
            var cell = new BlockPos(pos.getInt(0), pos.getInt(1), pos.getInt(2));
            require(cell.getX() >= 0 && cell.getX() < size.getX() && cell.getY() >= 0 && cell.getY() < size.getY()
                    && cell.getZ() >= 0 && cell.getZ() < size.getZ(), "Out-of-bounds block");
            require(blocks.put(cell, states[entry.getInt("state")]) == null, "Duplicate coordinate");
        }
        return blocks;
    }

    private static void verify(Blueprint item, Map<BlockPos, BlockState> expected, BlockPos dimensions, String id) throws Exception {
        require(item != null && item.getName().equals(id) && item.getSizeX() == dimensions.getX()
                && item.getSizeY() == dimensions.getY() && item.getSizeZ() == dimensions.getZ()
                && item.getPrimaryBlockOffset().equals(BlockPos.ZERO) && item.getRequiredMods().isEmpty()
                && item.getEntities().length == 0, "Native dimensions, primary offset and clean saved state");
        for (var row : expected.entrySet()) {
            var pos = row.getKey();
            require(item.getBlockState(pos).equals(row.getValue())
                    && item.getTileEntities()[pos.getY()][pos.getZ()][pos.getX()] == null, "Unexpected state in " + id + " at " + pos);
        }
    }

    /**
     * Structurize 1.0.839 Blueprint.setRotationMirrorRelative compares level.registryAccess() with the blueprint's
     * own registry access and otherwise reads the level only while transforming block entities and entities.
     * These blueprints carry neither (asserted above), so an unconstructed ServerLevel holding just that field
     * lets the fixture run the exact native rotation code without a world.
     */
    private static Level standInLevel(RegistryAccess access) throws Exception {
        var unsafeField = Class.forName("sun.misc.Unsafe").getDeclaredField("theUnsafe");
        unsafeField.setAccessible(true);
        var unsafe = (sun.misc.Unsafe) unsafeField.get(null);
        var level = (Level) unsafe.allocateInstance(ServerLevel.class);
        var field = Level.class.getDeclaredField("registryAccess");
        field.setAccessible(true);
        field.set(level, access);
        require(level.registryAccess() == access, "Stand-in registry access");
        return level;
    }

    private static BlockPos position(String[] value) {
        return new BlockPos(Integer.parseInt(value[0]), Integer.parseInt(value[1]), Integer.parseInt(value[2]));
    }

    private static void require(boolean condition, String detail) {
        if (!condition) throw new IllegalStateException(detail);
    }
}
