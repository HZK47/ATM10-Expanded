import dev.atmx.rftoolsbossguard.BossRule;

import java.util.Map;
import java.util.Set;
import java.util.function.Function;

/** Detached plain-JVM check of the #c:bosses rule; a string set stands in for the tag and a map for the registry. */
public final class BossRuleFixture {
    private static int cases;

    private static void expect(boolean actual, boolean expected, String label) {
        cases++;
        if (actual != expected) {
            throw new AssertionError(label + ": expected " + expected + " but was " + actual);
        }
    }

    public static void main(String[] args) {
        Set<String> bosses = Set.of("minecraft:wither", "minecraft:ender_dragon", "cataclysm:ignis", "twilightforest:naga");
        Map<String, String> registry = Map.of(
                "minecraft:zombie", "minecraft:zombie", "minecraft:wither", "minecraft:wither",
                "minecraft:ender_dragon", "minecraft:ender_dragon", "minecraft:elder_guardian", "minecraft:elder_guardian",
                "cataclysm:ignis", "cataclysm:ignis", "twilightforest:naga", "twilightforest:naga");
        Function<String, String> resolve = registry::get;

        expect(BossRule.refuses("minecraft:wither", bosses::contains), true, "Wither type");
        expect(BossRule.refuses("minecraft:zombie", bosses::contains), false, "Zombie type");
        expect(BossRule.refuses((String) null, bosses::contains), false, "no type");
        expect(BossRule.refuses("minecraft:ender_dragon", resolve, bosses::contains), true, "Ender Dragon id");
        expect(BossRule.refuses("cataclysm:ignis", resolve, bosses::contains), true, "modded boss id");
        expect(BossRule.refuses("twilightforest:naga", resolve, bosses::contains), true, "Twilight boss id");
        expect(BossRule.refuses("minecraft:elder_guardian", resolve, bosses::contains), false, "untagged mini-boss id");
        expect(BossRule.refuses("minecraft:zombie", resolve, bosses::contains), false, "ordinary mob id");
        expect(BossRule.refuses((String) null, resolve, bosses::contains), false, "empty syringe id");
        expect(BossRule.refuses("missingmod:ghost", resolve, bosses::contains), false, "unregistered id");
        expect(BossRule.refuses("minecraft:wither", resolve, Set.<String>of()::contains), false, "tag emptied by data");
        System.out.println("PASS " + cases + " BossRule cases");
    }
}
