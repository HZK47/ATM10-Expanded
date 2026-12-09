package dev.atmx.arspermhold;

import static dev.atmx.chunkclosure.fixture.SavedTicketFixture.check;

import dev.atmx.chunkclosure.fixture.SavedTicketFixture;
import java.util.UUID;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.neoforged.neoforge.common.world.chunk.TicketController;
import net.neoforged.neoforge.common.world.chunk.TicketHelper;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

public final class ArsPermanenceFixture {
    public static void main(String[] args) throws Exception {
        // Static handlers of the compiled ChunkLoadingData hold, called directly (no Mixin bootstrap).
        var mixin = Class.forName("dev.atmx.arspermhold.mixin.ChunkLoadingDataHold");
        for (var name : new String[] {"atmx$releaseOnlyUpdate", "atmx$releaseOnlyLogin"}) {
            var flag = mixin.getDeclaredMethod(name, boolean.class);
            check(flag.trySetAccessible(), "Compiled flag handler cannot be invoked");
            check(Boolean.FALSE.equals(flag.invoke(null, true)) && Boolean.FALSE.equals(flag.invoke(null, false)),
                "Add flag was not forced to release");
        }
        var migration = mixin.getDeclaredMethod("atmx$dropMigrationAdd", TicketController.class, ServerLevel.class,
            UUID.class, int.class, int.class, boolean.class, boolean.class);
        check(migration.trySetAccessible(), "Compiled migration redirect cannot be invoked");
        // A null controller and level prove the migration add is dropped without reaching NeoForge.
        check(Boolean.FALSE.equals(migration.invoke(null, null, null, SavedTicketFixture.ENTITY_OWNER, -2, 3, true, true)),
            "Migration add was not dropped");

        var retire = mixin.getDeclaredMethod("atmx$retireSavedRituals", ServerLevel.class, TicketHelper.class,
            CallbackInfo.class);
        check(retire.trySetAccessible(), "Compiled RETURN handler cannot be invoked");
        SavedTicketFixture.retirementCase(ResourceLocation.parse("ars_additions:chunk_loading"), (level, tickets) -> {
            try {
                retire.invoke(null, level, tickets, new CallbackInfo("validateTickets", false));
            } catch (ReflectiveOperationException failure) {
                throw new IllegalStateException(failure);
            }
        });
        System.out.println("PASS Ars Additions release-only flags, dropped migration add, partition retirement and owner isolation");
    }
}
