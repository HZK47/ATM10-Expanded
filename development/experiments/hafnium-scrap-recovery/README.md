# Hafnium scrap recovery

RES-02. Five existing late NuclearCraft jobs leave one exact Hafnium Spallation Waste after spending an ordinary Hafnium Ingot. That waste has no compatible stock use in the selected recipe set. The advanced and elite processor line still consumes ordinary Hafnium Dust.

The native Manufactory now has a second Hafnium recipe. Feed **four Hafnium Spallation Waste** to its single input. A batch spends **75 FE/t for 600 base ticks** and makes **one ordinary Hafnium Dust**. The original one-ingot Manufactory recipe, other processors and the original target jobs keep their existing rates and costs.

This is secondary recovery. Four spent ingots yield at most one recovered dust or its one smelted ingot. At least three Hafnium units and 45,000 nominal FE are consumed through the full recovery loop, before counting the original costs and smelting. The waste recipe emits one item and gives no secondary material. Use the existing net supply for the remainder. With a supply of Amethyst from its native crop or apiary, a Crafter and the stock Rock Crusher turn 32 Amethyst Blocks into one Hafnium Dust and one Yttrium Dust at a nominal 21,000 FE per batch. The recovered and newly produced Hafnium Dust feed the same native manufactured products.

Build with `python -B development/experiments/hafnium-scrap-recovery/build.py`. The shared KubeJS recipe and Field Manual resources add no saved types. Apply both files through the normal candidate overlay. Finish any current recovery lot and remove both files from a stopped profile to roll back future processing. The native waste, metal and equipment use their original IDs throughout. Actual loaded throughput, JEI and in-game automation remain unverified.
