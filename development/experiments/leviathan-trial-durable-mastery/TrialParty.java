package dev.atmx.leviathantrial;

import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.Tag;

/**
 * Per-boss trial variant and the direct phase-two damage dealt by members of the payer's team.
 *
 * <p>Kept under its own key so the 0.1.1 seven-field {@link TrialState} stays byte-compatible. After a rollback to
 * 0.1.1 this key is ignored: a Deep trial falls back to the standard 60% trial and no party credit is given.
 */
record TrialParty(UUID boss, TrialPhase.Variant variant, Map<UUID, Float> damage) {
    private static final String KEY = "atmxleviathan_abyssal_trial_party_v1";
    private static final String DAMAGE_SCOPE = "claimed_city_nonlethal_v1";
    /** Contributors kept per boss. Extra contributors still fight under native rules but earn no record. */
    static final int MAX_MEMBERS = 16;
    /** Share of maximum health that one player must deal during the trial phase to earn a personal step. */
    static final float CREDIT_SHARE = 0.05f;

    TrialParty {
        damage = Map.copyOf(damage);
    }

    static TrialParty fresh(UUID boss, TrialPhase.Variant variant) {
        return new TrialParty(boss, variant, Map.of());
    }

    static boolean isPresent(CompoundTag persistent) {
        return persistent.contains(KEY);
    }

    static void clear(CompoundTag persistent) {
        persistent.remove(KEY);
    }

    /** A missing record comes from the original standard trial. Unknown damage scope never supplies credit. */
    static TrialParty read(CompoundTag persistent, UUID actualBoss) {
        if (!(persistent.get(KEY) instanceof CompoundTag saved) || !saved.hasUUID("boss")
                || !actualBoss.equals(saved.getUUID("boss")) || !saved.contains("variant", Tag.TAG_STRING)
                || !saved.contains("damage", Tag.TAG_LIST)) return null;
        TrialPhase.Variant variant;
        try {
            variant = TrialPhase.Variant.valueOf(saved.getString("variant"));
        } catch (IllegalArgumentException invalid) {
            return null;
        }
        var list = (ListTag) saved.get("damage");
        if ((!list.isEmpty() && list.getElementType() != Tag.TAG_COMPOUND) || list.size() > MAX_MEMBERS) return null;
        if (!saved.contains("damage_scope")) return fresh(actualBoss, variant);
        if (!DAMAGE_SCOPE.equals(saved.getString("damage_scope"))) return null;
        var damage = new LinkedHashMap<UUID, Float>();
        for (int index = 0; index < list.size(); index++) {
            var entry = list.getCompound(index);
            if (!entry.hasUUID("player") || !entry.contains("dealt", Tag.TAG_FLOAT)) return null;
            float dealt = entry.getFloat("dealt");
            if (!Float.isFinite(dealt) || dealt < 0 || damage.put(entry.getUUID("player"), dealt) != null) return null;
        }
        return new TrialParty(actualBoss, variant, damage);
    }

    static TrialPhase.Variant variantOf(CompoundTag persistent, UUID actualBoss) {
        var party = read(persistent, actualBoss);
        if (party != null) return party.variant();
        return isPresent(persistent) ? null : TrialPhase.Variant.STANDARD;
    }

    void write(CompoundTag persistent) {
        var saved = new CompoundTag();
        saved.putUUID("boss", boss);
        saved.putString("variant", variant.name());
        saved.putString("damage_scope", DAMAGE_SCOPE);
        var list = new ListTag();
        damage.forEach((player, dealt) -> {
            var entry = new CompoundTag();
            entry.putUUID("player", player);
            entry.putFloat("dealt", dealt);
            list.add(entry);
        });
        saved.put("damage", list);
        persistent.put(KEY, saved);
    }

    /** Adds finite positive damage. A new contributor beyond the cap is ignored; existing ones keep accumulating. */
    TrialParty add(UUID player, float dealt) {
        if (!Float.isFinite(dealt) || dealt <= 0 || !damage.containsKey(player) && damage.size() >= MAX_MEMBERS) return this;
        var next = new LinkedHashMap<>(damage);
        next.merge(player, dealt, Float::sum);
        return new TrialParty(boss, variant, next);
    }

    boolean contributed(UUID player) {
        return damage.getOrDefault(player, 0f) > 0;
    }

    /**
     * Players who dealt at least the credit share of maximum health, plus the validated finisher. The caller passes
     * the finisher only after the payout path accepted that exact direct final hit and spent the trial.
     */
    Set<UUID> credited(float maximumHealth, UUID validatedFinisher) {
        var credited = new LinkedHashSet<UUID>();
        if (!(maximumHealth > 0) || !Float.isFinite(maximumHealth)) return credited;
        float needed = maximumHealth * CREDIT_SHARE;
        damage.forEach((player, dealt) -> {
            if (dealt >= needed) credited.add(player);
        });
        if (validatedFinisher != null) credited.add(validatedFinisher);
        return credited;
    }
}
