"""Add only the native Stocker Fill dispatch to the existing physical-card allowance."""

FILL = "findEnergyForStocker(Lcom/direwolf20/laserio/util/StockerCardCache;Lnet/neoforged/neoforge/energy/IEnergyStorage;)Z"


def with_stocker_fill(source):
    marker = """    @Unique
    private boolean atmx$pull("""
    field = "    @Unique private LaserPassiveIngress atmx$cardRates;\n"
    imports = "import dev.atmx.laserfe.LaserScheduledPull;\n"
    for anchor in (marker, field, imports):
        if source.count(anchor) != 1:
            raise ValueError("The pinned shared LaserIO 0.1.3 boundary changed")
    if "findEnergyForStocker" in source:
        raise ValueError("The shared LaserIO companion already handles Stocker Fill")
    addition = f"""    @WrapMethod(method = "{FILL}", require = 1, allow = 1, remap = false)
    private boolean atmx$meterStockerFill(StockerCardCache card, IEnergyStorage stockerTank, Operation<Boolean> original) {{
        var level = atmx$activeCardLevel(card);
        if (level == null) return false;
        var outer = atmx$fill;
        try {{
            return LaserStockerFill.transfer(atmx$budget(), level.getServer().getTickCount(), card.direction.ordinal(),
                card.cardSlot, atmx$rate(card), card.exact, plan -> {{
                    atmx$fill = plan;
                    return original.call(card, stockerTank);
                }});
        }} finally {{
            atmx$fill = outer;
        }}
    }}

    @WrapOperation(method = "{FILL}",
        at = @At(value = "INVOKE", target = "Ljava/lang/Math;min(II)I"),
        require = 1, expect = 1, allow = 1, remap = false)
    private int atmx$boundStockerFillBatch(int cardRate, int deficit, Operation<Integer> original) {{
        int nativeBatch = original.call(cardRate, deficit);
        // Fill only runs inside the metered wrapper. Fail closed if a foreign caller bypasses it.
        return atmx$fill == null ? 0 : atmx$fill.batch(nativeBatch);
    }}

    @WrapOperation(method = "{FILL}",
        at = @At(value = "INVOKE", target = "Lnet/neoforged/neoforge/energy/IEnergyStorage;extractEnergy(IZ)I", ordinal = 1),
        require = 1, expect = 1, allow = 1, remap = false)
    private int atmx$meterStockerFillDebit(IEnergyStorage source, int planned, boolean simulate, Operation<Integer> original) {{
        // Ordinal 1 is the committed debit after the native preview and Exact preflight.
        return atmx$fill == null ? 0 : atmx$fill.debit(planned, simulate, (amount, mode) -> original.call(source, amount, mode));
    }}

"""
    source = source.replace(marker, addition + marker, 1)
    source = source.replace(field, field + "    @Unique private LaserStockerFill atmx$fill;\n", 1)
    return source.replace(imports, imports + "import dev.atmx.laserfe.LaserStockerFill;\n"
                          "import com.direwolf20.laserio.util.StockerCardCache;\n", 1)
