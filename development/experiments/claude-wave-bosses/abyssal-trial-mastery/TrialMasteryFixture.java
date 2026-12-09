package dev.atmx.leviathantrial;

import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import net.minecraft.core.BlockPos;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.world.level.ChunkPos;

/** Detached checks for the 0.1.2 phase variants, party record, credit rule and mastery ladder. Not shipped. */
public final class TrialMasteryFixture {
    private TrialMasteryFixture() {}

    public static void main(String[] args) {
        phases();
        party();
        ladder();
        System.out.println("PASS trial variants, team contribution record, credit rule, ladder order and 0.1.1 state compatibility");
    }

    private static void phases() {
        var standard = TrialPhase.Variant.STANDARD;
        var deep = TrialPhase.Variant.DEEP;
        check(TrialPhase.divisor(2.0f, true, standard) == 5.0f / 3.0f, "standard divisor");
        check(TrialPhase.divisor(2.0f, true, deep) == 4.0f / 3.0f, "deep divisor");
        check(TrialPhase.divisor(2.0f, false, deep) == 2.0f, "disabled keeps native divisor");
        check(TrialPhase.divisor(3.0f, true, deep) == 3.0f, "other constants untouched");
        float max = 400;
        check(TrialPhase.earlyTransition(240, max, standard) && !TrialPhase.earlyTransition(241, max, standard), "60% edge");
        check(TrialPhase.earlyTransition(300, max, deep) && !TrialPhase.earlyTransition(301, max, deep), "75% edge");
        check(!TrialPhase.earlyTransition(200, max, deep) && !TrialPhase.earlyTransition(200, max, standard), "native 50% is not early");
        check(TrialPhase.earlyTransition(260, max, deep) && !TrialPhase.earlyTransition(260, max, standard), "deep opens earlier");
        check(!TrialPhase.earlyTransition(Float.NaN, max, deep) && !TrialPhase.earlyTransition(1, 0, deep), "invalid health");
    }

    private static void party() {
        var boss = UUID.randomUUID();
        var payer = UUID.randomUUID();
        var mate = UUID.randomUUID();
        var tapper = UUID.randomUUID();
        var tag = new CompoundTag();
        check(TrialParty.read(tag, boss) == null && TrialParty.variantOf(tag, boss) == TrialPhase.Variant.STANDARD,
            "missing record is a standard 0.1.1 trial");
        var party = TrialParty.fresh(boss, TrialPhase.Variant.DEEP)
            .add(payer, 10).add(mate, 15).add(mate, 6).add(tapper, 1).add(payer, Float.NaN).add(payer, -4);
        party.write(tag);
        var read = TrialParty.read(tag, boss);
        check(read != null && read.equals(party) && read.variant() == TrialPhase.Variant.DEEP, "round trip");
        check(TrialParty.read(tag, UUID.randomUUID()) == null, "foreign boss rejected");
        // 400 max health: 5% is 20 damage.
        check(read.credited(400, null).equals(Set.of(mate)), "only the 5% contributor is credited");
        check(read.credited(400, tapper).equals(Set.of(mate, tapper)), "validated finisher is credited");
        check(read.credited(Float.NaN, mate).isEmpty(), "invalid maximum credits nobody");
        check(read.contributed(tapper) && !read.contributed(UUID.randomUUID()), "contribution presence");

        var full = TrialParty.fresh(boss, TrialPhase.Variant.STANDARD);
        var first = UUID.randomUUID();
        full = full.add(first, 1);
        for (int index = 1; index < TrialParty.MAX_MEMBERS + 4; index++) full = full.add(UUID.randomUUID(), 1);
        check(full.damage().size() == TrialParty.MAX_MEMBERS, "member cap");
        check(full.add(first, 5).damage().get(first) == 6f, "existing members still accumulate at the cap");

        var bad = new CompoundTag();
        party.write(bad);
        var saved = bad.getCompound("atmxleviathan_abyssal_trial_party_v1");
        saved.putString("variant", "SHALLOW");
        check(TrialParty.read(bad, boss) == null, "unknown variant rejected");
        party.write(bad);
        var duplicate = bad.getCompound("atmxleviathan_abyssal_trial_party_v1").getList("damage", 10);
        duplicate.add(duplicate.get(0).copy());
        check(TrialParty.read(bad, boss) == null, "duplicate contributor rejected");
        var oversized = new CompoundTag();
        TrialParty.fresh(boss, TrialPhase.Variant.STANDARD).write(oversized);
        var list = new ListTag();
        for (int index = 0; index <= TrialParty.MAX_MEMBERS; index++) {
            var entry = new CompoundTag();
            entry.putUUID("player", UUID.randomUUID());
            entry.putFloat("dealt", 1);
            list.add(entry);
        }
        oversized.getCompound("atmxleviathan_abyssal_trial_party_v1").put("damage", list);
        check(TrialParty.read(oversized, boss) == null, "oversized record rejected");

        // The 0.1.1 state record keeps its exact seven fields beside the separate party key.
        var state = new TrialState(boss, payer, UUID.randomUUID(), new BlockPos(1, 2, 3), new ChunkPos(4, 5), 6,
            TrialState.Stage.ARMED);
        var both = new CompoundTag();
        state.write(both);
        party.write(both);
        check(both.getCompound("atmxleviathan_abyssal_trial_v1").size() == 7 && state.equals(TrialState.read(both, boss)),
            "0.1.1 state record unchanged");
        TrialParty.clear(both);
        check(TrialState.read(both, boss) != null && TrialParty.read(both, boss) == null, "clear removes only the party");
    }

    private static void ladder() {
        var recorded = new HashSet<Object>();
        check(TrialCompletion.MILESTONE.toString().equals("atmxleviathantrial:abyssal_victory"), "0.1.1 milestone id kept");
        check(TrialCompletion.WITNESS.toString().equals("atmxleviathantrial:committed_native_trial"), "0.1.1 witness kept");
        check(TrialCompletion.nextStep(recorded::contains) == TrialCompletion.MILESTONE, "first step");
        recorded.add(TrialCompletion.MILESTONE);
        check(TrialCompletion.nextStep(recorded::contains) == TrialCompletion.RETURN, "second step");
        recorded.add(TrialCompletion.RETURN);
        check(TrialCompletion.nextStep(recorded::contains) == TrialCompletion.MASTERY, "third step");
        recorded.add(TrialCompletion.MASTERY);
        check(TrialCompletion.nextStep(recorded::contains) == null, "ladder complete");
        check(TrialCompletion.earnsDeepVictory(TrialPhase.Variant.DEEP, true), "deep victory for a master");
        check(!TrialCompletion.earnsDeepVictory(TrialPhase.Variant.DEEP, false), "no deep victory without prior mastery");
        check(!TrialCompletion.earnsDeepVictory(TrialPhase.Variant.STANDARD, true), "standard never gives deep victory");

        var boss = UUID.randomUUID();
        var armed = new TrialState(boss, UUID.randomUUID(), UUID.randomUUID(), BlockPos.ZERO, new ChunkPos(0, 0), 1,
            TrialState.Stage.ARMED);
        var started = armed.advance(TrialState.Stage.PHASE_STARTED);
        var spent = started.advance(TrialState.Stage.SPENT);
        check(TrialCompletion.confirmed(started, spent, true), "committed transition");
        check(!TrialCompletion.confirmed(started, spent, false), "uncommitted death");
        check(!TrialCompletion.confirmed(started, started, true), "no payout, no record");
        check(!TrialCompletion.confirmed(armed, spent, true), "phase never started");
        check(!TrialCompletion.confirmed(started, null, true), "cleared state");
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
