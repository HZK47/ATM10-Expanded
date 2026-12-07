package atm10expanded.activity;

import java.util.List;
import java.util.Map;
import java.util.Set;

import static atm10expanded.activity.AdmissionPlanner.*;
import static atm10expanded.activity.AdmissionPlanner.Capability.*;
import static atm10expanded.activity.AdmissionPlanner.Outcome.*;

public final class AdmissionPlannerTest {
    public static void main(String[] args) {
        var at = new Chunk("overworld", 10, 20);
        var beside = new Chunk("overworld", 11, 20);
        var otherDimension = new Chunk("nether", 10, 20);
        var limits = new Limits(25, 9, 4, 7, 2, 5);
        var machines = Map.of(at, Set.of(RESIDENCY, INDUSTRIAL), beside, Set.of(RESIDENCY));
        var fees = Map.of(RESIDENCY, 100L, INDUSTRIAL, 4900L);
        var alpha = new Request("alpha", "red", at, machines, fees, 50, true, true);
        var beta = new Request("beta", "blue", at, machines, fees, 50, true, true);
        var denied = new Request("delta", "intruder", at, machines, fees, 50, false, true);
        var funds = Map.of("alpha", 5000L, "beta", 5000L);

        var overlap = plan(List.of(beta, alpha, denied), Map.of(), funds, 10, limits, "", false);
        check(decision(overlap, "beta").quotedFePerTick() == 5000, "First team pays once");
        check(decision(overlap, "alpha").outcome() == SHARED && decision(overlap, "alpha").quotedFePerTick() == 0,
                "Authorized overlap reuses one footprint");
        check(decision(overlap, "delta").outcome() == DENIED, "Overlap gives no authorization");
        check(overlap.artificial().size() == 2 && overlap.requested().equals(Set.of(at)), "Halo stays separate");
        var rotated = plan(List.of(beta, alpha), Map.of(), funds, 10, limits, overlap.lastTeam(), false);
        check(decision(rotated, "alpha").quotedFePerTick() == 5000, "A later team gets the first reservation");

        var mixed = plan(List.of(alpha), Map.of(at, Set.of(RESIDENCY)), Map.of("alpha", 4900L),
                10, limits, "", false);
        check(decision(mixed, "alpha").quotedFePerTick() == 4900, "Naturally provided capabilities are free");
        check(mixed.artificial().get(at).equals(Set.of(INDUSTRIAL)), "Artificial capability is incremental");
        check(decision(mixed, "alpha").purchased().equals(Set.of(INDUSTRIAL)), "Only the marginal capability is purchased");
        var base = new Request("data", "red", at, Map.of(at, Set.of(RESIDENCY)),
                Map.of(RESIDENCY, 100L), 50, true, true);
        var machine = new Request("work", "red", at, Map.of(at, Set.of(RESIDENCY, INDUSTRIAL)), fees, 50, true, true);
        var combined = plan(List.of(machine, base), Map.of(), Map.of("data", 100L, "work", 4900L),
                10, new Limits(1, 0, 0, 0, 1, 1), "", false);
        check(combined.requested().equals(Set.of(at)) && combined.artificial().get(at).equals(Set.of(RESIDENCY, INDUSTRIAL)),
                "One shared cell counts once toward both team and server limits");
        check(decision(combined, "data").purchased().equals(Set.of(RESIDENCY)) &&
                decision(combined, "work").quotedFePerTick() == 4900,
                "Overlapping machinery contributes only the additional tariff");
        var natural = plan(List.of(alpha), Map.of(at, machines.get(at)), Map.of(), 10, limits, "", false);
        check(decision(natural, "alpha").outcome() == NATURAL && natural.artificial().isEmpty(),
                "A player fully satisfying the request removes its artificial halo and bill");

        var haloDenied = plan(List.of(alpha), Map.of(), funds, 10, new Limits(25, 9, 4, 0, 2, 5), "", false);
        check(decision(haloDenied, "alpha").outcome() == QUOTA && haloDenied.artificial().isEmpty(),
                "No partial application when the whole footprint exceeds quota");

        var other = new Request("alpha", "red", otherDimension, Map.of(otherDimension, Set.of(RESIDENCY)),
                Map.of(RESIDENCY, 100L), 50, true, true);
        var dimensions = plan(List.of(alpha, other), Map.of(), Map.of("alpha", 5100L), 10, limits, "", false);
        check(dimensions.requested().equals(Set.of(at, otherDimension)), "Dimension is part of chunk identity");
        var underfunded = plan(List.of(alpha, other), Map.of(), funds, 10, limits, "", false);
        check(underfunded.artificial().keySet().equals(Set.of(otherDimension)), "One source shares one balance");
        check(underfunded.decisions().stream().anyMatch(value -> value.outcome() == POWER), "Power denial is visible");

        var entity = new Request("entity", "red", at, Map.of(at, Set.of(ENTITY), beside, Set.of(ENTITY)),
                Map.of(ENTITY, 50000L), 50, true, false);
        check(decision(plan(List.of(entity), Map.of(), Map.of(), 10, limits, "", true), "entity").outcome() == OFFLINE,
                "Offline policy rejects entity activity even when offline industry is enabled");
        var entityOnline = new Request("entity", "red", at, entity.footprint(), entity.tariffs(), 50, true, true);
        check(decision(plan(List.of(entityOnline), Map.of(), Map.of("entity", 50000L), 10,
                new Limits(25, 1, 4, 7, 2, 5), "", false), "entity").outcome() == QUOTA,
                "Native entity halos consume entity budget");

        var unsupported = new Request("unsupported", "blue", at, Map.of(), Map.of(), 50, true, true);
        check(decision(plan(List.of(unsupported), Map.of(), Map.of(), 10, limits, "", false), "unsupported")
                .outcome() == UNSUPPORTED, "An unverified footprint cannot turn into a mode");
        check(decision(plan(List.of(alpha), Map.of(), funds, 50, limits, "", false), "alpha").outcome() == EXPIRED,
                "An expired request does not reserve a footprint");
        System.out.println("PASS: authorization, expiry, overlap, natural coverage, balance, dimensions, halos, offline, fairness");
    }

    private static Decision decision(Plan plan, String source) {
        return plan.decisions().stream().filter(value -> value.request().source().equals(source)).findFirst().orElseThrow();
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
}
