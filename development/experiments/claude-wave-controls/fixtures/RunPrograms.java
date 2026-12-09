import java.io.ByteArrayInputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import org.squiddev.cobalt.LuaState;
import org.squiddev.cobalt.LuaThread;
import org.squiddev.cobalt.LuaValue;
import org.squiddev.cobalt.ValueFactory;
import org.squiddev.cobalt.Varargs;
import org.squiddev.cobalt.compiler.LoadState;
import org.squiddev.cobalt.lib.CoreLibraries;

/** Runs programs_fixture.lua in the Cobalt interpreter embedded in the pinned CC: Tweaked JAR. */
class RunPrograms {
    public static void main(String[] args) throws Exception {
        if (args.length != 5) throw new IllegalArgumentException("fixture module watch mode guard");
        LuaState state = LuaState.builder().build();
        CoreLibraries.standardGlobals(state);
        var fixture = LoadState.load(state, new ByteArrayInputStream(Files.readAllBytes(Path.of(args[0]))),
            "@programs_fixture.lua", state.globals());
        LuaValue[] sources = new LuaValue[4];
        for (int i = 0; i < 4; i++) sources[i] = ValueFactory.valueOf(Files.readAllBytes(Path.of(args[i + 1])));
        Varargs result = LuaThread.runMain(state, fixture, ValueFactory.varargsOf(sources));
        System.out.println(result.arg(2).checkString());
        System.out.println("PASS exact Cobalt CraftOS program cases: " + result.first().checkInteger());
    }
}
