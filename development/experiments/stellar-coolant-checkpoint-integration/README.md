# Stellar coolant recovery integration

This source checkpoint targets the optional Integrated.194 Stellar variant and its owner console 0.2.70. The owner console stages coolant alongside the existing cycle payment path.

The recovery command verifies the authenticated Survival owner, the surveyed controller and coolant hatch, and a directly adjacent, loaded donor in the same owner's FTB claim. Eligible donors are a finite, private Mekanism Fluid Tank or a standalone MMR Fluid Output Hatch with automatic IO disabled. The Tiny MMR input holds at most 50 mB of staged plain water.

Before moving a dose, the operation checks the exact saved and live balances. For each step it persists the journal intent and marks the hatch before touching either tank. The installed native worker observes the controller, hatch, and donor save keys through the explicit flush, region readback, and main-thread commit. The same native formation epoch must still authorize the commit. Both sides must match before the journal records a checkpoint. Identical pre-step images can resume. Identical post-step images can advance. Mixed or ambiguous images suspend without moving water during reconciliation.

Release verifies the saved 50 mB hatch and the donor witness, then atomically records authorization. The hatch remains held while the donor witness removal is saved and read back. Only then can the existing native payment path recognize the dose. A cold restart that retains the hold marker can retry the authorized handoff. A suspended split remains held for investigation. Recover from a coordinated backup of the world and its Stellar records if the matching prior state must be restored.

## Verification

Run `python -X utf8 -B verify_compile.py` with the project Python. Nine Java sources compiled successfully with JDK 21 against twelve JARs selected from the matching Integrated.194 Stellar lock and original ATM10 archives. Static inspection confirmed the selected MMR 3.0.27 hatch loot contains a bare block item and its bucket interaction delegates to the native fluid handler.

Run the same command with `--detached` to execute the recovery matrix against the selected native MMR inventory serialization. The fixture passed the two split-save orders, exact previous-marker checks, partial-donor refill, three release boundaries, and the native writer observation. The fixture does not start Minecraft or transform Mixins. It leaves live hatch replacement and reload for the runtime acceptance pass. Run `python -X utf8 -B build.py` to assemble the 0.2.71 dedicated console. The builder checks the selected native method descriptors and patch locations and writes an immutable archive and proof under `testing/stellar-coolant-checkpoint-build/`.
