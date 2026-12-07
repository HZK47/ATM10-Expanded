package atm10expanded.activity;

import java.util.Set;
import java.util.stream.LongStream;
import java.util.stream.Collectors;

public final class WakeBudgetLedgerTest {
    public static void main(String[] args) {
        var budgets = new WakeBudgetLedger();
        budgets.commit(42, "overworld", 10, 110, 4);
        require(!budgets.fits(42, "overworld", 1, 1, 0), "duplicate dimension");
        require(!budgets.fits(42, "nether", 16, 100, 0), "requested-cell cap");
        require(!budgets.fits(42, "nether", 1, 147, 0), "block-qualified cap");
        require(!budgets.fits(42, "nether", 1, 1, 6), "entity-qualified cap");
        budgets.commit(42, "nether", 12, 100, 5);
        budgets.commit(42, "end", 3, 46, 0);
        require(!budgets.fits(42, "other", 0, 0, 0), "dimension cap");
        require(budgets.fits(43, "other", 25, 256, 9), "all capacities reset together on the next tick");
        budgets.commit(43, "other", 25, 256, 9);
        require(!budgets.fits(43, "overworld", 1, 0, 0), "later dimension cannot duplicate exhausted capacity");
        var machineCells = LongStream.range(0, 25).boxed().collect(Collectors.toSet());
        budgets.commitScoped(44, "overworld", machineCells, Set.of());
        budgets.commitScoped(44, "overworld", Set.of(), Set.of(0L, 1L, 2L, 3L, 4L, 5L, 6L, 7L, 8L));
        require(!budgets.fitsScoped(44, "overworld", Set.of(), Set.of(9L)), "scoped entity cap");
        require(!budgets.fitsScoped(44, "overworld", Set.of(), Set.of(0L)), "scope cannot buy the same entity cell twice");
        require(!budgets.fitsScoped(44, "nether", Set.of(0L), Set.of()), "another dimension cannot reuse the same coordinate");
        require(!budgets.fits(44, "overworld", 1, 1, 0), "whole-world activation cannot duplicate a scoped reservation");
        budgets.commit(45, "overworld", 25, 256, 9);
        require(!budgets.fitsScoped(45, "overworld", Set.of(), Set.of(0L)), "scoped work cannot duplicate a whole-world activation");
        System.out.println("PASSED: requested, block, entity and dimension budgets, same-world duplicate rejection, and tick reset");
    }

    private static void require(boolean condition, String name) {
        if (!condition) throw new AssertionError(name);
    }
}
