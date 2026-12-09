"""Add only the native Stocker Regulate dispatch to the existing physical-card allowance."""


def with_stocker_regulation(source):
    marker = """    @Unique
    private boolean atmx$pull("""
    if source.count(marker) != 1:
        raise ValueError("The pinned shared LaserIO pulling boundary changed")
    addition = """    @WrapOperation(method = "regulateEnergyStocker(Lcom/direwolf20/laserio/util/StockerCardCache;Lnet/neoforged/neoforge/energy/IEnergyStorage;)Z",
        at = @At(value = "INVOKE", target = "Lcom/direwolf20/laserio/common/blockentities/LaserNodeBE;"
            + "extractEnergy(Lcom/direwolf20/laserio/util/ExtractorCardCache;Lnet/neoforged/neoforge/energy/IEnergyStorage;I)Z"),
        require = 1, allow = 1, remap = false)
    private boolean atmx$meterStockerRegulation(LaserNodeBE node, ExtractorCardCache card, IEnergyStorage source,
                                                int offered, Operation<Boolean> original) {
        // The native Regulate path always dispatches ordinary extraction, even if the card has an Exact flag.
        return atmx$pull(node, card, source, offered, false, original);
    }

"""
    return source.replace(marker, addition + marker, 1)
