package dev.atmx.sccartchunkhold;

/** Decisions for the Steve's Carts chunk-loader hold; the mixins delegate here. */
public final class CartChunkHold {
    private CartChunkHold() {
    }

    /** Every requested ticket update or loader activation becomes a release or deactivation. */
    public static boolean admit(boolean requested) {
        return false;
    }

    /** A server-side module still carrying an active flag (old world data) is switched off. */
    public static boolean settle(boolean clientSide, boolean loading) {
        return !clientSide && loading;
    }
}
