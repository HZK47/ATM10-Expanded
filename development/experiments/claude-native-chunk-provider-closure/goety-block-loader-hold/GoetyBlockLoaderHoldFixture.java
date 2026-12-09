package dev.atmx.goetyblockhold;

import java.lang.reflect.Modifier;
import java.util.Map;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

/**
 * Detached check (no Minecraft server, no Mixin bootstrap):
 * 1. the compiled handler answers false and cancels, whatever the native value would have been;
 * 2. the real Goety 3.2.3 targets load detached, implement IChunkLoader and declare shouldChunkLoad()Z, while the
 *    untargeted Arca and Pithos keep their own declarations and the Wolf Totem inherits the false interface default;
 * 3. the real ChunkLoadData drops exactly the removed position across a save/load round trip, which is the saved
 *    state the native release branch and the worldLoad replay act on.
 */
public final class GoetyBlockLoaderHoldFixture {
    private static final String ENTITIES = "com.Polarice3.Goety.common.blocks.entities.";

    public static void main(String[] args) throws Exception {
        exerciseCompiledHandler();
        checkDetachedTargets();
        checkSavedPositions();
        System.out.println("PASS compiled Goety block-loader hold, detached target shape and native ChunkLoadData retirement");
    }

    private static void exerciseCompiledHandler() throws Exception {
        var mixin = Class.forName("dev.atmx.goetyblockhold.mixin.GoetyBlockLoaderHoldMixin");
        var constructor = mixin.getDeclaredConstructor();
        var hold = mixin.getDeclaredMethod("atmx$holdBlockLoader", CallbackInfoReturnable.class);
        check(constructor.trySetAccessible() && hold.trySetAccessible(), "Compiled handler cannot be invoked");
        check(!Modifier.isStatic(hold.getModifiers()) && hold.getReturnType() == void.class, "Handler shape changed");
        var instance = constructor.newInstance();
        for (var target : new String[] {"NightBeaconBlockEntity", "ResonanceCrystalBlockEntity", "OminousIdolBlockEntity"}) {
            var callback = new CallbackInfoReturnable<Boolean>("shouldChunkLoad", true);
            hold.invoke(instance, callback);
            check(callback.isCancelled(), "Handler did not cancel for " + target);
            check(Boolean.FALSE.equals(callback.getReturnValue()) && !callback.getReturnValueZ(), "Handler did not answer false for " + target);
        }
    }

    private static void checkDetachedTargets() throws Exception {
        var loader = GoetyBlockLoaderHoldFixture.class.getClassLoader();
        var chunkLoader = Class.forName("com.Polarice3.Goety.api.entities.IChunkLoader", false, loader);
        for (var name : new String[] {"NightBeaconBlockEntity", "ResonanceCrystalBlockEntity", "OminousIdolBlockEntity",
                                      "ArcaBlockEntity", "PithosBlockEntity"}) {
            var type = Class.forName(ENTITIES + name, false, loader);
            check(chunkLoader.isAssignableFrom(type), name + " is no longer an IChunkLoader");
            var method = type.getDeclaredMethod("shouldChunkLoad");
            check(method.getReturnType() == boolean.class && Modifier.isPublic(method.getModifiers())
                  && !Modifier.isStatic(method.getModifiers()), name + ".shouldChunkLoad()Z changed");
        }
        var defaultMethod = chunkLoader.getDeclaredMethod("shouldChunkLoad");
        check(defaultMethod.isDefault(), "IChunkLoader.shouldChunkLoad is no longer a default method");
        var totem = Class.forName("com.Vivideru.Goety.common.blocks.entities.WolfTotemBlockEntity", false, loader);
        check(chunkLoader.isAssignableFrom(totem), "Wolf Totem hierarchy changed");
        for (var type = totem; type != null; type = type.getSuperclass()) {
            for (var declared : type.getDeclaredMethods()) {
                check(!declared.getName().equals("shouldChunkLoad"), "Wolf Totem hierarchy now overrides shouldChunkLoad: " + type);
            }
        }
    }

    @SuppressWarnings("unchecked")
    private static void checkSavedPositions() throws Exception {
        var loader = GoetyBlockLoaderHoldFixture.class.getClassLoader();
        var dataType = Class.forName("com.Polarice3.Goety.common.world.data.ChunkLoadData", true, loader);
        var create = dataType.getMethod("create");
        var load = dataType.getMethod("load", CompoundTag.class, Class.forName("net.minecraft.core.HolderLookup$Provider"));
        var save = dataType.getMethod("save", CompoundTag.class, Class.forName("net.minecraft.core.HolderLookup$Provider"));
        var add = dataType.getMethod("addPosition", BlockPos.class, int.class);
        var remove = dataType.getMethod("removePosition", BlockPos.class);
        var has = dataType.getMethod("hasPosition", BlockPos.class);
        var positions = dataType.getMethod("getPositions");
        var dirty = dataType.getMethod("isDirty");
        var beacon = new BlockPos(-17, 72, 48);
        var idol = new BlockPos(310, 64, -90);
        var arca = new BlockPos(5, 80, 5);

        var data = create.invoke(null);
        add.invoke(data, beacon, 5);
        add.invoke(data, idol, 9);
        add.invoke(data, arca, 5);
        data = load.invoke(null, save.invoke(data, new CompoundTag(), null), null);
        check(((Map<BlockPos, Integer>) positions.invoke(data)).equals(Map.of(beacon, 5, idol, 9, arca, 5)),
              "Native ChunkLoadData round trip changed");
        check(!(Boolean) dirty.invoke(data), "Freshly loaded ChunkLoadData is dirty");
        // The native release branch and the worldLoad replay both call removePosition for a held loader.
        remove.invoke(data, beacon);
        remove.invoke(data, idol);
        check((Boolean) dirty.invoke(data), "Native removal is not marked for saving");
        data = load.invoke(null, save.invoke(data, new CompoundTag(), null), null);
        check(!(Boolean) has.invoke(data, beacon) && !(Boolean) has.invoke(data, idol), "Retired positions replayed after save");
        check(((Map<BlockPos, Integer>) positions.invoke(data)).equals(Map.of(arca, 5)), "Untargeted saved position changed");
    }

    private static void check(boolean success, String message) {
        if (!success) throw new AssertionError(message);
    }
}
