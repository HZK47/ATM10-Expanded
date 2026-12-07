package atm10expanded.activity;

import java.util.Objects;
import java.util.UUID;

import mekanism.common.config.MekanismConfig;
import mekanism.common.tile.machine.TileEntityDimensionalStabilizer;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.Tag;

/** Server-side opt-in state attached to the existing stabilizer block entity. */
final class StabilizerMode {
    private static final String KEY = "atmx_chunk_activity";
    static final String DATA = "data";
    static final String MACHINERY = "machinery";
    static final String ENTITIES = "entities";
    static final String DISABLED = "disabled";

    private StabilizerMode() {}

    static boolean controls(TileEntityDimensionalStabilizer tile) {
        return tile.getPersistentData().contains(KEY);
    }

    static String mode(TileEntityDimensionalStabilizer tile) {
        if (!controls(tile)) return "vanilla";
        var requested = tile.getPersistentData().getCompound(KEY).getString("mode");
        return DATA.equals(requested) || MACHINERY.equals(requested) || ENTITIES.equals(requested)
                ? requested : DISABLED;
    }

    static boolean permits(TileEntityDimensionalStabilizer tile, UUID owner, String team) {
        if (owner == null || !MekanismConfig.general.allowChunkloading.get()) return false;
        var root = tile.getPersistentData();
        if (!root.contains(KEY, Tag.TAG_COMPOUND)) return false;
        var state = root.getCompound(KEY);
        return !DISABLED.equals(mode(tile)) && state.hasUUID("owner") && state.hasUUID("team")
                && Objects.equals(owner, state.getUUID("owner")) && state.getUUID("team").toString().equals(team);
    }

    static void set(TileEntityDimensionalStabilizer tile, String mode, UUID owner, UUID team) {
        var state = new CompoundTag();
        state.putString("mode", mode);
        state.putUUID("owner", owner);
        if (team != null) state.putUUID("team", team);
        tile.getPersistentData().put(KEY, state);
        tile.setChanged();
        tile.setActive(false);
        tile.getChunkLoader().refreshChunkTickets();
    }
}
