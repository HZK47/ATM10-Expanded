# LaserIO Stocker Regulate card budget

GRID-02. A LaserIO Energy Card using Stocker Regulate moves excess FE above its configured target through LaserIO's ordinary extraction path. That path previously bypassed the shared physical card budget. An Energy Card can store a custom amount, and LaserIO reads the stored value directly even after a server lowers its maximum. The bypass let Regulate continue offering that older value.

The successor connects Regulate to the existing allowance for the same Laser Node, face and slot. The transfer can spend the lower of the card's selected rate and the host's max FE per tick. Any earlier external push or scheduled debit attributed to the physical slot shares the same budget. Failed previews spend none of it. Actual native source debits determine the charge. Other slots, faces and nodes provide independent lanes.

The native Stocker chooses its current source, target threshold, routes, redstone and schedule. Regulation uses the original ordinary extraction behavior, including partial debits. Loading the selected 0.1.2 baseline's exact integer threshold Mixin is part of this build's contract. Stocker Fill still uses its separate multi-source method, and cross-capability transfer remains subject to the native receiver's actual acceptance. This successor does not claim an atomic recovery of FE when a foreign receiver accepts less after the source has already paid. Forge Energy supplies no portable rollback guarantee.

    python -B development/experiments/laserio-stocker-card-budget/build.py

Replace the earlier shared companion under the same mod ID on both sides. The reproducible output pins all four Integrated.204 pairs, LaserIO 1.9.11, NeoForge 21.1.266 and the selected physical FaceBudget. The builder reconstructs the previous Mixin byte for byte, checks the single exact native call site, and runs detached FE fixtures. Normal Mixin application and gameplay remain unverified.

Rollback uses the prior matching local package pair from a stopped profile. All allowance state is transient.
