import dev.ftb.mods.ftblibrary.snbt.SNBT;
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;

public final class AuditOriginalQuests {
    private static final String BASE = "config/ftbquests/quests/";

    private static CompoundTag parse(ZipFile zip, ZipEntry member) throws IOException {
        try (var reader = new BufferedReader(new InputStreamReader(
                zip.getInputStream(member), StandardCharsets.UTF_8))) {
            return SNBT.readLines(reader.lines().toList());
        }
    }

    public static void main(String[] args) throws IOException {
        try (var zip = new ZipFile(args[0])) {
            CompoundTag groups = parse(zip, zip.getEntry(BASE + "chapter_groups.snbt"));
            for (Tag value : groups.getList("chapter_groups", Tag.TAG_COMPOUND)) {
                System.out.println("group	" + ((CompoundTag) value).getString("id"));
            }
            for (ZipEntry member : zip.stream()
                    .filter(e -> e.getName().startsWith(BASE + "chapters/") && e.getName().endsWith(".snbt"))
                    .toList()) {
                CompoundTag chapter = parse(zip, member);
                String chapterId = chapter.getString("id");
                System.out.println(String.join("	", "chapter", chapterId,
                        member.getName().substring((BASE + "chapters/").length()),
                        chapter.getString("group")));
                for (Tag value : chapter.getList("quest_links", Tag.TAG_COMPOUND)) {
                    CompoundTag link = (CompoundTag) value;
                    System.out.println(String.join("	", "link", link.getString("id"),
                            chapterId, link.getString("linked_quest")));
                }
                for (Tag value : chapter.getList("quests", Tag.TAG_COMPOUND)) {
                    CompoundTag quest = (CompoundTag) value;
                    var dependencies = quest.getList("dependencies", Tag.TAG_STRING);
                    var dependencyIds = dependencies.stream().map(Tag::getAsString).toList();
                    System.out.println(String.join("	", "quest", quest.getString("id"), chapterId,
                            String.join(",", dependencyIds), quest.getString("dependency_requirement"),
                            Integer.toString(quest.getInt("min_required_dependencies")),
                            Integer.toString(quest.getList("tasks", Tag.TAG_COMPOUND).size()),
                            Integer.toString(quest.getList("rewards", Tag.TAG_COMPOUND).size())));
                    for (Tag rawTask : quest.getList("tasks", Tag.TAG_COMPOUND)) {
                        CompoundTag task = (CompoundTag) rawTask;
                        System.out.println(String.join("\t", "task", task.getString("id"),
                                quest.getString("id"), task.getString("type")));
                    }
                    for (Tag rawReward : quest.getList("rewards", Tag.TAG_COMPOUND)) {
                        CompoundTag reward = (CompoundTag) rawReward;
                        System.out.println(String.join("\t", "reward", reward.getString("id"),
                                quest.getString("id"), reward.getString("type")));
                    }
                }
            }
        }
    }
}
