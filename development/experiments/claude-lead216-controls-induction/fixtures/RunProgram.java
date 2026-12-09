import java.io.ByteArrayInputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.squiddev.cobalt.LuaState;
import org.squiddev.cobalt.LuaThread;
import org.squiddev.cobalt.ValueFactory;
import org.squiddev.cobalt.Varargs;
import org.squiddev.cobalt.compiler.LoadState;
import org.squiddev.cobalt.lib.CoreLibraries;

/** Runs induction_fixture.lua against the packaged program in the Cobalt interpreter embedded in the pinned CC: Tweaked JAR. */
class RunProgram {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) throw new IllegalArgumentException("fixture program");
        LuaState state = LuaState.builder().build();
        CoreLibraries.standardGlobals(state);
        var fixture = LoadState.load(state, new ByteArrayInputStream(Files.readAllBytes(Path.of(args[0]))),
            "@induction_fixture.lua", state.globals());
        Varargs result = LuaThread.runMain(state, fixture, ValueFactory.valueOf(Files.readAllBytes(Path.of(args[1]))));
        System.out.println(result.arg(2).checkString());
        System.out.println("PASS exact Cobalt CraftOS induction monitor cases: " + result.first().checkInteger());
    }
}
