import dev.atmx.machinecontrol.OperationBudget;
import dev.atmx.machinecontrol.OperationBudget.Admission;

/** Plain-Java checks of the per-grant quota, including server tick counter wrap. */
class BudgetFixture {
    private static int cases;

    private static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
        cases++;
    }

    public static void main(String[] args) {
        for (int start : new int[] {0, 5_000, Integer.MAX_VALUE - 300}) {
            var budget = new OperationBudget(start);
            check(budget.admission(start, false) == Admission.ALLOWED, "first call allowed");
            budget.take(start, false);
            check(budget.admission(start + 19, false) == Admission.EARLY, "spacing enforced");
            check(budget.admission(start + 20, false) == Admission.ALLOWED, "spacing elapsed");
            check(budget.admission(start - 1, false) == Admission.EXPIRED, "tick before arming is refused");
            check(budget.admission(start + OperationBudget.LIFETIME_TICKS, false) == Admission.EXPIRED, "lifetime");
            check(budget.ticksLeft(start + 100) == OperationBudget.LIFETIME_TICKS - 100, "ticks left");
        }
        var changes = new OperationBudget(0);
        int tick = 0;
        for (int i = 0; i < OperationBudget.MAX_MODE_CHANGES; i++, tick += 20) {
            check(changes.admission(tick, true) == Admission.ALLOWED, "mode change " + i);
            changes.take(tick, true);
        }
        check(changes.admission(tick, true) == Admission.EXHAUSTED, "mode change quota");
        check(changes.admission(tick, false) == Admission.ALLOWED, "reads continue after mode quota");
        check(changes.modeChangesLeft() == 0, "mode changes left");

        var operations = new OperationBudget(0);
        for (int i = 0; i < OperationBudget.MAX_OPERATIONS; i++) operations.take(i, false);
        check(operations.admission(OperationBudget.MAX_OPERATIONS + 20, false) == Admission.EXHAUSTED, "operation quota");
        check(operations.operationsLeft() == 0, "operations left");
        check((long) OperationBudget.MAX_OPERATIONS * OperationBudget.SPACING_TICKS == OperationBudget.LIFETIME_TICKS,
            "quota fits exactly in the lifetime at full rate");
        System.out.println("PASS operation budget cases: " + cases);
    }
}
