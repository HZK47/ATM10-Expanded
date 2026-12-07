import dev.ftb.mods.ftblibrary.snbt.SNBT;
import java.nio.file.Path;
import java.util.Set;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;

public final class CheckQuestTutorial {
    public static void main(String[] args) throws Exception {
        CompoundTag before = SNBT.tryRead(Path.of(args[0]));
        CompoundTag after = SNBT.tryRead(Path.of(args[1]));
        String questId = "3F3F3174BD9D03BD";
        String key = "quest." + questId;
        Set<String> changed = Set.of(key + ".title", key + ".quest_subtitle", key + ".quest_desc");
        if (!before.getAllKeys().equals(after.getAllKeys())) {
            throw new IllegalStateException("Translation keys were added or removed");
        }
        for (String name : before.getAllKeys()) {
            boolean differs = !before.get(name).equals(after.get(name));
            if (differs != changed.contains(name)) {
                throw new IllegalStateException("Unexpected English translation change: " + name);
            }
        }
        String title = after.getString(key + ".title");
        var description = after.getList(key + ".quest_desc", Tag.TAG_STRING);
        int pageBreaks = 0;
        for (Tag section : description) {
            if (section.getAsString().equals("{@pagebreak}")) {
                pageBreaks++;
            }
        }
        if (!title.equals("Build and Run a Data Center") || pageBreaks != 4) {
            throw new IllegalStateException("The expected tutorial pages were not parsed");
        }
        var chapter = SNBT.tryRead(Path.of(args[2]));
        int matching = 0;
        for (Tag raw : chapter.getList("quests", Tag.TAG_COMPOUND)) {
            CompoundTag quest = (CompoundTag) raw;
            if (quest.getString("id").equals(questId)) {
                if (quest.getList("tasks", Tag.TAG_COMPOUND).size() != 4) {
                    throw new IllegalStateException("The existing component checklist differs");
                }
                matching++;
            }
        }
        if (matching != 1) {
            throw new IllegalStateException("The existing Data Center node was not found exactly once");
        }
        System.out.println("FTB Library parsed all five tutorial pages and the original Data Center node with four tasks.");
    }
}