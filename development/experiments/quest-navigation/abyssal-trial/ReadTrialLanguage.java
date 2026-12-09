import dev.ftb.mods.ftblibrary.snbt.SNBT;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.nbt.Tag;

final class ReadTrialLanguage {
    public static void main(String[] args) throws Exception {
        var language = SNBT.readLines(Files.readAllLines(Path.of(args[0])));
        for (int i = 1; i < args.length; i++) {
            var key = "quest." + args[i];
            var title = language.getString(key + ".title");
            var body = language.getList(key + ".quest_desc", Tag.TAG_STRING);
            if (title.isBlank() || body.size() != 3) throw new AssertionError(key);
        }
        System.out.println("PASS native FTB English trial guidance");
    }
}
