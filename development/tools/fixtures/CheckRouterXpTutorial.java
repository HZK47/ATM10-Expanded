import dev.ftb.mods.ftblibrary.snbt.SNBT;
import java.nio.file.Path;
import java.util.HashSet;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;

public final class CheckRouterXpTutorial {
    public static void main(String[] args) throws Exception {
        CompoundTag before = SNBT.tryRead(Path.of(args[0]));
        CompoundTag after = SNBT.tryRead(Path.of(args[1]));
        String questId = "6B747129A85AA768";
        String base = "quest." + questId;
        var keys = new HashSet<>(before.getAllKeys());
        keys.add(base + ".title");
        keys.add(base + ".quest_subtitle");
        if (!after.getAllKeys().equals(keys)) {
            throw new IllegalStateException("Unexpected changes in the existing locale");
        }
        for (String name : before.getAllKeys()) {
            if (before.get(name).equals(after.get(name)) == name.equals(base + ".quest_desc")) {
                throw new IllegalStateException("Unexpected original quest text change: " + name);
            }
        }
        var pages = after.getList(base + ".quest_desc", Tag.TAG_STRING);
        long pageBreaks = pages.stream().map(Tag::getAsString).filter("{@pagebreak}"::equals).count();
        if (pageBreaks != 3 || !after.getString(base + ".title").equals("Collect and Store XP With a Router")) {
            throw new IllegalStateException("The four authored tutorial pages were not parsed");
        }
        var chapter = SNBT.tryRead(Path.of(args[2]));
        if (args.length == 4) {
            var active = SNBT.tryRead(Path.of(args[3]));
            for (String field : new String[]{"id", "group", "quests", "quest_links"}) {
                if (!java.util.Objects.equals(chapter.get(field), active.get(field))) {
                    throw new IllegalStateException("Packaged progression or quest links differ in " + field);
                }
            }
        }
        for (Tag value : chapter.getList("quests", Tag.TAG_COMPOUND)) {
            CompoundTag quest = (CompoundTag) value;
            if (quest.getString("id").equals(questId)) {
                var tasks = quest.getList("tasks", Tag.TAG_COMPOUND);
                var rewards = quest.getList("rewards", Tag.TAG_COMPOUND);
                if (tasks.size() != 1 || rewards.size() != 1
                        || !tasks.getCompound(0).getCompound("item").getString("id").equals("modularrouters:xp_vacuum_augment")) {
                    throw new IllegalStateException("The existing quest condition or reward changed");
                }
                System.out.println("FTB parsed four pages, kept the original XP Vacuum Augment task and retained its reward.");
                return;
            }
        }
        throw new IllegalStateException("The original Modular Routers quest did not resolve");
    }
}
