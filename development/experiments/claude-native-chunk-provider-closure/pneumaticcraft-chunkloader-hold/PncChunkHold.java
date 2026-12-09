package dev.atmx.pncchunkhold;

/** Decisions for the PneumaticCraft chunk-loading hold; the mixins delegate here. */
public final class PncChunkHold {
    private PncChunkHold() {
    }

    /** DynamicChunkLoader never keeps or adds a chunk; its own loop then releases in-session tickets. */
    public static boolean admit() {
        return false;
    }

    /** No air is charged for chunk loading that no longer happens. */
    public static int chunkloadAir(int nativeAmount) {
        return 0;
    }
}
