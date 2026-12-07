import dev.ftb.mods.ftblibrary.snbt.SNBT;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;

public final class MergeQuestNavigation {
    public static void main(String[] args) throws Exception {
        Path archive = Path.of(args[0]);
        Path existing = Path.of(args[1]);
        Path verified = Path.of(args[2]);
        Path output = Path.of(args[3]);
        CompoundTag addition = SNBT.tryRead(archive);
        CompoundTag existingTable = SNBT.tryRead(existing);
        CompoundTag verifiedTable = SNBT.tryRead(verified);
        if (Files.exists(output) || addition.getAllKeys().size() != 9) {
            throw new IllegalArgumentException("Expected a fresh output and nine navigation fields");
        }
        var priorGroups = SNBT.tryRead(Path.of(args[4])).getList("chapter_groups", Tag.TAG_COMPOUND);
        var nextGroups = SNBT.tryRead(Path.of(args[5])).getList("chapter_groups", Tag.TAG_COMPOUND);
        if (nextGroups.size() != priorGroups.size() + 1
                || !nextGroups.subList(0, priorGroups.size()).equals(priorGroups)
                || !nextGroups.getCompound(priorGroups.size()).getString("id").equals(args[6])) {
            throw new IllegalStateException("The proposed group list changes original FTB groups");
        }
        var originalKeys = new HashSet<>(existingTable.getAllKeys());
        for (String key : addition.getAllKeys()) {
            Tag value = addition.get(key);
            if (originalKeys.contains(key) || !value.equals(verifiedTable.get(key))) {
                throw new IllegalStateException("Existing translation or missing native navigation field: " + key);
            }
            existingTable.put(key, value);
        }
        SNBT.setShouldSortKeysOnWrite(true);
        SNBT.tryWrite(output, existingTable);
        if (!existingTable.equals(SNBT.tryRead(output))) {
            throw new IllegalStateException("The merged table differs after native serialization");
        }
        System.out.printf("Preserved %d English fields and added %d verified navigation fields.%n",
                originalKeys.size(), addition.getAllKeys().size());
    }
}
