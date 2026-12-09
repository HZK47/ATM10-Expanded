import java.nio.file.Files;
import java.nio.file.Path;
import java.util.zip.ZipFile;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.tree.ClassNode;
import org.objectweb.asm.tree.FieldInsnNode;
import org.objectweb.asm.tree.MethodInsnNode;
import org.objectweb.asm.tree.MethodNode;
import org.objectweb.asm.tree.TypeInsnNode;

/**
 * Lifts the exact original {@code MoveItemsBehavior.work} bytecode and the compiled companion override
 * into two probe classes so one JVM can run both against the same counting item handlers. Only calls that
 * need a live world or a live drawer block entity are redirected to {@link NativeMoveFixture}; every
 * handler call, branch and loop is left exactly as compiled.
 */
final class DetachedMoveMethod {
    private static final String NATIVE = "com/buuz135/functionalstorage/item/component/MoveItemsBehavior";
    private static final String MIXIN = "dev/atmx/fsmoveexit/mixin/MoveItemsEarlyExitMixin";
    private static final String DRAWER = "com/buuz135/functionalstorage/block/tile/ItemControllableDrawerTile";
    private static final String CONTROLLABLE = "Lcom/buuz135/functionalstorage/block/tile/ControllableDrawerTile;";
    private static final String UPGRADE = "com/buuz135/functionalstorage/item/UpgradeItem";
    private static final String LEVEL = "net/minecraft/world/level/Level";
    private static final String FIXTURE = "NativeMoveFixture";
    private static final String FIXTURE_BEHAVIOR = "NativeMoveFixture$Behavior";
    private static final String FIXTURE_DRAWER = "NativeMoveFixture$Drawer";
    private static final String NATIVE_CAPABILITY = "(Lnet/neoforged/neoforge/capabilities/BlockCapability;"
        + "Lnet/minecraft/core/BlockPos;Ljava/lang/Object;)Ljava/lang/Object;";
    private static final String FIXTURE_CAPABILITY = "(Lnet/minecraft/world/level/Level;"
        + "Lnet/neoforged/neoforge/capabilities/BlockCapability;Lnet/minecraft/core/BlockPos;"
        + "Ljava/lang/Object;)Ljava/lang/Object;";

    public static void main(String[] args) throws Exception {
        var provider = Path.of(args[0]);
        var companion = Path.of(args[1]);
        var directory = Path.of(args[2]);
        Files.createDirectories(directory);
        emit("DetachedMoveProbeStock", read(provider, NATIVE), NATIVE, directory);
        emit("DetachedMoveProbePatched", read(companion, MIXIN), MIXIN, directory);
    }

    private static ClassNode read(Path jar, String internalName) throws Exception {
        var node = new ClassNode();
        try (var archive = new ZipFile(jar.toFile());
                var bytes = archive.getInputStream(archive.getEntry(internalName + ".class"))) {
            new ClassReader(bytes).accept(node, ClassReader.EXPAND_FRAMES);
        }
        return node;
    }

    private static void emit(String probeName, ClassNode source, String owner, Path directory) throws Exception {
        MethodNode body = source.methods.stream()
            .filter(method -> method.name.equals("work") && method.desc.contains(CONTROLLABLE))
            .reduce((first, second) -> { throw new AssertionError("Expected exactly one work method"); })
            .orElseThrow();
        int drawerTypes = 0, storageReads = 0, directions = 0, capabilities = 0, behaviorReads = 0;
        for (var instruction : body.instructions) {
            if (instruction instanceof TypeInsnNode type && type.desc.equals(DRAWER)) {
                type.desc = FIXTURE_DRAWER;
                drawerTypes++;
            } else if (instruction instanceof FieldInsnNode field && field.owner.equals(owner)) {
                field.owner = FIXTURE_BEHAVIOR;
                behaviorReads++;
            } else if (instruction instanceof MethodInsnNode call) {
                if (call.owner.equals(DRAWER) && call.name.equals("getStorage")) {
                    call.owner = FIXTURE_DRAWER;
                    storageReads++;
                } else if (call.owner.equals(UPGRADE) && call.name.equals("getDirection")) {
                    call.setOpcode(Opcodes.INVOKESTATIC);
                    call.owner = FIXTURE;
                    call.name = "direction";
                    call.itf = false;
                    directions++;
                } else if (call.name.equals("getCapability") && call.owner.equals(LEVEL)
                        && call.desc.equals(NATIVE_CAPABILITY)) {
                    call.setOpcode(Opcodes.INVOKESTATIC);
                    call.owner = FIXTURE;
                    call.name = "capability";
                    call.desc = FIXTURE_CAPABILITY;
                    call.itf = false;
                    capabilities++;
                } else if (call.owner.equals(owner)) {
                    call.owner = FIXTURE_BEHAVIOR;
                    behaviorReads++;
                } else if (call.owner.startsWith("com/buuz135/")) {
                    throw new AssertionError("Unexpected Functional Storage call " + call.owner + "." + call.name);
                }
            }
        }
        if (drawerTypes != 2 || storageReads != 2 || directions != 1 || capabilities != 1 || behaviorReads != 3)
            throw new AssertionError("Unexpected dependency shape in " + probeName + ": " + drawerTypes + ","
                + storageReads + "," + directions + "," + capabilities + "," + behaviorReads);
        body.visibleAnnotations = null;
        body.invisibleAnnotations = null;
        body.localVariables = null;
        var descriptor = body.desc.replace(CONTROLLABLE, "Ljava/lang/Object;");
        var probe = new ClassWriter(ClassWriter.COMPUTE_FRAMES | ClassWriter.COMPUTE_MAXS);
        probe.visit(Opcodes.V21, Opcodes.ACC_PUBLIC | Opcodes.ACC_FINAL, probeName, null, FIXTURE_BEHAVIOR, null);
        var constructor = probe.visitMethod(Opcodes.ACC_PUBLIC, "<init>", "()V", null, null);
        constructor.visitCode();
        constructor.visitVarInsn(Opcodes.ALOAD, 0);
        constructor.visitMethodInsn(Opcodes.INVOKESPECIAL, FIXTURE_BEHAVIOR, "<init>", "()V", false);
        constructor.visitInsn(Opcodes.RETURN);
        constructor.visitMaxs(0, 0);
        constructor.visitEnd();
        body.accept(probe.visitMethod(Opcodes.ACC_PUBLIC, "work", descriptor, null, null));
        probe.visitEnd();
        Files.write(directory.resolve(probeName + ".class"), probe.toByteArray());
        System.out.println("LIFTED " + probeName + " from " + owner);
    }
}
