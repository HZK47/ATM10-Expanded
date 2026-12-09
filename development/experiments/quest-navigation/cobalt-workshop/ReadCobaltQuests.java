import dev.ftb.mods.ftblibrary.snbt.SNBT;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import net.minecraft.nbt.Tag;

final class ReadCobaltQuests {
    private record Expected(String item, long count, String evidence) {}

    public static void main(String[] args) throws Exception {
        var chapter = SNBT.readLines(Files.readAllLines(Path.of(args[0])));
        var english = SNBT.readLines(Files.readAllLines(Path.of(args[1])));
        var questList = chapter.getList("quests", Tag.TAG_COMPOUND);
        var expected = List.of(
            new Expected("mysticalagriculture:cobalt_seeds", 1, "36 ingots"),
            new Expected("nuclearcraft:raw_cobalt", 12, "96 essence"),
            new Expected("nuclearcraft:cobalt_dust", 20, "126,000 FE"),
            new Expected("nuclearcraft:cobalt_heat_sink", 5, "20 dust")
        );
        require(questList.size() == expected.size(), "Four practical native objectives");
        require(!english.getString("chapter." + chapter.getString("id") + ".title").isBlank(), "English chapter title");
        for (int i = 0; i < expected.size(); i++) {
            var quest = questList.getCompound(i);
            var tasks = quest.getList("tasks", Tag.TAG_COMPOUND);
            require(quest.getBoolean("optional") && tasks.size() == 1 && !quest.contains("rewards"), "Optional unawarded step");
            var task = tasks.getCompound(0);
            var target = expected.get(i);
            require(task.getString("type").equals("item") && task.getLong("count") == target.count()
                && task.getCompound("item").getString("id").equals(target.item())
                && task.contains("consume_items", Tag.TAG_BYTE) && !task.getBoolean("consume_items"),
                "Exact non-consuming item and count");
            var prefix = "quest." + quest.getString("id");
            var prose = english.getList(prefix + ".quest_desc", Tag.TAG_STRING);
            require(!english.getString(prefix + ".title").isBlank() && prose.size() == 3
                && prose.stream().anyMatch(line -> line.getAsString().contains(target.evidence())),
                "Native English instructional steps and exact amount");
        }
        System.out.println("PASS native FTB syntax, exact four non-consuming milestones, and English workshop costs");
    }

    private static void require(boolean result, String condition) {
        if (!result) throw new AssertionError(condition);
    }
}
