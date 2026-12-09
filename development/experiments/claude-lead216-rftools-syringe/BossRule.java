package dev.atmx.rftoolsbossguard;

import java.util.function.Function;
import java.util.function.Predicate;

/**
 * Plain-JVM decision rule shared by the syringe and spawner guards: a mob is refused only when it resolves
 * to a known entity type that the {@code #c:bosses} entity type tag holds. No id, or an id that names no
 * registered entity type, is left to RFTools' own handling.
 */
public final class BossRule {
    private BossRule() {
    }

    public static <T> boolean refuses(T type, Predicate<? super T> inBossTag) {
        return type != null && inBossTag.test(type);
    }

    public static <K, T> boolean refuses(K id, Function<? super K, ? extends T> resolve, Predicate<? super T> inBossTag) {
        return id != null && refuses(resolve.apply(id), inBossTag);
    }
}
